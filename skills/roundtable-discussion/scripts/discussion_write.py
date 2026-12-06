#!/usr/bin/env python3
"""讨论文件的写入脚本：建文件、追加一条发言、追加会议总结。

讨论文件（discussion-<议题>.md）里一行就是一条发言：

    - **[R2 | 2号 | 2026-12-06 14:02:11]** 发言内容……

用法：
    python discussion_write.py --file F --init --topic "议题" [--participants "名单"]
    python discussion_write.py --file F --round N --speaker 几号 --stdin
    python discussion_write.py --file F --summary --by 几号 --stdin

写发言时脚本会把关，不满足就拒绝（退出码 2，文件一个字都不动）：
    * 轮次不能倒退，也不能跳轮：文件里最新的是第 k 轮时，只能写第 k 轮或第 k+1 轮。
    * 每人每轮只能写一次。

退出码：0 成功；2 被规则拒绝或参数不对；1 其它错误（文件读写等）。
"""

import argparse
import os
import re
import sys
import time
from contextlib import contextmanager
from datetime import datetime

# 一条发言固定占一行，格式固定，读取脚本靠这个格式认出每条发言
ENTRY_RE = re.compile(
    r'^- \*\*\[R(\d+) \| ([^|\]\n]+?) \| (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]\*\* (.*)$'
)
SUMMARY_START_RE = re.compile(r'^<!-- summary:after-round=(\d+) -->$')
SUMMARY_END = '<!-- /summary -->'
LOCK_TIMEOUT = 30  # 等锁最多等多少秒


class Rejected(Exception):
    """违反讨论规则，拒绝写入。"""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f'参数不对：{message}（用 -h 看用法）', file=sys.stderr)
        sys.exit(2)


