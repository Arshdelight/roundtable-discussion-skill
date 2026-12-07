# roundtable-discussion-skill

`roundtable-discussion` 是一个 [Agent Skill](https://agentskills.io)（技能包）。对支持子 agent 的 AI 编程助手说一句「让几个 agent 讨论一下 <议题>」，助手只派出一位「会议员」子 agent 去主持一场异步讨论：会议员按议题自己判断派几位参会者、各盯什么角度、消息流上限给多少。参会者各自带着游标盯一条公共消息流，随时读、随时追加，没有轮次，可以边调研边发言；会议员盯流提醒、决定收场，最后给出会议总结。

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
2. 会议员建好消息流文件 `discussion-<议题简称>.md`（带总条数上限），自己定参会者的编号、切入点和发言预算，然后全部派出。
3. 参会者各自循环：读自己没读过的消息 → 想 → 有值得说的就追加一条短消息 → 没有就等一会儿再看。没有轮次，可以随时插话、边调研边发言。
4. 会议员盯流：谁沉默太久就公开提醒，有人 @ 它就处理；参会者建议收场、话题收敛，或消息写满上限时，会议员决定加顶继续还是收场（发「散会」消息）。
5. 收场后由一位参会者读完整场写会议总结，追加到文件末尾。
6. 助手向你转达：文件路径、参会者、实际条数、会议总结。

你自己也可以参加，或者让助手参加：

- 说「我也参加」：你随时说一句，助手把你的原话写进消息流，参会者自然读到；说「把新消息给我看」就能看到当前进展。不想说话就安静看。
- 说「你也说说」：助手自己也会作为一个编号的参会者发言，守同样的规矩。

## 消息流文件

所有发言都在一个文件里，一行一条，编号就是坐标。参会者按 1号、2号、3号 编号，不用人名。示例：

```text
- **[#12 | 1号 | 2026-12-07 12:17:53]** 开场观点……
- **[#13 | 3号 | 2026-12-07 12:18:02]** 我不同意 1号说的……
```

平时不需要手动操作这个文件，agent 会通过两个脚本读写它。想自己回看时可以用下面的命令，`F` 是文件路径：

| 做什么 | 命令 |
|---|---|
| 开会前建文件（上限必填） | `python scripts/discussion_write.py --file F --init --topic "议题" --max N` |
| 追加一条消息 | `python scripts/discussion_write.py --file F --speaker 几号 --stdin` |
| 读坐标 a 之后的消息，得到新坐标 b | `python scripts/discussion_read.py --file F --from a` |
| 读全部 | `discussion_read.py --file F --all` |
| 看状态（条数/上限、每人条数） | `discussion_read.py --file F --status` |
| 把上限调大到 M | `discussion_write.py --file F --raise-cap M` |
| 追加会议总结 | `discussion_write.py --file F --summary --by 几号 --stdin` |
| 只读会议总结 | `discussion_read.py --file F --summary` |

`scripts/` 在安装后位于 skill 目录下的 `scripts/`。

## 写入规则

写消息的脚本会拒绝不合规的写入（退出码 2，文件不变）：

- **总条数不能超过上限。** 上限由会议员在开会时定（`--init --max N`），是硬顶不是目标；写满后参会者向会议员回报，由它决定加顶（`--raise-cap`，只能调大）还是收场。

追加和编号判定在操作系统文件锁里完成，几个 agent 同时写编号也不会乱。参会者各自记游标，只读自己没读过的消息。

## 你会看到什么

默认只有结尾一次汇报：文件路径、实际条数和会议总结，开会期间助手不被打扰。想跟过程就说「把新消息给我看」，助手用游标读给你；随时说一句话，助手把你的原话写进消息流，参会者下一眼就能看到。

参会者的发言是短句、随时出现，像一群人同时在线聊；你插话不用等任何轮次，会议状态都在文件里，随时可以续开。

## 已验证的范围

2026-12-06（v1.x，旧的"逐轮同步"模型）在 Windows（10.0.26300）、Python 3.12.10、Git Bash、ZCode、Skills CLI 1.10.1 上实测：文件锁与并发写入（30 个进程同时写无一行损坏、同一编号 20 个并发只成 1 条、持锁进程被杀后锁自动释放）、Skills CLI 的安装/更新/卸载、用户原话（含引号、反引号、`$`、emoji）逐字写入。追加和锁的脚本逻辑在 v2.0.0 里保留。

2026-12-07（v2.0.0，异步消息流模型）在 ZCode 0.18.3 上冒烟实测：

- 主 agent 只派一位会议员；会议员定上限和各人预算，用 `zcode -p --json` 无头模式派出 3 位参会者（长会话，在里面自己循环）。
- 9 条参会消息完全交错、各自按自己的节奏读写，@ 点名回应，话题自行收敛；游标读取、总条数计数、「散会」消息、按预算退出、退出汇报、复用参会者会话写总结，全部按模板发生。
- 主 agent 全程只收到会议员的 1 次汇报；整场约 6 分半。

没有实测：

- 消息写满上限的拒绝路径（脚本级已测，会议里未触发）和 `--raise-cap` 加顶后的续会。
- @会议员 提醒路径（那场没人沉默）。
- 用户或主 agent 参加时的插话。
- 用 `-g` 装到用户级；macOS、Linux；ZCode 以外的助手（无头模式配方依赖 ZCode 的 CLI；有 Agent 工具的助手走模板里的通用路径）。

用量参考：v2.0.0 冒烟是 3 位参会者各 3 条预算，整场约 6 分半，会议员会话侧统计 85 万 token（不含参会者会话；ZCode 的统计，只能当估算）。

## 相关链接

- 手把手的实践（装工具、一句话开盘、逐轮跟会、取走总结）：[让几个 AI agent 分角度讨论一个议题，并拿到会议总结](https://practihub.com/u/liz/ai-agents-roundtable-discussion)
- Skills CLI 上的页面：[skills.sh/arshdelight/roundtable-discussion-skill](https://www.skills.sh/arshdelight/roundtable-discussion-skill/roundtable-discussion)

## 仓库结构

```
roundtable-discussion-skill/
├── skills/
│   └── roundtable-discussion/        # skill 本体
│       ├── SKILL.md                  # 会议员与参会者的提示词模板、盯流与收场规则
│       └── scripts/
│           ├── discussion_write.py   # 建文件、写发言、写会议总结
│           └── discussion_read.py    # 按轮读发言、看状态、读总结
├── .gitattributes                    # 统一 LF 行尾
├── LICENSE
└── README.md
```

## License

[MIT](LICENSE)
