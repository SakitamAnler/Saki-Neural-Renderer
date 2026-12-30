# Saki Neural Renderer

**从建模到交付，让角色、道具和场景在目标镜头里成立。**

[开始制作](docs/workflow.md) · [技能用法](docs/skills.md) · [建模检查](docs/modeling.md) · [电影布光](docs/lighting.md) · [NVIDIA 接入](docs/nvidia.md) · [逐帧审片](docs/film.md) · [开发路线](ROADMAP.md)

[![可复建的 R/01 相机。点击查看白模、材质、光照和路径追踪的复现实验。](docs/media/camera.png)](docs/sample.md)

*R/01 · 用代码搭建的可编辑三维样件。Blender Cycles 路径追踪，OptiX 硬件加速及降噪，1600 × 1000，320 次采样。[重做这一镜](docs/sample.md)*

## 从你手上的素材开始

| 手上有什么 | 第一步 | 拿到什么 |
| --- | --- | --- |
| 一张设定图或一份需求 | [建制作单](docs/workflow.md) | 按角色、道具或场景选择步骤，列出交付物和需要返工的条件 |
| 已有 Blender 工程 | [检查模型](docs/modeling.md) | 几何与绑定记录、六个视角的白模、移开部件后的对照 |
| 能出图的场景 | [先定光，再验证渲染](docs/lighting.md) | 同采样降噪滑动对照、高采样静帧和分段运行记录 |
| 已有动作或两段同机位视频 | [拍摄多镜头](docs/film.md) · [查闪烁](docs/compare.md) | 逐帧序列、可续拍的记录、原片与候选的同帧对照 |
| 要进 Unreal Engine | [导出与导入](docs/delivery.md) · [本机预检](docs/quickstart.md) | 示例网格交接核验、工程和插件清单、实时与成片的独立验收路线 |

### 用 Codex

在仓库根目录运行 `npx skills add . -a codex`，新开会话后输入 [`$saki`](skills/saki/SKILL.md)。写清源文件、想看的效果和用途。无需先安装一整套第三方技能。

```text
$saki 我要做一段夜景角色特写。先查模型的轮廓和分层，再做柔光与强逆光两版。
保持同机位，先交可编辑的 Blender 工程和静帧，列出进入 UE 还要做什么。
```

需要查清显卡实际跑了什么，使用 [`$saki-nvidia`](skills/saki-nvidia/SKILL.md)。复验工程和工具时使用 [`$saki-verify`](skills/saki-verify/SKILL.md)。[更多例子和可选技能](docs/skills.md)

### 直接操作

Windows 双击 [Saki.cmd](Saki.cmd) 打开制作流程。下载仓库后也能用浏览器直接打开[离线页面](Lab/Plugins/SakiProbe/Content/Report/index.html#workflow)，选择交付方式，点开步骤并复制提示词。GitHub 预览 HTML 时只显示源码。

有 Python 3.11+ 可在根目录运行以下命令。第一条只生成计划，第二条需要 Blender 5.3 和支持 OptiX 的 NVIDIA 环境。

```powershell
python -B saki.py plan --kind prop --delivery still --effect optix
python -B saki.py sample --device optix --width 1600 --samples 12 --final-samples 320 --open
```

只有 CPU 也能试做。运行 `python -B saki.py sample --device cpu --width 640 --samples 4 --final-samples 24 --open`。已安装 UE 5.9 的 Windows 用户可以用 `.\Saki.cmd` 代替 `python -B saki.py`。[安装和排错](docs/quickstart.md)

## 先看四秒钟

[![取景窗、镜圈刻字和弧线运镜，点击看复建步骤](docs/media/focus.webp)](docs/film.md)

**一台相机，两种拍法。** 先看蓝色取景窗，再看镜圈上的字。切到第二镜，跟着反光绕过机身。完整示例生成可编辑场景和 96 帧图像，保留每帧的光圈、焦点、设备与运行记录。

[复建动画](docs/film.md)　·　[对照两段视频](docs/compare.md)　·　[验证防闪](docs/temporal.md)　·　[阅读拍摄脚本](Pipeline/blender/focus.py)

## 目前能做到哪一步

**0.2 · 可运行的制作流程**　制作单会记录审看过的文件，上游内容改变后提醒复查。Blender 能生成示例、检查已有工程、拍摄静帧或多镜头序列，逐帧核验 Cycles 实际采样和设备。SakiLab 已用 UE 5.9 验证菜单与样件的临时 FBX 导入，检查尺寸、材质槽和 UV 通道。

**NVIDIA 实测边界**　上图来自 Blender 的 OptiX 路径。UE 的 DLAA、DLSS 超分、光线重建、帧生成和神经渲染各有独立的运行条件，当前仅提供预检与验证计划。角色绑定与模拟需在对应制作工具里完成。[核对证据](docs/validation.md)

项目不会附带私人模型、厂商运行库或本机日志。开发者可按[分工和架构](docs/architecture.md)查看入口，运行 `python -B saki.py next` 查看待办，运行 `python -B saki.py check` 验证离线功能。[贡献指南](CONTRIBUTING.md)
