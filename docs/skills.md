# 用本地技能推进 Saki

这是把[技术爬爬虾讲 Matt Pocock 与 Poteto 的视频](https://www.bilibili.com/video/BV1vfyczoE7U/)用到一个 UE 项目的实例。下表的时间是方便回看的抽样位置。作者展示的示例项目与 Saki 的实际能力分开记录。

## 先用这一条

在 Codex 打开仓库根目录，使用项目内的 [verify-saki](../.agents/skills/verify-saki/SKILL.md)。

```text
$verify-saki 检查这个工程。先读本机环境，告诉我哪一步有证据，哪一步还只是计划。给我离线报告和下一项可验证的工作。
```

新技能放在 `.agents/skills`，允许常规发现。若当前会话没有显示新技能，可重新打开仓库开始新会话，或直接指定技能的 `SKILL.md`。不安装其它技能也能执行 `python saki.py next` 和 `python saki.py check`。

## 教程里的方法用在哪里

| 回看 | 方法 | 在 Saki 里的产物 |
| --- | --- | --- |
| [01:51](https://www.bilibili.com/video/BV1vfyczoE7U/?t=111) | `in-your-own-words` 先复述用户困惑 | [需求规格](../.scratch/renderer/spec.md)先描述刘海截断与画质归因 |
| [02:29](https://www.bilibili.com/video/BV1vfyczoE7U/?t=149) | 按需手动触发 | 选对任务再点名技能，保留用户本地策略 |
| [04:27](https://www.bilibili.com/video/BV1vfyczoE7U/?t=267) | `grilling` 或 `grill-me` 逐层确定决策 | [宿主选择](../.scratch/decisions/issues/04-host-choice.md)先查官方适配，再讨论要不要新装引擎 |
| [07:26](https://www.bilibili.com/video/BV1vfyczoE7U/?t=446) | `reframe` 找能改变设计的术语 | [术语表](../GLOSSARY.md)区分采集阶段、逐帧执行和实际呈现 |
| [08:25](https://www.bilibili.com/video/BV1vfyczoE7U/?t=505) | `sharpen` 找更有解释力的验证 | 先拍两遍原生画面，用实际波动决定是否可以对比 |
| [09:53](https://www.bilibili.com/video/BV1vfyczoE7U/?t=593) · [10:22](https://www.bilibili.com/video/BV1vfyczoE7U/?t=622) | `to-spec` 和 `to-tickets` | [规格](../.scratch/renderer/spec.md)加[独立可演示任务](../ROADMAP.md)，逐项写验收和依赖 |
| [11:21](https://www.bilibili.com/video/BV1vfyczoE7U/?t=681) | `create-verification-skill` 驱动真实应用 | [功能地图](../.agents/skills/verify-saki/features/README.md)与[真实编辑器检查](../tools/Smoke-Editor.ps1) |
| [14:20](https://www.bilibili.com/video/BV1vfyczoE7U/?t=860) | 从公共入口验证行为 | [命令行测试](../tests/test_cli.py)检查误报、未知与失败输出 |
| [15:35](https://www.bilibili.com/video/BV1vfyczoE7U/?t=935) | `handoff` 和 `bro` | [接班入口](handoff.md)只保留该读的文件和命令，面向美术说明看哪里 |
| [17:29](https://www.bilibili.com/video/BV1vfyczoE7U/?t=1049) · [17:53](https://www.bilibili.com/video/BV1vfyczoE7U/?t=1073) | `correct` 和 `retro` 把反复出现的问题落实到工程 | 静态记录不含将能力提升为已执行的入口，保留失败样例 |
| [19:04](https://www.bilibili.com/video/BV1vfyczoE7U/?t=1144) · [19:52](https://www.bilibili.com/video/BV1vfyczoE7U/?t=1192) | `no-prose` 与 `improve-codebase-architecture` | 任务依赖由[读取器](../tools/queue_reader.py)检查，菜单与终端共用判定 |

## 本地版本差异

仓库只随附 `verify-saki`。下面的名称来自本次检查过的本地安装。它们是可选的工作方法，未将外部技能正文复制到仓库，也没有更改任何全局触发设置。

- `disable-model-invocation: true` 是在部分技能正文里看到的手动调用声明。另有技能在 `agents/openai.yaml` 中明确设置 `allow_implicit_invocation: false`。宿主的发现规则可能不同，使用 `$技能名` 点名最明确。
- 本地 `grill-me` 和 `grilling` 同时存在。需要用户决定版本、预算或权限时再问，能从工程读出的事实由预检解决。
- 本地 `tdd` 面向可快速复现的缺陷。`matt-tdd` 面向功能开发，先同操作者确认要测试的公开入口。普通验证可直接调用 `verify-saki`。
- `setup-matt-pocock-skills` 的项目入口见 [AGENTS.md](../AGENTS.md)。当前选用仓库内 Markdown，`wayfinder` 管未决问题，`to-spec` 与 `to-tickets` 管规格和实现。请勿在 GitHub 再建立一套重复的状态。
- `architect`、`arena` 与 `codebase-design` 适用于牵涉多个阶段的边界选择，首轮比较见[评议摘要](design-review.md)。`benchmark-checklist` 用于准备有统计依据的性能比较。

## 接下来怎样提要求

下面各段可单独复制。未安装相应技能时，按链接里的同一份要求继续即可。

```text
$grill-me 先阅读 .scratch/decisions/map.md 和 docs/nvidia.md。先查能查到的版本事实，只拿仍需我拍板的选择来问我。
```

```text
$wayfinder 从 .scratch/decisions/map.md 接着看。请找出哪一个决定会阻碍 DLAA，哪些分支仍能做。只更新决策，不安装软件。
```

```text
$to-spec 根据原生复拍任务补齐本地规格。把镜头、预热、误差、取消与恢复写成能实际检查的条件，保留目前未定的阈值。
```

```text
$to-tickets 先查现有任务和依赖，只展示缺少的可演示任务，等我确认再写入本地清单。避免重复生成已有任务。
```

```text
$matt-tdd 先和我确认原生复拍的测试入口，再从一次可重现的镜头漂移失败开始，每次只完善一个可观察行为。
```

```text
$verify-saki 复验实际入口，附本次报告路径、退出码和未测项目。不能用开关或截图替代渲染调用证据。
```

```text
$handoff 只写下一步必须知道的事实、关键文件、验证命令和仍需我决定的事项。引用现有文档，保留失败记录。
```

功能发生变化时，可用 `$maintain-verification-skill` 复查地图是否仍能覆盖所有入口。只有本地已经安装且用户主动选择的工作流才需要这些额外技能。
