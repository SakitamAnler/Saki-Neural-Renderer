# 用技能制作一镜

在仓库根目录运行 `npx skills add . -a codex`，新开会话后输入 `$saki`。也可以直接指定 [`skills`](../skills) 下的 `SKILL.md`。命令行工具在完整仓库中运行。

| 技能 | 适合什么时机 | 交给它什么 |
| --- | --- | --- |
| [`$saki`](../skills/saki/SKILL.md) | 从设定起稿，或接手一半的工程 | 素材位置、交付目标、喜欢的画面和不能动的地方 |
| [`$saki-groom`](../skills/saki-groom/SKILL.md) | 从发片生成发丝，检查刘海和耳后的遮挡 | 发片、根尖方向、需要检查的帧和目标软件 |
| [`$saki-performance`](../skills/saki-performance/SKILL.md) | 设计视线与镜头，验证面部表演 | 表演目标、角色能驱动的部位、目标镜头 |
| [`$saki-nvidia`](../skills/saki-nvidia/SKILL.md) | 路径追踪、降噪对照或 UE 原生接入 | 使用哪个宿主，想解决什么问题，允许使用的安装与工程 |
| [`$saki-verify`](../skills/saki-verify/SKILL.md) | 复验别人交付的结果和工具 | 本轮工作目录、需要复核的记录和目标环境 |

## 直接用中文说

```text
$saki 这是我做了一半的房间。按玩家从门口走到窗边的路线检查视差、遮挡和反射。
先给我看白模，再按阴天和夕阳各做一版。最终要进 UE 做一段过场。
```

```text
$saki 这个头部正面可以，但转到侧后方会露底。请逐层移开外层和附件，
把真正缺面、遮挡错误和材质问题分开，先交修前修后的同机位图。
```

```text
$saki-nvidia 用当前 .blend 的活动镜头实测 OptiX。看小字、发丝或反光面的损失。
单独列出实际设备、采样和降噪记录。UE 这一轮只查环境。
```

```text
$saki-verify 复验这次的制作单、同机位对照和 UE 交接。
写清哪些是静态检查、哪些实际运行过、哪些缺证据。
```

```text
$saki 第一个镜头的焦点从取景窗移到刻字，第二镜沿侧面绕过机身。
先用 film --demo 验证两镜切点，再输出完整 4 秒和审片页。
```

```text
$saki-nvidia 这两段视频在发丝上有闪动。A 是原片，B 是录回的增强版。
镜头从第 1 和 49 帧开始。先核对时间轴，然后看同帧对照，标出要回看的帧号和不确定项。
```

已有工程可从中途进入。技能先读已有文件，缺少决定性的镜头意图、输出端或人物设定才需要再沟通。用户说“先看效果”时先给画面和可打开的文件。没有 Codex 也能按[本机指南](quickstart.md)直接运行。

镜头设置与切点用[多机位拍摄](film.md)验证，同源视频按[同帧对照](compare.md)定位，再按需用[防闪参考程序](temporal.md)测开关。

## 可选的专业技能

