# roundtable-discussion-skill

`roundtable-discussion` 是一个 [Agent Skill](https://agentskills.io)（技能包）。对支持子 agent 的 AI 编程助手说一句「让几个 agent 讨论一下 <议题>」，助手会派出若干个子 agent 开一场无领导小组讨论，结束时给出会议总结，并把逐轮发言保存在一个 Markdown 文件里。

完整的主办流程和提示词模板在 [skills/roundtable-discussion/SKILL.md](skills/roundtable-discussion/SKILL.md)。

## 安装

**macOS / Linux / Windows Git Bash：**

```bash
curl -fsSL https://raw.githubusercontent.com/Arshdelight/roundtable-discussion-skill/main/install.sh | bash
```

**Windows PowerShell：**

```powershell
irm https://raw.githubusercontent.com/Arshdelight/roundtable-discussion-skill/main/install.ps1 | iex
```

安装脚本需要 `git`。它默认把 skill 装到 `~/.agents/skills/roundtable-discussion`，并在 `~/.cache/roundtable-discussion-skill` 留一份仓库浅克隆缓存。

skill 自带的两个脚本只用 Python 标准库，需要 `python` 在 PATH 里。

### 安装到指定目录

不同工具读取的 skills 目录不同。bash 用 `--target` 指定；PowerShell 先把脚本存成文件，再用 `-Target` 指定：

```bash
curl -fsSL https://raw.githubusercontent.com/Arshdelight/roundtable-discussion-skill/main/install.sh | bash -s -- --target ~/.zcode/skills
```

```powershell
irm https://raw.githubusercontent.com/Arshdelight/roundtable-discussion-skill/main/install.ps1 -OutFile "$env:TEMP\roundtable-discussion-install.ps1"
& "$env:TEMP\roundtable-discussion-install.ps1" -Target "$HOME\.zcode\skills"
```

### 手动安装

```bash
git clone https://github.com/Arshdelight/roundtable-discussion-skill.git
cp -R roundtable-discussion-skill/skills/roundtable-discussion ~/.agents/skills/
```

## 快速开始

装好后对助手说一句话，例如：

```text
用 roundtable-discussion 开一场讨论：2030 年的世界会变成什么样子？派 7 个 agent，开 3 轮。
```

人数和轮数可以不写，助手会按议题定：议题能拆出几个不同的切入点就派几个人（一般 4 到 7 个），默认开 3 轮。触发它的说法还有「开一场圆桌讨论」「让几个角度评审一下这个方案」。

之后发生的事：

1. 助手定盘子：议题、每个子 agent 的切入点、旁观方式、轮数，然后建好讨论文件 `discussion-<议题简称>.md`。
2. 第 1 轮：所有子 agent 并行写下开场观点。
3. 第 2 轮起：每个子 agent 先读上一轮的发言，再写自己这一轮的一条。每个人的发言都只针对上一轮。没有新内容的人可以只倾听、不写。
4. 每轮结束：助手决定继续、暂停还是结束。暂停后可以随时续开，会议状态都在文件里。
5. 结束：一位参与者读完整场，把会议总结追加到文件末尾。

你自己也可以参加，或者让助手参加：

- 说「我也参加」：每轮开始前助手会把上一轮贴给你，请你发言；不想说就回「跳过」。你的原话由助手原样写进文件。
- 说「你也说说」：助手自己也会作为一个编号的参与者发言，守同样的规则。

## 讨论文件

所有发言都在一个文件里，一行一条。参与者按 1号、2号、3号 编号，不用人名。示例：

```text
- **[R1 | 1号 | 2026-12-06 12:17:53]** 开场观点……
- **[R2 | 3号 | 2026-12-06 12:20:31]** 我不同意 1号说的……
```

平时不需要手动操作这个文件，agent 会通过两个脚本读写它。想自己回看时可以用下面的命令，`F` 是讨论文件的路径：

| 做什么 | 命令 |
|---|---|
| 开会前建文件 | `python scripts/discussion_write.py --file F --init --topic "议题"` |
| 写一条发言 | `python scripts/discussion_write.py --file F --round N --speaker 几号 --stdin` |
| 读第 n 轮 | `python scripts/discussion_read.py --file F --round n` |
| 读最新一轮 / 前 n 轮 / 全部 | `discussion_read.py --file F --last` / `--upto n` / `--all` |
| 看会议状态 | `discussion_read.py --file F --status` |
| 追加会议总结 | `discussion_write.py --file F --summary --by 几号 --stdin` |
| 只读会议总结 | `discussion_read.py --file F --summary` |

`scripts/` 在安装后位于 `~/.agents/skills/roundtable-discussion/scripts/`。

## 写入规则

写发言的脚本会拒绝不合规的写入（退出码 2，文件不变）：

- **轮次只能往前走一轮。** 文件里最新的是第 k 轮时，只能写第 k 轮或第 k+1 轮。补写旧轮次、一次跳两轮都会被拒。
- **每人每轮只写一次。** 同一个编号在同一轮里写第二次会被拒。

这两条对用户和主 agent 同样生效。校验和追加在操作系统文件锁里完成，多个 agent 同时写也不会互相插队。

## 旁观方式

助手默认不参与内容，只做会务。它怎么看讨论过程有三种方式，开会时说一句即可切换：

| 方式 | 过程中 | 适合 |
|---|---|---|
| 全程旁观（默认） | 每轮读完，据此决定继续还是结束 | 想让它像主持人一样把关 |
| 仅结尾参考 | 过程中不读，结束后读全篇 | 只想在最后一起看 |
| 只看汇报 | 全程不读，只读最后的会议总结 | 想让它保持中立，或者省上下文 |

## 已验证的范围

2026-12-06 在 Windows（10.0.26300）、Python 3.12.10、Git Bash、ZCode 上实测通过：

- 7 个子 agent 并行写同一轮，3 轮共 21 条发言，没有写入冲突，没有一行损坏。
- 30 个进程同时写同一个文件，30 条全部完整。同一编号同一轮 20 个进程并发，只成功 1 条。持锁进程被杀后，等待的进程随即写入成功。
- 用消息唤醒同一批子 agent 连开 3 轮；由一位参与者写会议总结。
- 主 agent 和用户代写的发言同样受「每人每轮只写一次」约束。含引号、反引号、`$`、emoji 的原话写入后逐字一致。

没有实测：

- 「仅结尾参考」和「只看汇报」两种方式的完整会议。
- 第 2 轮起不能续聊、每轮重新派发新 agent 的路径。
- 靠参与者反馈的「是否需要下一轮」提前结束（那次实测里助手事先宣告了最后一轮）。
- macOS、Linux 上的安装脚本和文件锁。
- ZCode 以外的 AI 助手。

用量参考：那次 7 人 3 轮的实测里，每个子 agent 每轮报出的用量在 8 万到 15 万 token 之间，三轮约 9 分钟（ZCode 的用量统计，只能当估算）。

## 更新

重新运行同一条安装命令即可，脚本会拉取最新的 `main` 并覆盖本地副本。本地改过已安装的 skill 的话，更新会覆盖你的修改。

锁定某个版本：

```bash
curl -fsSL https://raw.githubusercontent.com/Arshdelight/roundtable-discussion-skill/main/install.sh | bash -s -- --ref v1.0.0
```

## 卸载

```bash
rm -rf ~/.agents/skills/roundtable-discussion
```

## 仓库结构

```
roundtable-discussion-skill/
├── skills/
│   └── roundtable-discussion/        # skill 本体（安装时复制的就是这个文件夹）
│       ├── SKILL.md                  # 主办流程、旁观方式、提示词模板
│       └── scripts/
│           ├── discussion_write.py   # 建文件、写发言、写会议总结
│           └── discussion_read.py    # 按轮读发言、看状态、读总结
├── install.sh                        # 安装/更新脚本（bash）
├── install.ps1                       # 安装/更新脚本（PowerShell）
├── VERSION                           # 当前版本号（与 git tag 对应）
└── README.md
```

## License

[MIT](LICENSE)
