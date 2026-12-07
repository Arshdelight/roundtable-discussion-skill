# roundtable-discussion-skill

`roundtable-discussion` 是一个 [Agent Skill](https://agentskills.io)（技能包）。对支持子 agent 的 AI 编程助手说一句「让几个 agent 讨论一下 <议题>」，助手只派出一位「会议员」子 agent 去主持一场多轮讨论：会议员按议题自己判断派几个子 agent、各盯什么角度，组织它们逐轮「读上一轮、写本轮」，收场后给出会议总结。逐轮发言保存在一个 Markdown 文件里。

完整的主办流程和提示词模板在 [skills/roundtable-discussion/SKILL.md](skills/roundtable-discussion/SKILL.md)。

## 安装

用 [Skills CLI](https://skills.sh) 安装：

```bash
npx skills add Arshdelight/roundtable-discussion-skill
```

需要 Node.js。不加 `-g` 时装到当前项目：skill 放在 `.agents/skills/roundtable-discussion`，并链接到 CLI 在本机识别到的 AI 助手的 skills 目录。常用选项：

| 选项 | 作用 |
|---|---|
| `-g` | 装到用户级（`~/.agents/skills/`），所有项目可用 |
| `-y` | 跳过确认提示 |
| `-a <agent>` | 只链接到指定的助手，如 `-a zcode` |
| `-l` | 只列出仓库里的 skill，不安装 |

更新和卸载也用它（用户级安装的加 `-g`）：

```bash
npx skills update                          # 更新
npx skills remove roundtable-discussion    # 卸载
```

CLI 通过 HTTPS 克隆 GitHub 仓库。网络不稳时会报 `SKILLS_GIT_CLONE_FAILED`，或者在更新时报 `Failed to check for deleted skills`，重试即可。

skill 自带的两个脚本只用 Python 标准库，需要 `python` 在 PATH 里。

### 手动安装

```bash
git clone https://github.com/Arshdelight/roundtable-discussion-skill.git
cp -R roundtable-discussion-skill/skills/roundtable-discussion ~/.agents/skills/
```

## 快速开始

装好后对助手说一句话，例如：

```text
用 roundtable-discussion 开一场讨论：2030 年的世界会变成什么样子？
```

派几个人、开几轮都不用指定，会议员按议题需要的视角自己判断；想指定也可以，在话里写明（「派 5 个」「多开几轮再收」）。触发它的说法还有「开一场圆桌讨论」「让几个角度评审一下这个方案」「组织一场无领导小组讨论」。

之后发生的事：

1. 助手只做一件事：把议题交给一位「会议员」子 agent，然后等它汇报。默认开会期间助手不被打扰。
2. 会议员建好讨论文件 `discussion-<议题简称>.md`，自己定参与者的编号和切入点。
3. 第 1 轮：所有参与者并行写下开场观点。第 2 轮起：先读上一轮，再各写一条短发言（一次只说一个点），也可以只倾听。
4. 收场看信号，不数轮数：还想继续的人变少、发言开始重复，就收。由一位参与者读完整场，把会议总结追加到文件末尾。
5. 助手向你转达：讨论文件路径、参与者、轮数、会议总结。

你自己也可以参加，或者让助手参加：

- 说「我也参加」：每轮结束会议员会停下来，助手把上一轮贴给你，请你发言；不想说就回「跳过」。你的原话由助手原样写进文件。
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

`scripts/` 在安装后位于 skill 目录下的 `scripts/`。

## 写入规则

写发言的脚本会拒绝不合规的写入（退出码 2，文件不变）：

- **轮次只能往前走一轮。** 文件里最新的是第 k 轮时，只能写第 k 轮或第 k+1 轮。补写旧轮次、一次跳两轮都会被拒。
- **每人每轮只写一次。** 同一个编号在同一轮里写第二次会被拒。

这两条对用户和主 agent 同样生效。校验和追加在操作系统文件锁里完成，多个 agent 同时写也不会互相插队。

## 你会看到什么

默认只有结尾一次汇报：讨论文件路径和会议总结，开会期间助手不被打扰。想跟过程就参加（每轮都能看到上一轮的发言），或者随时说「把第 n 轮发言给我看」，助手用读取脚本调出来。

发言是短句，一轮一波，像真实开会的一来一回；暂停后随时可以续开，会议状态都在文件里。

## 已验证的范围

2026-12-06（v1.0.0，当时是主 agent 直接主持的旧架构）在 Windows（10.0.26300）、Python 3.12.10、Git Bash、ZCode、Skills CLI 1.10.1 上实测：

- 用 Skills CLI 做了一次项目级的安装、列表、更新、卸载。
- 7 个子 agent 并行写同一轮，3 轮共 21 条发言，没有写入冲突，没有一行损坏。
- 30 个进程同时写同一个文件，30 条全部完整。同一编号同一轮 20 个进程并发，只成功 1 条。持锁进程被杀后，等待的进程随即写入成功。脚本的写入和锁逻辑自那之后没改过。
- 主 agent 和用户代写的发言同样受「每人每轮只写一次」约束。含引号、反引号、`$`、emoji 的原话写入后逐字一致。

2026-12-07（v1.1.0，会议员架构）在 ZCode 0.18.3 上冒烟实测：

- 主 agent 只派一位会议员；会议员用 `zcode -p --json` 无头模式派 3 位参与者、`--resume` 续会话，开了 3 轮共 9 条短发言和一份会议总结。全程主 agent 只收到会议员的 1 次汇报。
- 发言是一两句的短句、点名回应；收场按信号（有参与者连续两轮报「不需要」）。
- 续轮唤醒只有一句话，不含重复的规矩。

没有实测：

- 用 `-g` 装到用户级。
- 用户或主 agent 参加时的每轮来回。
- macOS、Linux（文件锁、安装目录结构）。
- ZCode 以外的 AI 助手：没有 Agent 工具时的无头模式配方依赖 ZCode 的 CLI 和安装目录结构；有 Agent 工具的助手走模板里的通用路径。

用量参考：v1.0.0 那次 7 人 3 轮（长发言）约 9 分钟，每个子 agent 每轮 8 万到 15 万 token；v1.1.0 冒烟 3 人 3 轮（短发言）整场约 7 分钟，含派发和汇总。都是 ZCode 的统计，只能当估算。

## 相关链接

- 手把手的实践（装工具、一句话开盘、逐轮跟会、取走总结）：[让几个 AI agent 分角度讨论一个议题，并拿到会议总结](https://practihub.com/u/liz/ai-agents-roundtable-discussion)
- Skills CLI 上的页面：[skills.sh/arshdelight/roundtable-discussion-skill](https://www.skills.sh/arshdelight/roundtable-discussion-skill/roundtable-discussion)

## 仓库结构

```
roundtable-discussion-skill/
├── skills/
│   └── roundtable-discussion/        # skill 本体
│       ├── SKILL.md                  # 会议员与参与者的提示词模板、收场规则
│       └── scripts/
│           ├── discussion_write.py   # 建文件、写发言、写会议总结
│           └── discussion_read.py    # 按轮读发言、看状态、读总结
├── .gitattributes                    # 统一 LF 行尾
├── LICENSE
└── README.md
```

## License

[MIT](LICENSE)
