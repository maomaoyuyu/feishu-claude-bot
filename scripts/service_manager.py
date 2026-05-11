#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""服务状态检查与远程重启脚本"""

import json
import platform
import subprocess
import sys
import re

# 配置 - 可管理的服务列表
SERVICES = {
    "nginx": {
        "name": "Nginx",
        "windows": "nginx",
        "linux": "nginx",
        "check_cmd": None,
        "restart_cmd": None
    },
    "mysql": {
        "name": "MySQL",
        "windows": "MySQL80",
        "linux": "mysql",
    },
    "redis": {
        "name": "Redis",
        "windows": "Redis",
        "linux": "redis-server",
    },
    "docker": {
        "name": "Docker",
        "windows": "docker",
        "linux": "docker",
    },
    "ssh": {
        "name": "SSH",
        "windows": "sshd",
        "linux": "sshd",
    },
    "app": {
        "name": "应用服务",
        "windows": None,  # 自定义服务名
        "linux": None,
    }
}

def run_command(cmd, timeout=30):
    """运行命令并返回结果"""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=isinstance(cmd, str)
        )
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)

def check_service_status(service_key):
    """检查服务状态"""
    service = SERVICES.get(service_key)
    if not service:
        return False, f"未知服务: {service_key}"

    system = platform.system()

    if system == "Windows":
        service_name = service.get("windows")
        if not service_name:
            return False, "Windows下未配置此服务"

        success, stdout, stderr = run_command(
            ["sc", "query", service_name]
        )
        if success and "RUNNING" in stdout:
            return True, f"{service['name']} 运行中"
        elif success and "STOPPED" in stdout:
            return False, f"{service['name']} 已停止"
        else:
            return False, f"无法获取 {service['name']} 状态"

    else:  # Linux/Mac
        service_name = service.get("linux")
        if not service_name:
            return False, "Linux下未配置此服务"

        # 先尝试systemctl
        success, stdout, stderr = run_command(
            ["systemctl", "is-active", service_name]
        )
        if success and "active" in stdout:
            return True, f"{service['name']} 运行中"

        # 再尝试service命令
        success, stdout, stderr = run_command(
            ["service", service_name, "status"]
        )
        if success and ("running" in stdout.lower() or "active" in stdout.lower()):
            return True, f"{service['name']} 运行中"

        return False, f"{service['name']} 未运行或不存在"

def restart_service(service_key):
    """重启服务"""
    service = SERVICES.get(service_key)
    if not service:
        return False, f"未知服务: {service_key}"

    system = platform.system()

    if system == "Windows":
        service_name = service.get("windows")
        if not service_name:
            return False, "Windows下未配置此服务"

        # 先停止
        run_command(["net", "stop", service_name])
        # 再启动
        success, stdout, stderr = run_command(["net", "start", service_name])

    else:  # Linux
        service_name = service.get("linux")
        if not service_name:
            return False, "Linux下未配置此服务"

        success, stdout, stderr = run_command(
            ["sudo", "systemctl", "restart", service_name]
        )

    if success:
        return True, f"{service['name']} 重启成功"
    else:
        return False, f"{service['name']} 重启失败: {stderr}"

def get_all_status():
    """获取所有服务状态"""
    results = []
    for key in SERVICES:
        is_running, msg = check_service_status(key)
        status_emoji = "🟢" if is_running else "🔴"
        results.append(f"{status_emoji} {msg}")
    return "\n".join(results)

def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法:")
        print("  python service_manager.py status [服务名]  - 查看状态")
        print("  python service_manager.py restart <服务名> - 重启服务")
        print("  python service_manager.py list             - 列出所有服务")
        print("")
        print("支持的服务:", ", ".join(SERVICES.keys()))
        sys.exit(1)

    action = sys.argv[1]

    if action == "list":
        print("支持的服务:")
        for key, service in SERVICES.items():
            print(f"  {key} - {service['name']}")

    elif action == "status":
        if len(sys.argv) > 2:
            service_key = sys.argv[2]
            is_running, msg = check_service_status(service_key)
            print(msg)
        else:
            print(get_all_status())

    elif action == "restart":
        if len(sys.argv) < 3:
            print("请指定服务名")
            sys.exit(1)
        service_key = sys.argv[2]
        success, msg = restart_service(service_key)
        print(msg)

    else:
        print(f"未知操作: {action}")
        sys.exit(1)

if __name__ == "__main__":
    main()
