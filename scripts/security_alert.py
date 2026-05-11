#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安全告警监控脚本"""

import json
import platform
import subprocess
import sys
import re
from datetime import datetime, timedelta

# 配置
CONFIG = {
    "user_id": "ou_1c603c7f80aa8d7687e6ad82f021c0f8",
    "check_interval": 300,  # 检查间隔（秒）
    "alert_cooldown": 3600,  # 同一告警的冷却时间（秒）
}

# 告警历史记录
alert_history = {}

def send_security_alert(alert_type, severity, content, details=""):
    """发送安全告警"""
    try:
        # 检查冷却时间
        alert_key = f"{alert_type}:{content}"
        now = datetime.now()
        if alert_key in alert_history:
            last_alert = alert_history[alert_key]
            if (now - last_alert).seconds < CONFIG["alert_cooldown"]:
                return False

        alert_history[alert_key] = now

        severity_emoji = {
            "high": "🚨",
            "medium": "⚠️",
            "low": "ℹ️"
        }.get(severity, "⚠️")

        title = f"{severity_emoji} 安全告警 - {alert_type}"
        message = f"""
告警类型: {alert_type}
严重程度: {severity.upper()}
时间: {now.strftime('%Y-%m-%d %H:%M:%S')}
主机: {platform.node()}

{content}

{details}
        """.strip()

        cmd = [
            "lark-cli", "im", "+messages-send",
            "--user-id", CONFIG["user_id"],
            "--text", f"{title}\n{message}"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.returncode == 0
    except Exception as e:
        print(f"发送告警失败: {e}")
        return False

def check_login_attempts():
    """检查异常登录尝试"""
    try:
        system = platform.system()
        suspicious_ips = []

        if system == "Windows":
            # 检查Windows安全日志
            result = subprocess.run(
                ["wevtutil", "qe", "Security", "/q:*[System[(EventID=4625)]]", "/c:10", "/f:text"],
                capture_output=True, text=True, timeout=30
            )
            # 简化为检查RDP登录失败
            if "Remote Desktop" in result.stdout or "RDP" in result.stdout:
                suspicious_ips.append("检测到RDP登录失败")
        else:
            # 检查Linux auth.log
            result = subprocess.run(
                ["grep", "Failed password", "/var/log/auth.log"],
                capture_output=True, text=True, timeout=10
            )
            if result.stdout:
                lines = result.stdout.strip().split('\n')
                if len(lines) > 5:  # 超过5次失败
                    # 提取IP地址
                    ip_pattern = r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b'
                    ips = re.findall(ip_pattern, result.stdout)
                    unique_ips = list(set(ips))
                    suspicious_ips.append(f"检测到 {len(lines)} 次登录失败")
                    if unique_ips:
                        suspicious_ips.append(f"来源IP: {', '.join(unique_ips[:5])}")

        if suspicious_ips:
            send_security_alert(
                "异常登录",
                "high",
                "\n".join(suspicious_ips),
                "建议: 检查登录来源，必要时封禁IP"
            )
            return True
        return False

    except Exception as e:
        print(f"检查登录尝试失败: {e}")
        return False

def check_sudo_usage():
    """检查sudo命令使用"""
    try:
        system = platform.system()
        if system == "Windows":
            return False

        # 检查最近的sudo使用
        result = subprocess.run(
            ["grep", "sudo:", "/var/log/auth.log"],
            capture_output=True, text=True, timeout=10
        )

        if result.stdout:
            lines = result.stdout.strip().split('\n')
            recent_lines = lines[-10:]  # 最近10条

            suspicious_commands = []
            for line in recent_lines:
                if any(cmd in line for cmd in ['rm -rf', 'chmod 777', 'useradd', 'passwd']):
                    suspicious_commands.append(line.strip())

            if suspicious_commands:
                send_security_alert(
                    "敏感命令执行",
                    "high",
                    "检测到敏感命令执行:",
                    "\n".join(suspicious_commands[:5])
                )
                return True
        return False

    except Exception as e:
        print(f"检查sudo使用失败: {e}")
        return False

def check_file_changes():
    """检查关键文件变更"""
    try:
        # 检查系统关键文件
        critical_files = [
            "/etc/passwd",
            "/etc/shadow",
            "/etc/hosts",
            "/etc/ssh/sshd_config"
        ]

        # 这里简化处理，实际应该使用文件完整性监控工具如AIDE
        return False

    except Exception as e:
        print(f"检查文件变更失败: {e}")
        return False

def check_network_connections():
    """检查异常网络连接"""
    try:
        system = platform.system()

        if system == "Windows":
            result = subprocess.run(
                ["netstat", "-an"],
                capture_output=True, text=True, timeout=10
            )
        else:
            result = subprocess.run(
                ["netstat", "-tuln"],
                capture_output=True, text=True, timeout=10
            )

        # 检查是否有异常端口开放
        suspicious_ports = [4444, 5555, 6666, 7777, 8888, 9999]  # 常见恶意端口
        found_ports = []

        for port in suspicious_ports:
            if f":{port}" in result.stdout:
                found_ports.append(str(port))

        if found_ports:
            send_security_alert(
                "异常端口开放",
                "medium",
                f"检测到可疑端口开放: {', '.join(found_ports)}",
                "建议: 检查对应进程，确认是否为正常服务"
            )
            return True
        return False

    except Exception as e:
        print(f"检查网络连接失败: {e}")
        return False

def run_security_checks():
    """运行所有安全检查"""
    print(f"[{datetime.now()}] 运行安全检查...")

    alerts_triggered = 0

    if check_login_attempts():
        alerts_triggered += 1

    if check_sudo_usage():
        alerts_triggered += 1

    if check_network_connections():
        alerts_triggered += 1

    if alerts_triggered == 0:
        print(f"[{datetime.now()}] 安全检查完成，未发现异常")
    else:
        print(f"[{datetime.now()}] 安全检查完成，触发 {alerts_triggered} 个告警")

def main():
    """主函数"""
    if len(sys.argv) > 1:
        action = sys.argv[1]
        if action == "check":
            run_security_checks()
        elif action == "test":
            # 发送测试告警
            send_security_alert(
                "测试告警",
                "low",
                "这是一条测试告警消息",
                "如果收到此消息，说明安全告警配置正确"
            )
            print("测试告警已发送")
        else:
            print(f"未知操作: {action}")
            sys.exit(1)
    else:
        # 持续监控模式
        import time
        print("安全监控已启动...")
        print(f"检查间隔: {CONFIG['check_interval']}秒")

        while True:
            try:
                run_security_checks()
            except Exception as e:
                print(f"检查出错: {e}")

            time.sleep(CONFIG["check_interval"])

if __name__ == "__main__":
    main()