def setup_io():
    """按 UTF-8 收发中文，避开 Windows 本地编码（如 GBK）。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError):
            pass
    if sys.stdin is not None:
        try:
            # 输入不用 replace：编码不对时宁可报错，也不把乱码写进文件
            sys.stdin.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError):
            pass


def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def one_line(text, sep='<br>'):
    """压成一行。发言里的换行变成 <br>（用 Markdown 看时会还原成换行）。"""
    return re.sub(r'\s*[\r\n]+\s*', sep, text.strip())


def read_text(path):
    """读出整个文件；文件不存在就当是空的。"""
    if not os.path.exists(path):
        return ''
    try:
        with open(path, 'r', encoding='utf-8', newline='') as f:
            return f.read().replace('\r\n', '\n')
    except UnicodeDecodeError:
        raise ValueError(f'{path} 不是 UTF-8 编码，脚本读不了。') from None


def append_text(path, text):
    # 按字节追加，不经过 Windows 的换行转换，文件里始终是 LF
    with open(path, 'ab') as f:
        f.write(text.encode('utf-8'))


def parse(text):
    """解析出全部发言：[(轮次, 发言者, 时间, 内容), ...]，按文件里的先后顺序。

    会议总结块里的行不算发言，免得汇报员引用某条发言的原文时被当成新发言。
    """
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


@contextmanager
def exclusive_lock(path, timeout=LOCK_TIMEOUT):
    """给讨论文件加独占锁。锁的是旁边的 .lock 文件，所以别人照常读讨论文件。

    用操作系统自带的文件锁：进程哪怕被杀，锁也会自动释放，不会把会议卡死。
    没有这把锁，几个 agent 同时写时"查轮次、查是否发过言、追加"会被插队，
    每人每轮一次的规则就守不住了。
    """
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
                    raise RuntimeError(f'讨论文件正被别人占着，等了 {timeout} 秒也没拿到：{path}')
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


def check_dir(path):
    folder = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(folder):
        raise ValueError(f'目录不存在：{folder}')


def check_name(name, what):
    name = (name or '').strip()
    if not name:
        raise ValueError(f'{what}不能为空')
    # 名字要原样放进 [R轮 | 名字 | 时间]，这几个字符会搅乱格式
    if len(name) > 40 or re.search(r'[|\[\]*\r\n]', name):
        raise ValueError(f'{what}里不能有 | [ ] * 或换行，也不能超过 40 个字符：{name!r}')
    return name


def read_content(args, what):
    """发言/总结内容有三个来源，必须且只能选一个。"""
    chosen = [args.stdin, args.content is not None, args.content_file is not None]
    if sum(chosen) != 1:
        raise ValueError(f'{what}三选一：--stdin（配 heredoc）/ --content "文字" / --content-file 路径')
    try:
        if args.content is not None:
            content = args.content
        elif args.content_file is not None:
            with open(args.content_file, 'r', encoding='utf-8') as f:
                content = f.read()
        else:
            content = sys.stdin.read()
    except UnicodeDecodeError:
        raise ValueError(f'{what}不是 UTF-8 编码，读不出来；可以改用 --content-file 传一个 UTF-8 文件。') from None
    if not content.strip():
        raise ValueError(f'{what}是空的')
    return content


def init_file(args):
    if not (args.topic or '').strip():
        raise ValueError('--init 需要 --topic 写明议题')
    participants = one_line(args.participants, sep=' ') if args.participants else ''
    with exclusive_lock(args.file):
        if read_text(args.file).strip():
            raise Rejected(f'{args.file} 已经有内容了，不能重复初始化；要重开一场请换个文件名。')
        head = [
            '# 无领导小组讨论记录',
            '',
            f'- 议题：{one_line(args.topic, sep=" ")}',
            f'- 开始时间：{now()}',
        ]
        if participants:
            head.append(f'- 参与者：{participants}')
        head += ['', '## 发言记录', '']
        append_text(args.file, '\n'.join(head))
    print(f'已建讨论文件：{args.file}')


def write_turn(args):
    if args.round is None or not args.speaker:
        raise ValueError('写发言需要 --round（第几轮）和 --speaker（发言者的编号，如 2号）')
    if args.round < 1:
        raise ValueError('--round 从 1 开始')
    speaker = check_name(args.speaker, '发言者编号')
    body = one_line(read_content(args, '发言内容'))

    with exclusive_lock(args.file):
        text = read_text(args.file)
        entries = parse(text)
        current = max((e[0] for e in entries), default=0)

        # 规则一：轮次只能往前走，最多往前走一轮
        if not current <= args.round <= current + 1:
            if current == 0:
                raise Rejected('讨论里还没有任何发言，只能写第 1 轮。')
            if args.round < current:
                raise Rejected(
                    f'第 {args.round} 轮已经过去了（现在是第 {current} 轮），'
                    f'只能写第 {current} 或第 {current + 1} 轮。'
                )
            raise Rejected(
                f'现在才是第 {current} 轮，不能直接跳到第 {args.round} 轮；'
                f'只能写第 {current} 或第 {current + 1} 轮。'
            )
        # 规则二：每人每轮只写一次
        spoken = [e for e in entries if e[0] == args.round]
        if any(e[1] == speaker for e in spoken):
            raise Rejected(f'「{speaker}」在第 {args.round} 轮已经发过言了，每人每轮只能写一次。')

        # 文件不存在就顺手建一个只有标题的；末尾缺换行就补一个，保证新发言另起一行
        lead = '\n' if text and not text.endswith('\n') else ''
        if not text:
            lead = f'# 无领导小组讨论记录\n\n- 开始时间：{now()}\n\n## 发言记录\n\n'
        elif text.endswith(SUMMARY_END + '\n'):
            lead = '\n'  # 接在会议总结后面写，中间空一行
        append_text(args.file, f'{lead}- **[R{args.round} | {speaker} | {now()}]** {body}\n')

    print(f'已写入：第 {args.round} 轮 · {speaker}（本轮第 {len(spoken) + 1} 条发言）')


def write_summary(args):
    by = check_name(args.by, '写总结的人的编号')
    content = read_content(args, '会议总结')
    if SUMMARY_END in content:
        raise ValueError(f'会议总结里不能包含结束标记 {SUMMARY_END}')

    with exclusive_lock(args.file):
        current = max((e[0] for e in parse(read_text(args.file))), default=0)
        append_text(
            args.file,
            f'\n<!-- summary:after-round={current} -->\n'
            f'## 会议总结（截至第 {current} 轮 · 汇报人：{by} · {now()}）\n\n'
            f'{content.strip()}\n\n'
            f'{SUMMARY_END}\n',
        )
    print(f'会议总结已写入（截至第 {current} 轮 · 汇报人：{by}）')


def build_parser():
    p = Parser(
        description='讨论文件的写入脚本：建文件、追加一条发言、追加会议总结。'
                    '不带 --init / --summary 就是写一条发言。'
    )
    p.add_argument('--file', required=True, help='讨论文件路径，如 discussion-2030.md')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--init', action='store_true', help='开会前建文件，写上开头信息')
    mode.add_argument('--summary', action='store_true', help='追加一份会议总结')
    p.add_argument('--topic', help='--init 时：议题')
    p.add_argument('--participants', help='--init 时：参与者名单，可省略')
    p.add_argument('--round', type=int, help='这是第几轮（从 1 开始）')
    p.add_argument('--speaker', help='发言者的编号，如 2号')
    p.add_argument('--by', help='--summary 时：写总结的人的编号，如 3号')
    source = p.add_mutually_exclusive_group()
    source.add_argument('--stdin', action='store_true', help='内容从标准输入读（推荐配 heredoc）')
    source.add_argument('--content', help='内容直接写在参数里')
    source.add_argument('--content-file', help='内容从一个 UTF-8 文本文件里读')
    return p


def main():
    setup_io()
    args = build_parser().parse_args()
    try:
        check_dir(args.file)
        if args.init:
            init_file(args)
        elif args.summary:
            write_summary(args)
        else:
            write_turn(args)
    except Rejected as e:
        print(f'拒绝写入：{e}', file=sys.stderr)
        sys.exit(2)
    except ValueError as e:
        print(f'错误：{e}', file=sys.stderr)
        sys.exit(2)
    except (OSError, RuntimeError) as e:
        print(f'错误：读写文件出问题 —— {e}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
