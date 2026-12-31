# 用六个技能制作一镜

[空项目试跑](#在一台新电脑上试跑) · [把工程交给下一步](#把工程交给下一步) · [怎么描述画面](shot-language.md) · [分层样片](../skills/test-movie-gen/references/production.md)

在要使用它们的项目目录打开终端。安装需要 Git、Node.js 和网络。以下命令在当前项目安装全部六项。只想装单项，把 `'*'` 换成相应英文名。用 Windows 命令提示符时用双引号包住星号。

~~~sh
npx skills add SakitamAnler/Saki-Neural-Renderer -a codex --skill '*' -y
~~~

新开同一项目的 Codex 会话，输入 `$` 查看菜单。已下载整个仓库时，在仓库根目录用 `npx skills add . -a codex --skill '*' -y`。也可以直接指向一个 `SKILL.md`。每个技能包都包含自己的入口。只装技能时不用在项目根目录找 `saki.py`。

| 想做什么 | 直接说 | 先看哪份结果 |
| --- | --- | --- |
| [`$saki`](../skills/saki/SKILL.md) | 这个模型侧面不对，先把前发移开 | 六机位的完整与遮挡层，原始与降噪图 |
| [`$saki-groom`](../skills/saki-groom/SKILL.md) | 只修左侧内层凹陷，发根和外轮廓保持原样 | 旋转发束看位移最大处，检查未选组和锁点 |
| [`$saki-performance`](../skills/saki-performance/SKILL.md) | 让她先看到信号，再露出认出来的神情 | 眼神、眨眼、唇部曲线和绑定副本 |
| [`$saki-nvidia`](../skills/saki-nvidia/SKILL.md) | 这段是否真的开了超分，帧生成也开了吗 | 一次会话、有效窗口、批准标注的原图范围 |
| [`$test-movie-gen`](../skills/test-movie-gen/SKILL.md) | 拆成三层看清结构，最后回到暖光近景 | 无声主片、动图、无字静帧和离线审片页 |
| [`$saki-verify`](../skills/saki-verify/SKILL.md) | 从原件独立复验，不要只看结果截图 | 哪些文件和数据对得上，哪些仍需看画面 |

## 在一台新电脑上试跑

### 只安装技能

从安装位置定位对应技能。下面的 `scripts/` 均相对于该技能自己的文件夹。可以把脚本路径写成绝对路径，让输出留在工作区的新目录。Python 3.11+。有可用的本地 Python 就先复用，新增依赖放到独立虚拟环境。

| 在哪个文件夹 | 第一条命令 | 前置条件 |
| --- | --- | --- |
| `saki` | `python -B scripts/studio.py sample --width 640 --out work/camera` | 本机 Blender，已测 5.3.1。CPU 即可 |
| `saki-groom` | `python -B scripts/groom.py --demo --out work/fringe` | [NumPy、SciPy](../skills/saki-groom/scripts/requirements.txt)。只核对计数用 `--case` 即可 |
| `saki-performance` | `python -B scripts/performance.py --demo --out work/gaze` | 仅标准库，实际求解才需 UE，绑定形态键另用 Blender |
| `saki-nvidia` | `python -B scripts/evidence.py --demo` | 仅标准库，示例是合成计数，实测另采本机数据 |
| `test-movie-gen` | `python -B scripts/reveal.py --demo --plan-only` | 看时序只用标准库。出片需[视频依赖](../skills/test-movie-gen/scripts/requirements.txt)。风铃和立体拆解需 Blender |
| `saki-verify` | `python -B scripts/verify.py --demo` | 仅标准库。独立解码时还需 FFmpeg |

### 希望直接检查整套安装

只装六个技能就能试拍。新开同一项目的 Codex 会话，输入下面的要求。把试拍目录和真实作品分开。

> $saki 试跑已安装的六个技能。先检查依赖，用 Blender 拍相机和三束刘海。刘海中间要用真实导向，最后打开本机审片页，把未测的 GPU 和 UE 项目单独列出。

也可以在刚安装的项目目录手动跑。第一条只需 Python 3.11+，检查入口、合成计数、离线表演和坏文件拒绝。第二条使用已准备好视频和毛发依赖的 Python，路径替换为本机实际位置。

~~~sh
python -B .agents/skills/saki/scripts/try_skills.py --out work/check
python -B .agents/skills/saki/scripts/try_skills.py --hair --blender "D:/Blender/blender.exe" --out work/take
~~~

下面的两组命令适用于下载了**完整仓库**的情况。入口相同。要在其他位置验证另一份安装，增加 `--skills` 并传入六个文件夹共同的上级目录。

~~~sh
python -B tools/try_skills.py --out Artifacts/first
~~~

下面是一组 PowerShell 试拍命令。先装两个技能自己的依赖，再把 Blender 路径改成实际程序。脚本只使用本机 CPU 试拍。输出目录已存在就换名字。

~~~powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r skills/saki-groom/scripts/requirements.txt -r skills/test-movie-gen/scripts/requirements.txt
.venv/Scripts/python.exe -B tools/try_skills.py --hair --blender "D:/Blender/blender.exe" --out Artifacts/first-film
~~~

打开输出根目录的 **`index.html`**。完整试拍有两支短片，CAMERA 使用新建的相机样件，SILK 使用本次返修生成的 `after/Study.blend`。也能分别查看六机位、发束修正和眼神练习。表演使用编排的曲线，呈现计数为合成输入。`exercise.json` 记录每一步及退出状态。不要把试拍结果当成人物和显卡验收。

### 完整仓库的短命令

在含 `saki.py` 的目录里，`sample`、`inspect`、`render` 使用 `$saki`，其余按下面的命令调用。完整项目额外提供制作单、UE 诊断、同帧比较和防闪工具。

~~~sh
python -B saki.py groom --demo --out Artifacts/fringe
python -B saki.py performance --demo --out Artifacts/gaze
python -B saki.py evidence --demo
python -B saki.py movie --demo --title WINDBELL --out Artifacts/bell
python -B saki.py verify --source Artifacts/bell --decode
~~~

## 把工程交给下一步

- **从资产到毛发。** 保留可信的 `.blend` 副本、可见层清单和等比例视图。原发片和新毛发放在两个能独立显隐的集合。交出去前核对根尖、单位、导向和内层穿面。[局部修订](../skills/saki-groom/references/forelock.md)
- **从表演到镜头。** 标注角色自身的近眼、场景帧率、首帧、口型范围与原始动作。换机位重新标定。挂接曲线时保留新旧动作，重开看眉眼、泪线、嘴角和回程。[映射到形态键](../skills/saki-performance/references/curves.md)
- **从宿主到剪辑。** 同姿态、同机位输出连续 PNG。UE 的运行证据单独保留。给 `sr_report` 绑定未转码截图，缺证据就标引擎画面。若只做 Blender 短片，可以跳过 UE 和 NVIDIA。[绑定原图](../skills/saki-nvidia/references/present.md)
- **从影片到复验。** 在 `timeline.json` 查输出帧对应的场景帧。把六个交付文件原样移到另一文件夹，分开验证解码、循环、运动和视觉。发给朋友的是可公开画面与可重做的方法，角色源工程留在授权位置。[交付检查](../skills/saki-verify/features/artifacts.md)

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