- 建模可参考 [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) 中的 `blender-hardsurface-modeling` 和 `blender-asset-qa`。按[建模清单](modeling.md)验收剪影、分件和底面。
- 角色变形可以配合 [character-rig-craft](https://github.com/YILING0013/character-rig-craft) 确认骨架、极限姿态和交接。只有需要曲线时再配合 `blender-hair-grooming`。技能不能替代引擎里的求解器实测。
- 影棚用 `blender-lighting-lookdev` 与 `blender-rendering` 设计源光、轮廓、镜头和材质小样。`blender-export-pipelines` 适合核对坐标、单位与交付格式。无外部技能时按[布光](lighting.md)和[交付](delivery.md)操作。

这些外部项目未打包。应按当前版本检查本机是否已安装、是否允许调用和适用的软件版本。项目技能会提供替代的操作清单，不会自动修改全局设置。

## 开发这个仓库时参考的方法

下表时间来自[技术爬爬虾讲 Matt Pocock 与 Poteto 的视频](https://www.bilibili.com/video/BV1vfyczoE7U/)，方便按需要回看。视频里的示例项目和本仓库的功能分别验收。

| 回看 | 方法 | 在 Saki 里的产物 |
| --- | --- | --- |
| [01:51](https://www.bilibili.com/video/BV1vfyczoE7U/?t=111) | `in-your-own-words` 先复述用户困惑 | [需求规格](../.scratch/renderer/spec.md)从完整交付和返工原因入手 |
| [02:29](https://www.bilibili.com/video/BV1vfyczoE7U/?t=149) | 按需手动触发 | 选对任务再点名技能，保留已有触发策略 |
| [04:27](https://www.bilibili.com/video/BV1vfyczoE7U/?t=267) | `grilling` 或 `grill-me` 逐层确定决策 | [宿主选择](../.scratch/decisions/issues/04-host-choice.md)先查官方适配，再讨论要不要新装引擎 |
| [07:26](https://www.bilibili.com/video/BV1vfyczoE7U/?t=446) | `reframe` 找能改变设计的术语 | [术语表](../GLOSSARY.md)区分采集阶段、逐帧执行和实际呈现 |
| [08:25](https://www.bilibili.com/video/BV1vfyczoE7U/?t=505) | `sharpen` 找更有解释力的验证 | 先拍两遍原生画面，用实际波动决定是否可以对比 |
| [09:53](https://www.bilibili.com/video/BV1vfyczoE7U/?t=593) · [10:22](https://www.bilibili.com/video/BV1vfyczoE7U/?t=622) | `to-spec` 和 `to-tickets` | [规格](../.scratch/renderer/spec.md)加[独立可演示任务](../ROADMAP.md)，逐项写验收和依赖 |
| [11:21](https://www.bilibili.com/video/BV1vfyczoE7U/?t=681) | `create-verification-skill` 驱动真实应用 | [功能地图](../skills/saki-verify/features/README.md)与[真实编辑器检查](../tools/Smoke-Editor.ps1) |
| [14:20](https://www.bilibili.com/video/BV1vfyczoE7U/?t=860) | 从公共入口验证行为 | [命令行测试](../tests/test_cli.py)检查误报、未知与失败输出 |
| [15:35](https://www.bilibili.com/video/BV1vfyczoE7U/?t=935) | `handoff` 和 `bro` | [接班入口](handoff.md)只保留该读的文件和命令，面向美术说明看哪里 |
| [17:29](https://www.bilibili.com/video/BV1vfyczoE7U/?t=1049) · [17:53](https://www.bilibili.com/video/BV1vfyczoE7U/?t=1073) | `correct` 和 `retro` 把反复出现的问题落实到工程 | 静态记录不含将能力提升为已执行的入口，保留失败样例 |
| [19:04](https://www.bilibili.com/video/BV1vfyczoE7U/?t=1144) · [19:52](https://www.bilibili.com/video/BV1vfyczoE7U/?t=1192) | `no-prose` 与 `improve-codebase-architecture` | 任务依赖由[读取器](../tools/queue_reader.py)检查，菜单与终端共用判定 |

## 本地版本差异

下面的名称来自本次检查过的本地安装。它们是可选的工作方法，未将外部技能正文复制到仓库，也没有更改任何全局触发设置。

- `disable-model-invocation: true` 是在部分技能正文里看到的手动调用声明。另有技能在 `agents/openai.yaml` 中明确设置 `allow_implicit_invocation: false`。宿主的发现规则可能不同，使用 `$技能名` 点名最明确。
- 本地 `grill-me` 和 `grilling` 同时存在。需要用户决定版本、预算或权限时再问，能从工程读出的事实由预检解决。
- 本地 `tdd` 面向可快速复现的缺陷。`matt-tdd` 面向功能开发，先同操作者确认要测试的公开入口。普通验证可直接调用 `saki-verify`。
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
$saki-verify 复验实际入口，附本次报告路径、退出码和未测项目。不能用开关或截图替代渲染调用证据。
```

```text
$handoff 只写下一步必须知道的事实、关键文件、验证命令和仍需我决定的事项。引用现有文档，保留失败记录。
```

功能发生变化时，可用 `$maintain-verification-skill` 复查地图是否仍能覆盖所有入口。只有本地已经安装且用户主动选择的工作流才需要这些额外技能。
