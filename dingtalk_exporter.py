import subprocess
import json
import csv
import os
import re

# ===================================================================
#  配置（填入任一即可运行，优先级从上到下）
# ===================================================================
#
#  【如何获取 userId】
#    终端运行: dws contact user search --query "姓名"
#    返回的 "userId" 字段即为纯数字 ID，例如 01451115225823122525
#
#  【如何获取群聊 chatId (openConversationId)】
#    终端运行: dws chat search --query "群名称关键词"
#    返回的 "openConversationId" 字段，例如 cidHd1ULwfUCaIhH415HS...
#
# ===================================================================

# --- 单聊模式（二选一，填入一个即可）---
USER_ID = ''                # 对方 userId（纯数字ID，获取方式见上方注释）
TARGET_NAME = ''            # 对方姓名（脚本自动搜索 userId，无需手动查询）

# --- 群聊模式（二选一，填入一个即可）---
CHAT_ID = ''                # 群聊 openConversationId（获取方式见上方注释）
CHAT_NAME = ''              # 群名称（脚本自动搜索群聊 ID，无需手动查询）

# --- 通用配置 ---
OUTPUT_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chat_records.csv')
TIME_START = '2027-01-01 23:59:59'  # 从需要的时间往前拉
LIMIT = 100
# =========================

def run_dws_json(args):
    """执行 dws 命令并返回 JSON 结果"""
    cmd = f'dws {args} --format json'
    result = subprocess.run(
        ['powershell', '-NoProfile', '-Command', cmd],
        capture_output=True, text=True, encoding='utf-8',
        timeout=120
    )
    if result.returncode != 0:
        print(f"Error (rc={result.returncode}): {result.stderr[:500]}")
        return None
    stdout = result.stdout.strip()
    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        match = re.search(r'\{.*\}', stdout, re.DOTALL)
        if match:
            return json.loads(match.group())
        print(f"JSON decode error, stdout preview: {stdout[:300]}")
        return None

def get_target_id_by_name(name):
    """通过姓名搜索同事，返回 (user_id, open_dingtalk_id)"""
    data = run_dws_json(f'contact user search --query "{name}"')
    if not data or not data.get('success'):
        print(f"搜索用户 '{name}' 失败")
        return None, None

    items = data.get('result', {}).get('items', [])
    if not items:
        print(f"未找到用户: {name}")
        return None, None

    if len(items) > 1:
        print(f"找到 {len(items)} 个 '{name}'，使用第一个匹配项（如有同名请精确搜索）:")
        for i, item in enumerate(items):
            print(f"  [{i}] {item.get('name')} - userId: {item.get('userId')}")

    user = items[0]
    user_id = user.get('userId', '')
    odt_id = user.get('openDingTalkId', '')
    print(f"目标用户: {user.get('name')} (userId={user_id}, openDingTalkId={odt_id})")
    return user_id, odt_id

def get_chat_id_by_name(name):
    """通过群名称搜索群聊，返回 openConversationId"""
    data = run_dws_json(f'chat search --query "{name}"')
    if not data or not data.get('success'):
        print(f"搜索群聊 '{name}' 失败")
        return None

    items = data.get('result', {}).get('items', [])
    if not items:
        print(f"未找到群聊: {name}")
        return None

    if len(items) > 1:
        print(f"找到 {len(items)} 个群聊，使用第一个匹配项:")
        for i, item in enumerate(items):
            print(f"  [{i}] {item.get('title')} (id={item.get('openConversationId')})")

    chat = items[0]
    cid = chat.get('openConversationId', '')
    print(f"目标群聊: {chat.get('title')} (openConversationId={cid})")
    return cid

def fetch_direct_messages(time_point, target_id, use_odt=False):
    """拉取单聊消息"""
    if use_odt:
        id_flag = f'--open-dingtalk-id "{target_id}"'
    else:
        id_flag = f'--user "{target_id}"'

    args = (
        f'chat message list-direct '
        f'{id_flag} '
        f'--time "{time_point}" '
        f'--forward=false '
        f'--limit {LIMIT}'
    )
    return run_dws_json(args)

def fetch_group_messages(time_point, chat_id):
    """拉取群聊消息"""
    args = (
        f'chat message list '
        f'--group "{chat_id}" '
        f'--time "{time_point}" '
        f'--forward=false '
        f'--limit {LIMIT}'
    )
    return run_dws_json(args)

def main():
    """根据配置自动选择单聊或群聊模式导出消息"""
    # ---- 判断模式并获取 fetch 函数和参数 ----
    mode = None       # 'direct' | 'group'
    fetch_fn = None   # fetch_direct_messages | fetch_group_messages
    fetch_args = {}   # 传给 fetch_fn 的额外参数

    # 单聊优先
    if USER_ID:
        mode = 'direct'
        fetch_fn = fetch_direct_messages
        fetch_args = {'target_id': USER_ID, 'use_odt': False}
        print(f"[单聊模式] userId: {USER_ID}")
    elif TARGET_NAME:
        user_id, odt_id = get_target_id_by_name(TARGET_NAME)
        if user_id:
            mode = 'direct'
            fetch_fn = fetch_direct_messages
            fetch_args = {'target_id': user_id, 'use_odt': False}
        elif odt_id:
            mode = 'direct'
            fetch_fn = fetch_direct_messages
            fetch_args = {'target_id': odt_id, 'use_odt': True}
        else:
            print("无法获取目标用户 ID，请检查 TARGET_NAME 或手动设置 USER_ID")
            return
    elif CHAT_ID:
        mode = 'group'
        fetch_fn = fetch_group_messages
        fetch_args = {'chat_id': CHAT_ID}
        print(f"[群聊模式] openConversationId: {CHAT_ID}")
    elif CHAT_NAME:
        cid = get_chat_id_by_name(CHAT_NAME)
        if cid:
            mode = 'group'
            fetch_fn = fetch_group_messages
            fetch_args = {'chat_id': cid}
        else:
            print("无法获取群聊 ID，请检查 CHAT_NAME 或手动设置 CHAT_ID")
            return
    else:
        print("请设置以下任一配置：")
        print("  单聊: USER_ID 或 TARGET_NAME")
        print("  群聊: CHAT_ID 或 CHAT_NAME")
        return

    all_messages = []
    seen_ids = set()
    time_point = TIME_START

    while True:
        print(f"Fetching messages before {time_point}...")
        data = fetch_fn(time_point, **fetch_args)
        if not data or not data.get('success'):
            print("Fetch failed or no more data")
            break

        messages = data.get('result', {}).get('messages', [])
        if not messages:
            print("No more messages")
            break

        new_count = 0
        for msg in messages:
            mid = msg.get('openMessageId', '')
            if mid and mid not in seen_ids:
                seen_ids.add(mid)
                all_messages.append(msg)
                new_count += 1

        print(f"  Got {len(messages)} messages, {new_count} new (total: {len(all_messages)})")

        has_more = data.get('result', {}).get('hasMore', False)
        if not has_more:
            print("No more pages")
            break

        oldest_time = messages[-1].get('createTime')
        if oldest_time == time_point:
            break
        time_point = oldest_time

    print(f"\nTotal: {len(all_messages)} messages")

    if not all_messages:
        print("No messages to export")
        return

    all_messages.sort(key=lambda m: m.get('createTime', ''))

    count = 0
    with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['时间', '发送者', '内容'])
        for msg in all_messages:
            writer.writerow([
                msg.get('createTime', ''),
                msg.get('sender', ''),
                msg.get('content', '')
            ])
            count += 1

    print(f"Exported {count} rows to: {OUTPUT_CSV}")

if __name__ == '__main__':
    main()
