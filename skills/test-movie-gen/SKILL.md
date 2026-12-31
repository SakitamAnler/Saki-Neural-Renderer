---
name: test-movie-gen
description: 从受信任的 Blender 工程、成对发片与 Groom 集合，或已对齐的 PNG 序列制作无声分层演示片。用于仓库首页、渲染前后对比、材质和灯光拆解、平滑转场、全大写英文片名、循环动图及可逐帧审片的网页。
---

# 让观众看见每一步改变了什么

先看用户指定的最终帧、源场景和现有演示。确认谁是主角、观众应该看哪里、前后哪些部分必须保持一致。只看节奏时先交短预演，要求成片则保留真实高分辨率主片。交付独立文件，未经许可不发布角色或私有素材。

## “切换很生硬”从哪里查

- 在交界前、中、后各取一帧。眼角或轮廓出现两个位置，先校同一姿势、焦距、时间和镜头位移。
- 边缘对得上但亮度突然跳变，先固定曝光和色彩变换，再让大块明暗先交接、纹理稍后跟进。
- 画面停一下又冲出去，检查速度是否被每段重置。沿用上一拍的位置和速度，给观众留看清细节的时间。别把所有过渡都延长。

## 先做可打开的样片

从本技能目录运行 `scripts/reveal.py`。Python 3.11+。在项目工作区建独立环境，已有依赖可以复用。PowerShell 用 `.venv/Scripts/python.exe`，macOS 或 Linux 改为 `.venv/bin/python`。不要改 Blender、UE 或 ComfyUI 自带的包。

~~~sh
python -B scripts/reveal.py --demo --plan-only
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r scripts/requirements.txt
.venv/Scripts/python.exe -B scripts/reveal.py --demo --title WINDBELL --width 640 --frames 72 --samples 6 --out work/bell
~~~

`--demo` 在 Blender 里实际搭建风铃、穗丝、金饰、雪和焦点动画。找不到 Blender 时加 `--blender "程序路径"` 或指定 `SAKI_BLENDER`。未指定设备用 CPU。按实际设备选 `--device optix` 等。只有演示资源不足或用户明确要试跑时才用风铃代替真实输入，并说明是练习。

## 选择真实输入

1. 一份已有摄像机的场景。`--source "scene.blend" --title ORBIT --width 1280 --out work/a`。只在可信副本操作。自动读画幅、起始帧和最接近的整数帧率，未开景深时合并重复的灯光阶段。默认让镜头末段经短暂失焦回接开头。一次播放或交剪辑师时加 `--close-frames 0`，保留原片尾。项目名按用户要求改，纯字母用绘制的英文大写字形。
2. 需要发型拆解。补 `--hair-pair "Hair cards" "Hair groom"`，写两个能独立显隐的集合名。取同一帧的发片、结构和发丝，先拆开看清，再合回同一机位。自带结构检查显示 WIRE。有独立导向曲线时加 `--guide-collection Guides`。先用 `--validate-only` 检查拆解时刻有没有可渲染的曲线。拿到 `$saki-groom` 的 `Study.blend` 时使用 `--hair-pair Cards Strands --guide-collection Guides`。素材没有真实毛发时按形体和材质展示。不要把边缘提取写成模拟引导。
3. 多套宿主的镜头或已拍好的素材。复制[《回信》时间表](examples/reply.json)，按[制作说明](references/production.md)填真实路径和帧号。`--recipe my.json --validate-only` 先核对输入。去掉检查参数并加 `--out work/take` 导出。只有图片且不需要立体分层时加 `--no-spread`，无需 Blender。

## 整支片统一调度

- 片名建立空间，主角压在字前。阶段文字只在有负空间时放大。无法预判主体位置的外来工程用左下小字，`--no-labels` 交净画面。预留标题前后余量，不把最后一张图定格到片尾。
- 按[连续动效](references/production.md#连续动效)调所有运动。文字、发片展开、旋转、合拢、灯光接力、末镜和循环都要看。把回弹留给轻微倾转，脸、文字透明度和亮度不得来回弹。
- 切近眼前先稳住角色和焦点，看发丝会不会突然劈开。保持眼神方向，末镜继续运动。片尾回到开头的光源或物件。有强运动或跨机位时换焦带过，不拉伸人脸。
- 单独标明 Blender Cycles、真实 UE 渲染和能证明的 DLSS SR。仅凭画面相像不给 NVIDIA 功能署名。外部滤镜和帧生成各自验收。

## 交付前必须播放

打开 `index.html`，逐帧、变速、跳到过渡和最后一帧，连播两轮。校对首帧、发束分开与归位、起落速度、眼睛重影、文字可读性、两次末段切换。动图看完整时长，静态替代看近眼。有立体分层时展开速度图，依次点“展开最快处”“完全展开”“合拢最快处”，再用 0.25 倍速回看。记录眼睛或发根在何处跳动。最大运动和最大亮度变化可能出现在不同帧，分别给出人工结论。

给出 `portrait.mp4`、`portrait.webp`、`portrait-still.webp`、审片页、`timeline.json` 和 `verification.json`。整目录交付时保持相对位置。`work` 只留本地。已装 `$saki-verify` 就用它复验 `--decode`。没有该技能时仍需检查自带解码记录和实际回放。出错按[恢复说明](references/production.md#恢复与复验)处理。
