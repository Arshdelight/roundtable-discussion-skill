#!/usr/bin/env python3
"""讨论文件的读取脚本：按轮读发言、看会议状态、读会议总结。

用法（几种读法选一个；一个都不选就等于 --status）：
    python discussion_read.py --file F --round n     读第 n 轮的发言
    python discussion_read.py --file F --last        读最新一轮
    python discussion_read.py --file F --upto n      读第 1 到 n 轮
    python discussion_read.py --file F --all         读开头信息 + 全部发言
    python discussion_read.py --file F --status      看会议状态（当前轮数、每轮谁发言了）
    python discussion_read.py --file F --summary     只读会议总结

退出码：0 成功（要读的那一轮还没有发言也算成功，会明确提示）；1 文件不存在或读不了。
"""

import argparse
import os
import re
import sys
import time
from contextlib import contextmanager

# 和 discussion_write.py 约定好的行格式
ENTRY_RE = re.compile(
    r'^- \*\*\[R(\d+) \| ([^|\]\n]+?) \| (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]\*\* (.*)$'
)
SUMMARY_START_RE = re.compile(r'^<!-- summary:after-round=(\d+) -->$')
SUMMARY_END = '<!-- /summary -->'


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f'参数不对：{message}（用 -h 看用法）', file=sys.stderr)
        sys.exit(2)


def setup_io():
    """按 UTF-8 输出中文，避开 Windows 本地编码（如 GBK）。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError):
            pass


def read_text(path):
    try:
        with open(path, 'r', encoding='utf-8', newline='') as f:
            return f.read().replace('\r\n', '\n')
    except UnicodeDecodeError:
        raise ValueError(f'{path} 不是 UTF-8 编码，脚本读不了。') from None


@contextmanager
def exclusive_lock(path, timeout):
    """和写入脚本用同一把操作系统文件锁（旁边的 .lock 文件）。"""
    f = open(path + '.lock', 'a+b')
    locked = False
    try:
        deadline = time.monotonic() + timeout
        while True:
            try:
                f.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise RuntimeError('busy')
                time.sleep(0.05)
        yield
    finally:
        try:
            if locked:
                f.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass  # 关闭句柄时系统也会把锁放掉
        finally:
            f.close()


def read_quietly(path):
    """拿着锁读，避免读到写了一半的行；两秒还拿不到锁就直接读，最多少看到最后一条。"""
    try:
        with exclusive_lock(path, timeout=2):
            return read_text(path)
    except RuntimeError:
        return read_text(path)


def parse(text):
    """解析出全部发言：[(轮次, 发言者, 时间, 内容), ...]。会议总结块里的行不算发言。"""
    entries = []
    in_summary = False
    for line in text.split('\n'):
        if SUMMARY_START_RE.match(line):
            in_summary = True
        elif line.strip() == SUMMARY_END:
            in_summary = False
        elif in_summary:
            continue
        else:
            m = ENTRY_RE.match(line)
            if m:
                entries.append((int(m.group(1)), m.group(2), m.group(3), m.group(4)))
    return entries


def last_summary(text):
    """最后一份会议总结的正文；还没写过总结就返回 None。"""
    blocks = re.findall(
        r'^<!-- summary:after-round=\d+ -->\n(.*?)\n?<!-- /summary -->',
        text, flags=re.S | re.M,
    )
    return blocks[-1].strip('\n') if blocks else None


def preamble(text):
    """第一条发言之前的非空行：标题、议题、参与者这些开头信息。"""
    lines = []
    for line in text.split('\n'):
        if ENTRY_RE.match(line) or SUMMARY_START_RE.match(line):
            break
        if line.strip():
            lines.append(line)
    return lines


def format_round(number, items, title=None):
    lines = [f'== {title or f"第 {number} 轮"} · {len(items)} 条发言 ==']
    for speaker, stamp, content in items:
        # 写入时换行被压成了 <br>，这里还原；续行缩进，免得被看成新的发言
        first, *rest = content.replace('<br>', '\n').split('\n')
        lines.append(f'[{stamp[5:16]}] {speaker}：{first}')  # 只显示 月-日 时:分
        lines.extend('    ' + x for x in rest)
    return '\n'.join(lines)


def print_status(text, rounds):
    topic = re.search(r'^- 议题：(.*)$', text, flags=re.M)
    print(f'议题：{topic.group(1) if topic else "（未填写）"}')
    current = max(rounds, default=0)
    if current == 0:
        print('当前轮数：0（还没有人发言，只能写第 1 轮）')
    else:
        print(f'当前轮数：{current}（可以写第 {current} 或第 {current + 1} 轮）')
    for number in sorted(rounds):
        names = [speaker for speaker, _, _ in rounds[number]]
        print(f'第 {number} 轮（{len(names)} 人）：' + '、'.join(names))
    blocks = re.findall(r'^<!-- summary:after-round=(\d+) -->$', text, flags=re.M)
    if blocks:
        print(f'会议总结：已有 {len(blocks)} 份，最新一份截至第 {blocks[-1]} 轮（用 --summary 读）')
    else:
        print('会议总结：还没有')


def build_parser():
    p = Parser(description='讨论文件的读取脚本：按轮读发言、看会议状态、读会议总结。')
    p.add_argument('--file', required=True, help='讨论文件路径')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--round', type=int, help='读第 n 轮')
    mode.add_argument('--last', action='store_true', help='读最新一轮')
    mode.add_argument('--upto', type=int, metavar='n', help='读第 1 到 n 轮')
    mode.add_argument('--all', action='store_true', dest='read_all', help='读开头信息和全部发言')
    mode.add_argument('--status', action='store_true', help='看会议状态')
    mode.add_argument('--summary', action='store_true', help='只读会议总结')
    return p


def main():
    setup_io()
    args = build_parser().parse_args()
    if not os.path.exists(args.file):
        sys.exit(f'错误：找不到讨论文件 {args.file}')
    try:
        text = read_quietly(args.file)
    except (OSError, ValueError) as e:
        sys.exit(f'错误：{e}')

    rounds = {}
    for number, speaker, stamp, content in parse(text):
        rounds.setdefault(number, []).append((speaker, stamp, content))
    current = max(rounds, default=0)

    if args.summary:
        summary = last_summary(text)
        print(summary if summary is not None else '还没有会议总结。')
    elif args.read_all:
        for line in preamble(text):
            print(line)
        for number in sorted(rounds):
            print(format_round(number, rounds[number]))
    elif args.upto is not None:
        numbers = [n for n in sorted(rounds) if n <= args.upto]
        if not numbers:
            print(f'第 1 到 {args.upto} 轮还没有任何发言。')
        for number in numbers:
            print(format_round(number, rounds[number]))
    elif args.last:
        if current == 0:
            print('还没有任何发言。')
        else:
            print(format_round(current, rounds[current], title=f'第 {current} 轮（最新一轮）'))
    elif args.round is not None:
        if args.round in rounds:
            print(format_round(args.round, rounds[args.round]))
        else:
            print(f'第 {args.round} 轮还没有任何发言。')
    else:
        print_status(text, rounds)


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        # 输出被 `| head` 之类提前关掉了：不算错误，安静退出
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(0)
