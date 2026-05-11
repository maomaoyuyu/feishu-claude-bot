#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日任务提醒脚本"""

import json
import subprocess
import sys
from datetime import datetime, timedelta

# 配置
CONFIG = {
    "user_id": "ou_1c603c7f80aa8d7687e6ad82f021c0f8",
    "standup_time": "09:30",  # 站会提醒时间
    "daily_report_time": "17:30",  # 日报提醒时间
    "tasks": [
        {
            "name": "提交昨日工作进度",
            "time": "09:00",
            "days": [1, 2, 3, 4, 5]  # 周一到周五
        },
        {
            "name": "参加每日站会",
            "time": "09:30",
            "days": [1, 2, 3, 4, 5]
        },
        {
            "name": "填写今日工作计划",
            "time": "10:00",
            "days": [1, 2, 3, 4, 5]
        },
        {
            "name": "提交日报",
            "time": "17:30",
            "days": [1, 2, 3, 4, 5]
        },
        {
            "name": "检查本周任务进度",
            "time": "16:00",
            "days": [5]  # 周五
        }
    ]
}

def send_reminder(title, content):
    """发送飞书提醒"""
    try:
        cmd = [
            "lark-cli", "im", "+messages-send",
            "--user-id", CONFIG["user_id"],
            "--text", f"{title}\n{content}"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.returncode == 0
    except Exception as e:
        print(f"发送提醒失败: {e}")
        return False

def standup_reminder():
    """站会提醒"""
    title = "📢 每日站会提醒"
    content = """
各位同事，每日站会即将开始！

请准备：
1. 昨日完成的工作
2. 今日计划
3. 遇到的阻塞问题

会议时间：9:30
会议链接：[点击加入]
    """.strip()
    send_reminder(title, content)

def daily_report_reminder():
    """日报提醒"""
    title = "📝 日报提醒"
    content = """
下班前请记得提交今日日报！

日报内容应包括：
- 今日完成的工作
- 遇到的问题及解决方案
- 明日计划

提交地址：[日报系统]
    """.strip()
    send_reminder(title, content)

def task_deadline_reminder(task_name, deadline):
    """任务截止提醒"""
    title = "⏰ 任务截止提醒"
    content = f"""
任务：{task_name}
截止时间：{deadline}

请及时完成或调整进度！
    """.strip()
    send_reminder(title, content)

def weekly_summary():
    """周报提醒"""
    title = "📊 周报提醒"
    content = """
周五啦！请记得：
1. 完成本周工作总结
2. 更新项目进度
3. 规划下周任务

周报提交截止时间：周五 18:00
    """.strip()
    send_reminder(title, content)

def send_custom_reminder(task_name, note=""):
    """发送自定义提醒"""
    title = f"⏰ 提醒: {task_name}"
    content = f"时间到了！{note}".strip()
    send_reminder(title, content)

def check_and_send_reminders():
    """检查并发送所有到期提醒"""
    now = datetime.now()
    current_time = now.strftime("%H:%M")
    current_weekday = now.weekday() + 1  # 1=周一, 7=周日

    for task in CONFIG["tasks"]:
        if current_weekday in task["days"] and task["time"] == current_time:
            send_custom_reminder(task["name"])
            print(f"[{now}] 发送提醒: {task['name']}")

def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法:")
        print("  python daily_reminder.py standup      - 发送站会提醒")
        print("  python daily_reminder.py daily-report - 发送日报提醒")
        print("  python daily_reminder.py weekly       - 发送周报提醒")
        print("  python daily_reminder.py check        - 检查并发送到期提醒")
        print("  python daily_reminder.py custom \"任务名\" - 发送自定义提醒")
        sys.exit(1)

    action = sys.argv[1]

    if action == "standup":
        standup_reminder()
    elif action == "daily-report":
        daily_report_reminder()
    elif action == "weekly":
        weekly_summary()
    elif action == "check":
        check_and_send_reminders()
    elif action == "custom":
        if len(sys.argv) < 3:
            print("请提供任务名称")
            sys.exit(1)
        send_custom_reminder(sys.argv[2])
    else:
        print(f"未知操作: {action}")
        sys.exit(1)

if __name__ == "__main__":
    main()
