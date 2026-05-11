#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""部署通知脚本 - 接收Git webhook并发送飞书通知"""

import json
import subprocess
import sys
from datetime import datetime

# 配置
CONFIG = {
    "user_id": "ou_1c603c7f80aa8d7687e6ad82f021c0f8",
    "project_name": "我的项目",
}

def send_deploy_notification(status, branch, commit_msg, author, details=""):
    """发送部署通知"""
    try:
        emoji = "✅" if status == "success" else "❌"
        title = f"{emoji} 部署{ '成功' if status == 'success' else '失败' } - {CONFIG['project_name']}"

        content = f"""
项目: {CONFIG['project_name']}
分支: {branch}
提交: {commit_msg}
作者: {author}
时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
{details}
""".strip()

        cmd = [
            "lark-cli", "im", "+messages-send",
            "--user-id", CONFIG["user_id"],
            "--text", f"{title}\n{content}"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.returncode == 0
    except Exception as e:
        print(f"发送通知失败: {e}")
        return False

def parse_github_webhook(payload):
    """解析GitHub webhook payload"""
    try:
        data = json.loads(payload)

        # 处理push事件
        if 'ref' in data:
            branch = data['ref'].replace('refs/heads/', '')
            commit_msg = data['head_commit']['message'] if 'head_commit' in data else '未知'
            author = data['pusher']['name'] if 'pusher' in data else '未知'
            return {
                'event': 'push',
                'branch': branch,
                'commit_msg': commit_msg,
                'author': author
            }

        # 处理GitHub Actions工作流事件
        if 'workflow_run' in data:
            run = data['workflow_run']
            return {
                'event': 'workflow_run',
                'status': run.get('conclusion', 'unknown'),
                'branch': run.get('head_branch', 'unknown'),
                'commit_msg': run.get('head_commit', {}).get('message', '未知'),
                'author': run.get('actor', {}).get('login', '未知'),
                'details': f"工作流: {run.get('name', 'unknown')}\n运行时间: {run.get('run_started_at', '未知')}"
            }

        return None
    except Exception as e:
        print(f"解析webhook失败: {e}")
        return None

def parse_gitlab_webhook(payload):
    """解析GitLab webhook payload"""
    try:
        data = json.loads(payload)

        if 'ref' in data:
            branch = data['ref'].replace('refs/heads/', '')
            commit_msg = data['commits'][0]['message'] if data.get('commits') else '未知'
            author = data['user_name'] if 'user_name' in data else '未知'
            return {
                'event': 'push',
                'branch': branch,
                'commit_msg': commit_msg,
                'author': author
            }

        return None
    except Exception as e:
        print(f"解析webhook失败: {e}")
        return None

def main():
    """主函数 - 从stdin读取webhook数据"""
    if len(sys.argv) < 2:
        print("用法: python deploy_notify.py <github|gitlab>")
        sys.exit(1)

    platform_type = sys.argv[1]
    payload = sys.stdin.read()

    if platform_type == 'github':
        data = parse_github_webhook(payload)
    elif platform_type == 'gitlab':
        data = parse_gitlab_webhook(payload)
    else:
        print(f"不支持的平台: {platform_type}")
        sys.exit(1)

    if data:
        if data['event'] == 'workflow_run':
            send_deploy_notification(
                data['status'],
                data['branch'],
                data['commit_msg'],
                data['author'],
                data.get('details', '')
            )
        else:
            # push事件默认发送成功通知
            send_deploy_notification(
                'success',
                data['branch'],
                data['commit_msg'],
                data['author'],
                '代码已推送'
            )
        print("通知已发送")
    else:
        print("无法解析webhook数据")

if __name__ == "__main__":
    main()
