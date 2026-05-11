#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书机器人 + Claude Code 中转服务器
接收飞书消息，调用 Claude Code 执行命令
"""

import json
import os
import subprocess
import sys
import time
import hmac
import hashlib
import base64
from datetime import datetime

from flask import Flask, request, jsonify

app = Flask(__name__)

# ============ 配置 ============
CONFIG = {
    "app_id": "cli_aa8b2cbbbe371cce",
    "app_secret": "D3Me44FhAM1dRlPInOZ9ZgF2qTUZrGWH",
    "encrypt_key": "",  # 可选：消息加密密钥
    "verification_token": "your_verification_token",  # 事件订阅验证 Token
    "project_dir": os.path.expanduser("~/feishu-bot"),  # Claude Code 默认工作目录
    "allowed_users": [],  # 允许使用的用户列表，为空表示允许所有人
    "command_timeout": 120,  # 命令超时时间（秒）
    "max_output_length": 3000,  # 最大输出长度
}

# 命令历史
command_history = []


def verify_sign(timestamp, nonce, encrypt_key, body):
    """验证飞书消息签名"""
    if not encrypt_key:
        return True

    bytes_to_sign = f"{timestamp}\n{nonce}\n{encrypt_key}\n{body}".encode('utf-8')
    sign = hmac.new(encrypt_key.encode('utf-8'), bytes_to_sign, hashlib.sha256).digest()
    return base64.b64encode(sign).decode('utf-8')


def send_feishu_message(chat_id, text, msg_type="text"):
    """发送飞书消息"""
    try:
        import requests

        # 获取 tenant_access_token
        token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        token_resp = requests.post(token_url, json={
            "app_id": CONFIG["app_id"],
            "app_secret": CONFIG["app_secret"]
        }, timeout=10)

        if token_resp.status_code != 200:
            print(f"获取token失败: {token_resp.text}")
            return False

        token_data = token_resp.json()
        if token_data.get("code") != 0:
            print(f"获取token失败: {token_data}")
            return False

        access_token = token_data["tenant_access_token"]

        # 发送消息
        msg_url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        if msg_type == "text":
            content = {"text": text}
        else:
            content = {"text": text}

        payload = {
            "receive_id": chat_id,
            "msg_type": msg_type,
            "content": json.dumps(content)
        }

        resp = requests.post(msg_url, headers=headers, json=payload, timeout=10)
        result = resp.json()

        if result.get("code") == 0:
            print(f"[OK] 消息发送成功")
            return True
        else:
            print(f"[ERROR] 消息发送失败: {result}")
            return False

    except Exception as e:
        print(f"[ERROR] 发送消息异常: {e}")
        return False


def run_claude_code(command, user_id=""):
    """调用 Claude Code 执行命令"""
    try:
        # 记录命令
        cmd_record = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "user": user_id,
            "command": command
        }
        command_history.append(cmd_record)

        # 限制历史记录数量
        if len(command_history) > 100:
            command_history.pop(0)

        print(f"[CMD] {user_id}: {command}")

        # 构建 Claude Code 命令
        # 使用 claude code 命令行工具
        claude_cmd = ["claude", "code", "--yes"]

        # 特殊命令处理
        if command.startswith("git "):
            # Git 命令直接执行
            shell_cmd = command
            result = subprocess.run(
                shell_cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=CONFIG["command_timeout"],
                cwd=CONFIG["project_dir"]
            )
            output = result.stdout or result.stderr

        elif command.startswith("shell "):
            # 直接执行 shell 命令
            shell_cmd = command[6:]
            result = subprocess.run(
                shell_cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=CONFIG["command_timeout"],
                cwd=CONFIG["project_dir"]
            )
            output = result.stdout or result.stderr

        elif command in ["status", "st"]:
            # 快捷命令：查看状态
            result = subprocess.run(
                ["git", "status"],
                capture_output=True,
                text=True,
                timeout=30,
                cwd=CONFIG["project_dir"]
            )
            output = result.stdout or result.stderr

        elif command in ["log"]:
            # 快捷命令：查看日志
            result = subprocess.run(
                ["git", "log", "--oneline", "-10"],
                capture_output=True,
                text=True,
                timeout=30,
                cwd=CONFIG["project_dir"]
            )
            output = result.stdout or result.stderr

        elif command == "help":
            # 帮助信息
            output = """
