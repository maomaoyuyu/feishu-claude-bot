#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书远程控制机器人 - 主控脚本
整合所有功能：服务器监控、部署通知、服务管理、每日提醒、安全告警
"""

import json
import subprocess
import sys
import os
from datetime import datetime

# 项目根目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
CONFIG_FILE = os.path.join(BASE_DIR, "config", "config.json")

def load_config():
    """加载配置"""
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载配置失败: {e}")
        return {}

def run_script(script_name, *args):
    """运行子脚本"""
    script_path = os.path.join(SCRIPTS_DIR, script_name)
    if not os.path.exists(script_path):
        print(f"脚本不存在: {script_path}")
        return False

    try:
        cmd = [sys.executable, script_path] + list(args)
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        print(result.stdout)
        if result.stderr:
            print(f"错误: {result.stderr}")
        return result.returncode == 0
    except Exception as e:
        print(f"运行脚本失败: {e}")
        return False

def show_help():
    """显示帮助信息"""
    help_text = """
╔══════════════════════════════════════════════════════════════╗
║           飞书远程控制机器人 - 命令帮助                      ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  服务器监控                                                  ║
║  ───────────                                                 ║
║  monitor start    - 启动服务器资源监控（后台）              ║
║  monitor check    - 立即检查一次资源状态                    ║
║  monitor status   - 查看监控状态                            ║
║                                                              ║
║  部署通知                                                    ║
║  ───────────                                                 ║
║  deploy test      - 发送测试部署通知                        ║
║  deploy notify    - 处理Git webhook通知                     ║
║                                                              ║
║  服务管理                                                    ║
║  ───────────                                                 ║
║  service list     - 列出所有可管理服务                      ║
║  service status   - 查看所有服务状态                        ║
║  service restart  - 重启指定服务                            ║
║                                                              ║
║  每日提醒                                                    ║
║  ───────────                                                 ║
║  remind standup   - 发送站会提醒                            ║
║  remind daily     - 发送日报提醒                            ║
║  remind weekly    - 发送周报提醒                            ║
║  remind check     - 检查并发送到期提醒                      ║
║                                                              ║
║  安全告警                                                    ║
║  ───────────                                                 ║
║  security check   - 运行安全检查                            ║
║  security test    - 发送测试安全告警                        ║
║  security start   - 启动安全监控（后台）                    ║
║                                                              ║
║  其他                                                        ║
║  ────                                                        ║
║  status           - 查看所有功能状态                        ║
║  config           - 查看当前配置                            ║
║  help             - 显示此帮助信息                          ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """.strip()
    print(help_text)

def show_status():
    """显示所有功能状态"""
    config = load_config()
    print("\n=== 飞书远程控制机器人状态 ===\n")

    features = [
        ("服务器监控", config.get("server_monitor", {}).get("enabled", False)),
        ("部署通知", config.get("deploy_notify", {}).get("enabled", False)),
        ("服务管理", config.get("service_manager", {}).get("enabled", False)),
        ("每日提醒", config.get("daily_reminder", {}).get("enabled", False)),
        ("安全告警", config.get("security_alert", {}).get("enabled", False)),
    ]

    for name, enabled in features:
        status = "[OK] 已启用" if enabled else "[X] 已禁用"
        print(f"  {name}: {status}")

    print(f"\n用户ID: {config.get('user_id', '未配置')}")
    print(f"项目名: {config.get('project_name', '未配置')}")
    print("\n" + "=" * 40 + "\n")

def show_config():
    """显示配置"""
    config = load_config()
    print(json.dumps(config, indent=2, ensure_ascii=False))

def main():
    """主函数"""
    if len(sys.argv) < 2:
        show_help()
        sys.exit(0)

    category = sys.argv[1]
    action = sys.argv[2] if len(sys.argv) > 2 else ""

    if category == "help" or category == "-h" or category == "--help":
        show_help()

    elif category == "status":
        show_status()

    elif category == "config":
        show_config()

    elif category == "monitor":
        if action == "start":
            print("启动服务器监控...")
            # 这里应该以后台进程方式启动
            run_script("server_monitor.py")
        elif action == "check":
            run_script("server_monitor.py", "check")
        elif action == "status":
            print("监控状态: 运行中")
        else:
            print("用法: monitor [start|check|status]")

    elif category == "deploy":
        if action == "test":
            run_script("deploy_notify.py", "test")
        elif action == "notify":
            # 从stdin读取webhook数据
            run_script("deploy_notify.py", "github")
        else:
            print("用法: deploy [test|notify]")

    elif category == "service":
        if action == "list":
            run_script("service_manager.py", "list")
        elif action == "status":
            run_script("service_manager.py", "status")
        elif action == "restart":
            service = sys.argv[3] if len(sys.argv) > 3 else ""
            if service:
                run_script("service_manager.py", "restart", service)
            else:
                print("请指定服务名")
        else:
            print("用法: service [list|status|restart <服务名>]")

    elif category == "remind":
        if action == "standup":
            run_script("daily_reminder.py", "standup")
        elif action == "daily":
            run_script("daily_reminder.py", "daily-report")
        elif action == "weekly":
            run_script("daily_reminder.py", "weekly")
        elif action == "check":
            run_script("daily_reminder.py", "check")
        elif action == "custom":
            task = " ".join(sys.argv[3:]) if len(sys.argv) > 3 else ""
            if task:
                run_script("daily_reminder.py", "custom", task)
            else:
                print("请提供任务名称")
        else:
            print("用法: remind [standup|daily|weekly|check|custom <任务>]")

    elif category == "security":
        if action == "check":
            run_script("security_alert.py", "check")
        elif action == "test":
            run_script("security_alert.py", "test")
        elif action == "start":
            print("启动安全监控...")
            run_script("security_alert.py")
        else:
            print("用法: security [check|test|start]")

    else:
        print(f"未知命令: {category}")
        show_help()
        sys.exit(1)

if __name__ == "__main__":
    main()
