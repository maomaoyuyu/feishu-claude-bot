#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""服务器资源监控告警脚本"""

import json
import platform
import subprocess
import sys
import time
from datetime import datetime

import requests

# 配置
CONFIG = {
    "webhook": "",  # 可选：使用webhook直接发送
    "user_id": "ou_1c603c7f80aa8d7687e6ad82f021c0f8",  # 你的用户ID
    "thresholds": {
        "cpu": 80,      # CPU使用率阈值 %
        "memory": 85,   # 内存使用率阈值 %
        "disk": 90,     # 磁盘使用率阈值 %
    },
    "check_interval": 300,  # 检查间隔（秒），默认5分钟
}

def send_feishu_alert(title, content):
    """发送飞书告警消息"""
    try:
        # 使用 lark-cli 发送消息
        import subprocess
        message = f"**{title}**\n```\n{content}\n```"
        cmd = [
            "lark-cli", "im", "+messages-send",
            "--user-id", CONFIG["user_id"],
            "--text", f"{title}\n{content}"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.returncode == 0
    except Exception as e:
        print(f"发送告警失败: {e}")
        return False

def get_cpu_usage():
    """获取CPU使用率"""
    try:
        if platform.system() == "Windows":
            result = subprocess.run(
                ["wmic", "cpu", "get", "loadpercentage", "/value"],
                capture_output=True, text=True, timeout=10
            )
            for line in result.stdout.split('\n'):
                if 'LoadPercentage' in line:
                    return int(line.split('=')[1].strip())
            return 0
        else:
            result = subprocess.run(
                ["top", "-bn1"],
                capture_output=True, text=True, timeout=10
            )
            for line in result.stdout.split('\n'):
                if 'Cpu(s)' in line:
                    usage = float(line.split(',')[0].split('%')[0].split()[-1])
                    return usage
            return 0
    except Exception as e:
        print(f"获取CPU使用率失败: {e}")
        return 0

def get_memory_usage():
    """获取内存使用率"""
    try:
        if platform.system() == "Windows":
            result = subprocess.run(
                ["wmic", "OS", "get", "TotalVisibleMemorySize,FreePhysicalMemory", "/value"],
                capture_output=True, text=True, timeout=10
            )
            total = free = 0
            for line in result.stdout.split('\n'):
                if 'TotalVisibleMemorySize' in line:
                    total = int(line.split('=')[1].strip())
                elif 'FreePhysicalMemory' in line:
                    free = int(line.split('=')[1].strip())
            if total > 0:
                return ((total - free) / total) * 100
            return 0
        else:
            result = subprocess.run(
                ["free", "-m"],
                capture_output=True, text=True, timeout=10
            )
            lines = result.stdout.split('\n')
            if len(lines) > 1:
                mem_line = lines[1].split()
                total = int(mem_line[1])
                used = int(mem_line[2])
                return (used / total) * 100
            return 0
    except Exception as e:
        print(f"获取内存使用率失败: {e}")
        return 0

def get_disk_usage():
    """获取磁盘使用率"""
    try:
        if platform.system() == "Windows":
            result = subprocess.run(
                ["wmic", "logicaldisk", "get", "size,freespace,caption", "/value"],
                capture_output=True, text=True, timeout=10
            )
            # 简化为检查C盘
            return 0  # Windows磁盘检测较复杂，简化处理
        else:
            result = subprocess.run(
                ["df", "-h", "/"],
                capture_output=True, text=True, timeout=10
            )
            lines = result.stdout.split('\n')
            if len(lines) > 1:
                disk_line = lines[1].split()
                usage_str = disk_line[4].replace('%', '')
                return float(usage_str)
            return 0
    except Exception as e:
        print(f"获取磁盘使用率失败: {e}")
        return 0

def check_resources():
    """检查资源并发送告警"""
    cpu = get_cpu_usage()
    memory = get_memory_usage()
    disk = get_disk_usage()

    alerts = []

    if cpu > CONFIG["thresholds"]["cpu"]:
        alerts.append(f"⚠️ CPU使用率过高: {cpu:.1f}% (阈值: {CONFIG['thresholds']['cpu']}%)")

    if memory > CONFIG["thresholds"]["memory"]:
        alerts.append(f"⚠️ 内存使用率过高: {memory:.1f}% (阈值: {CONFIG['thresholds']['memory']}%)")

    if disk > CONFIG["thresholds"]["disk"]:
        alerts.append(f"⚠️ 磁盘使用率过高: {disk:.1f}% (阈值: {CONFIG['thresholds']['disk']}%)")

    if alerts:
        hostname = platform.node()
        title = f"🚨 服务器资源告警 - {hostname}"
        content = f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        content += f"主机: {hostname}\n"
        content += f"CPU: {cpu:.1f}%\n"
        content += f"内存: {memory:.1f}%\n"
        content += f"磁盘: {disk:.1f}%\n\n"
        content += "\n".join(alerts)

        send_feishu_alert(title, content)
        print(f"[{datetime.now()}] 告警已发送")
    else:
        print(f"[{datetime.now()}] 资源正常 - CPU: {cpu:.1f}%, 内存: {memory:.1f}%, 磁盘: {disk:.1f}%")

def main():
    """主循环"""
    print(f"服务器监控已启动...")
    print(f"检查间隔: {CONFIG['check_interval']}秒")
    print(f"阈值 - CPU: {CONFIG['thresholds']['cpu']}%, 内存: {CONFIG['thresholds']['memory']}%, 磁盘: {CONFIG['thresholds']['disk']}%")

    while True:
        try:
            check_resources()
        except Exception as e:
            print(f"检查出错: {e}")

        time.sleep(CONFIG["check_interval"])

if __name__ == "__main__":
    main()