可用命令：
- 直接输入需求：让 Claude Code 执行（如：优化代码、修复bug）
- git <命令>：执行 Git 操作（如：git status, git push）
- shell <命令>：执行任意 shell 命令
- status：查看 git 状态
- log：查看最近提交
- history：查看命令历史
- help：显示此帮助
            """.strip()

        elif command == "history":
            # 查看历史
            history_text = []
            for i, record in enumerate(command_history[-20:], 1):
                history_text.append(f"{i}. [{record['time']}] {record['user']}: {record['command']}")
            output = "\n".join(history_text) if history_text else "暂无历史记录"

        else:
            # 默认交给 Claude Code
            claude_cmd.append(command)
            result = subprocess.run(
                claude_cmd,
                capture_output=True,
                text=True,
                timeout=CONFIG["command_timeout"],
                cwd=CONFIG["project_dir"]
            )
            output = result.stdout or result.stderr

        # 截断输出
        if len(output) > CONFIG["max_output_length"]:
            output = output[:CONFIG["max_output_length"]] + "\n\n... (输出已截断)"

        return output if output else "命令执行完成，无输出"

    except subprocess.TimeoutExpired:
        return "命令执行超时，请稍后重试"
    except Exception as e:
        return f"执行出错: {str(e)}"


@app.route("/", methods=["GET"])
def index():
    """首页"""
    return jsonify({
        "status": "running",
        "service": "Feishu-Claude-Code Bridge",
        "version": "1.0.0"
    })


@app.route("/webhook", methods=["POST"])
def webhook():
    """接收飞书 webhook"""
    try:
        data = request.json
        print(f"[WEBHOOK] Received: {json.dumps(data, ensure_ascii=False)[:500]}")

        # URL 验证（首次配置事件订阅时使用）
        if data.get("type") == "url_verification":
            challenge = data.get("challenge")
            print(f"[VERIFY] URL verification: {challenge}")
            return jsonify({"challenge": challenge})

        # 处理消息事件
        header = data.get("header", {})
        event_type = header.get("event_type")

        if event_type == "im.message.receive_v1":
            event = data.get("event", {})
            message = event.get("message", {})
            sender = event.get("sender", {})

            # 获取消息内容
            chat_id = message.get("chat_id")
            msg_type = message.get("message_type")
            content = json.loads(message.get("content", "{}"))

            # 提取文本
            if msg_type == "text":
                text = content.get("text", "").strip()
            else:
                text = "[不支持的消息类型]"

            # 获取发送者信息
            sender_id = sender.get("sender_id", {}).get("open_id", "")

            # 检查用户权限
            if CONFIG["allowed_users"] and sender_id not in CONFIG["allowed_users"]:
                send_feishu_message(chat_id, "抱歉，您没有使用权限")
                return jsonify({"code": 0})

            # 忽略机器人自己的消息
            if sender.get("sender_type") == "bot":
                return jsonify({"code": 0})

            print(f"[MSG] From {sender_id}: {text}")

            # 发送处理中提示
            print(f"[SEND] Sending processing message to {chat_id}")
            send_feishu_message(chat_id, "Processing...")

            # 执行命令
            result = run_claude_code(text, sender_id)

            # 发送结果
            reply = f"Result:\n{result}"
            print(f"[SEND] Sending result to {chat_id}")
            send_feishu_message(chat_id, reply)

        return jsonify({"code": 0, "msg": "success"})

    except Exception as e:
        print(f"[ERROR] Webhook error: {e}")
        return jsonify({"code": 0})  # 始终返回成功，避免飞书重试


@app.route("/history", methods=["GET"])
def get_history():
    """查看命令历史"""
    return jsonify({
        "history": command_history[-50:],
        "total": len(command_history)
    })


@app.route("/config", methods=["GET", "POST"])
def update_config():
    """查看/更新配置"""
    if request.method == "GET":
        # 隐藏敏感信息
        safe_config = CONFIG.copy()
        safe_config["app_secret"] = "****"
        return jsonify(safe_config)

    elif request.method == "POST":
        new_config = request.json
        for key, value in new_config.items():
            if key in CONFIG:
                CONFIG[key] = value
        return jsonify({"code": 0, "message": "配置已更新"})


def init_server():
    """初始化服务器"""
    print("=" * 50)
    print("飞书 - Claude Code 中转服务器")
    print("=" * 50)
    print(f"App ID: {CONFIG['app_id']}")
    print(f"Project Dir: {CONFIG['project_dir']}")
    print(f"Command Timeout: {CONFIG['command_timeout']}s")
    print("=" * 50)
    print("服务器启动中...")
    print("Webhook URL: http://你的IP:8080/webhook")
    print("=" * 50)


if __name__ == "__main__":
    init_server()
    app.run(host="0.0.0.0", port=8080, debug=False)
