#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书机器人 + Claude Code 中转服务器 (Vercel 版)
"""

import json
import os
import subprocess
from datetime import datetime

# 环境变量配置
APP_ID = os.environ.get("APP_ID", "cli_aa8b2cbbbe371cce")
APP_SECRET = os.environ.get("APP_SECRET", "")
VERIFICATION_TOKEN = os.environ.get("VERIFICATION_TOKEN", "")
PROJECT_DIR = os.environ.get("PROJECT_DIR", "/tmp")
COMMAND_TIMEOUT = int(os.environ.get("COMMAND_TIMEOUT", "120"))
MAX_OUTPUT_LENGTH = int(os.environ.get("MAX_OUTPUT_LENGTH", "3000"))

# 命令历史
command_history = []


def send_feishu_message(chat_id, text, msg_type="text"):
    """发送飞书消息"""
    try:
        import requests

        # 获取 tenant_access_token
        token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        token_resp = requests.post(token_url, json={
            "app_id": APP_ID,
            "app_secret": APP_SECRET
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

        if len(command_history) > 100:
            command_history.pop(0)

        print(f"[CMD] {user_id}: {command}")

        # 特殊命令处理
        if command.startswith("git "):
            shell_cmd = command
            result = subprocess.run(
                shell_cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT,
                cwd=PROJECT_DIR
            )
            output = result.stdout or result.stderr

        elif command.startswith("shell "):
            shell_cmd = command[6:]
            result = subprocess.run(
                shell_cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT,
                cwd=PROJECT_DIR
            )
            output = result.stdout or result.stderr

        elif command in ["status", "st"]:
            result = subprocess.run(
                ["git", "status"],
                capture_output=True,
                text=True,
                timeout=30,
                cwd=PROJECT_DIR
            )
            output = result.stdout or result.stderr

        elif command in ["log"]:
            result = subprocess.run(
                ["git", "log", "--oneline", "-10"],
                capture_output=True,
                text=True,
                timeout=30,
                cwd=PROJECT_DIR
            )
            output = result.stdout or result.stderr

        elif command == "help":
            output = """
Available commands:
- Direct input: Ask Claude Code to execute (e.g., optimize code, fix bugs)
- git <command>: Execute Git operations
- shell <command>: Execute shell commands
- status: View git status
- log: View recent commits
- history: View command history
- help: Show this help
            """.strip()

        elif command == "history":
            history_text = []
            for i, record in enumerate(command_history[-20:], 1):
                history_text.append(f"{i}. [{record['time']}] {record['user']}: {record['command']}")
            output = "\n".join(history_text) if history_text else "No history"

        else:
            # 默认交给 Claude Code（Vercel 环境可能不支持）
            output = f"Command received: {command}\n(Claude Code integration requires server environment)"

        # 截断输出
        if len(output) > MAX_OUTPUT_LENGTH:
            output = output[:MAX_OUTPUT_LENGTH] + "\n\n... (output truncated)"

        return output if output else "Command executed, no output"

    except subprocess.TimeoutExpired:
        return "Command timeout, please retry"
    except Exception as e:
        return f"Execution error: {str(e)}"


from http.server import BaseHTTPRequestHandler

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        response = {
            "status": "running",
            "service": "Feishu-Claude-Code Bridge",
            "version": "1.0.0"
        }
        self.wfile.write(json.dumps(response).encode())

    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)

        try:
            data = json.loads(post_data.decode('utf-8'))
            result = process_webhook(data)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        except Exception as e:
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"code": 0}).encode())


def process_webhook(data):
    """处理 webhook 数据"""
    print(f"[WEBHOOK] Received: {json.dumps(data, ensure_ascii=False)[:500]}")

    # URL 验证
    if data.get("type") == "url_verification":
        challenge = data.get("challenge")
        print(f"[VERIFY] URL verification: {challenge}")
        return {"challenge": challenge}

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
            text = "[Unsupported message type]"

        # 获取发送者信息
        sender_id = sender.get("sender_id", {}).get("open_id", "")

        # 忽略机器人自己的消息
        if sender.get("sender_type") == "bot":
            return {"code": 0}

        print(f"[MSG] From {sender_id}: {text}")

        # 发送处理中提示
        send_feishu_message(chat_id, "Processing...")

        # 执行命令
        result = run_claude_code(text, sender_id)

        # 发送结果
        reply = f"Result:\n{result}"
        send_feishu_message(chat_id, reply)

    return {"code": 0, "msg": "success"}


def handler_old(request):
    """Vercel Serverless Function Handler"""
    try:
        # 解析请求
        if request.method == "GET":
            return {
                "statusCode": 200,
                "body": json.dumps({
                    "status": "running",
                    "service": "Feishu-Claude-Code Bridge",
                    "version": "1.0.0"
                })
            }

        # POST 请求处理 webhook
        data = request.json
        print(f"[WEBHOOK] Received: {json.dumps(data, ensure_ascii=False)[:500]}")

        # URL 验证
        if data.get("type") == "url_verification":
            challenge = data.get("challenge")
            print(f"[VERIFY] URL verification: {challenge}")
            return {
                "statusCode": 200,
                "body": json.dumps({"challenge": challenge})
            }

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
                text = "[Unsupported message type]"

            # 获取发送者信息
            sender_id = sender.get("sender_id", {}).get("open_id", "")

            # 忽略机器人自己的消息
            if sender.get("sender_type") == "bot":
                return {"statusCode": 200, "body": json.dumps({"code": 0})}

            print(f"[MSG] From {sender_id}: {text}")

            # 发送处理中提示
            send_feishu_message(chat_id, "Processing...")

            # 执行命令
            result = run_claude_code(text, sender_id)

            # 发送结果
            reply = f"Result:\n{result}"
            send_feishu_message(chat_id, reply)

        return {
            "statusCode": 200,
            "body": json.dumps({"code": 0, "msg": "success"})
        }

    except Exception as e:
        print(f"[ERROR] Webhook error: {e}")
        return {
            "statusCode": 200,
            "body": json.dumps({"code": 0})
        }
