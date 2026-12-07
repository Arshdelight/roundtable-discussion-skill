#!/usr/bin/env python3
"""消息流的读取脚本：按游标读新消息、看状态、读会议总结。

用法（几种读法选一个；一个都不选就等于 --status）：
    python discussion_read.py --file F --from a     读坐标 a 之后的消息，末尾给出新坐标 b
    python discussion_read.py --file F --all        读开头信息 + 全部消息
    python discussion_read.py --file F --status     看状态（条数/上限、每位条数）
    python discussion_read.py --file F --summary    只读会议总结

坐标就是消息的编号。--from a 没有新消息时，坐标仍是 a；有新消息时返回末尾编号 b，
下次再读就用 b。参会者各自记住自己的坐标，只读自己没读过的。

退出码：0 成功；1 文件不存在或读不了。
"""

import argparse
import os
import re
import sys
import time
from contextlib import contextmanager

# 和 discussion_write.py 约定好的行格式
ENTRY_RE = re.compile(
    r'^- \*\*\[#(\d+) \| ([^|\]\n]+?) \| (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]\*\* (.*)$'
)
SUMMARY_START_RE = re.compile(r'^<!-- summary:after-count=(\d+) -->$')
SUMMARY_END = '<!-- /summary -->'
CAP_RE = re.compile(r'^- 总条数上限：(\d+)$', re.M)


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
    """解析出全部消息：[(编号, 发言者, 时间, 内容), ...]。会议总结块里的行不算消息。"""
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
        r'^<!-- summary:after-count=\d+ -->\n(.*?)\n?<!-- /summary -->',
        text, flags=re.S | re.M,
    )
    return blocks[-1].strip('\n') if blocks else None


def preamble(text):
    """第一条消息之前的非空行：标题、议题、参与者、上限这些开头信息。"""
    lines = []
    for line in text.split('\n'):
        if ENTRY_RE.match(line) or SUMMARY_START_RE.match(line):
            break
        if line.strip():
            lines.append(line)
    return lines


def format_message(number, speaker, stamp, content):
    # 写入时换行被压成了 <br>，这里还原；续行缩进，免得被看成新的消息
    first, *rest = content.replace('<br>', '\n').split('\n')
    lines = [f'[#{number} | {stamp[5:16]}] {speaker}：{first}']  # 只显示 月-日 时:分
    lines.extend('    ' + x for x in rest)
    return lines


def print_status(text, entries):
    topic = re.search(r'^- 议题：(.*)$', text, flags=re.M)
    cap = re.search(CAP_RE, text)
    print(f'议题：{topic.group(1) if topic else "（未填写）"}')
    count = len(entries)
    if cap:
        print(f'消息条数：{count} / 上限 {cap.group(1)}')
    else:
        print(f'消息条数：{count}')
    if entries:
        per = {}
        for _, speaker, _, _ in entries:
            per[speaker] = per.get(speaker, 0) + 1
        print('发言：' + '、'.join(f'{s}×{c}' for s, c in per.items()))
        print(f'当前坐标（最后一条）：#{entries[-1][0]}')
    else:
        print('还没有任何消息。')
    marks = re.findall(r'^<!-- summary:after-count=(\d+) -->$', text, flags=re.M)
    if marks:
        print(f'会议总结：已有 {len(marks)} 份，最新一份截至 #{marks[-1]}（用 --summary 读）')
    else:
        print('会议总结：还没有')


def build_parser():
    p = Parser(description='消息流的读取脚本：按游标读新消息、看状态、读会议总结。')
    p.add_argument('--file', required=True, help='消息流文件路径')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--from', type=int, metavar='a', dest='from_cursor',
                      help='读坐标 a 之后的消息，末尾给出新坐标 b（参会者用这个）')
    mode.add_argument('--all', action='store_true', dest='read_all', help='读开头信息和全部消息')
    mode.add_argument('--status', action='store_true', help='看状态')
    mode.add_argument('--summary', action='store_true', help='只读会议总结')
    return p


def main():
    setup_io()
    args = build_parser().parse_args()
    if not os.path.exists(args.file):
        sys.exit(f'错误：找不到消息流文件 {args.file}')
    try:
        text = read_quietly(args.file)
    except (OSError, ValueError) as e:
        sys.exit(f'错误：{e}')

    entries = parse(text)

    if args.summary:
        summary = last_summary(text)
        print(summary if summary is not None else '还没有会议总结。')
    elif args.read_all:
        for line in preamble(text):
            print(line)
        for number, speaker, stamp, content in entries:
            print('\n'.join(format_message(number, speaker, stamp, content)))
    elif args.from_cursor is not None:
        a = args.from_cursor
        newer = [e for e in entries if e[0] > a]
        if not newer:
            print(f'没有 #{a} 之后的新消息，坐标仍是 {a}。')
        else:
            for number, speaker, stamp, content in newer:
                print('\n'.join(format_message(number, speaker, stamp, content)))
            print(f'坐标：{newer[-1][0]}')
    else:
        print_status(text, entries)


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        # 输出被 `| head` 之类提前关掉了：不算错误，安静退出
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(0)
