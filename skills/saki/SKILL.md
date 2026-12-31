---
name: saki
description: 在 Saki Neural Renderer 中从设定图、已有三维资产或镜头需求推进角色、道具与场景制作。用于三维建模返修、材质、绑定、Blender 到 Unreal 交接、布光和最终画面交付。按用途选择实际制作步骤，支持单阶段返工。
---

# 从资产做到目标镜头

先分清用户这次要的是某个部件、真实成图、UE 实时运行、视频，还是只要方案。只要规划时给出制作单。要成品时实际执行能够完成的制作、拍摄和复验，不能用制作单或样例顶替用户资产。

## 用户说“还原不了”的时候

先比对指定的认可帧和同姿态的无滤镜基线。外轮廓连白模都不同，查几何和相机透视。形体一致但鼻侧、眼神光和发缝变了，查材质、曝光和主光方向。只有播放才出现，锁住时间后依次关模拟和时间重建。优先修最早能复现差异的那一层。

交接给下一位时写清源文件与版本、原始帧号、相机、画幅、焦点、不能改变的特征、改过的变量和还没看的角度。比如“226 帧，近眼清晰，右侧暖逆光，刘海只修内层，肩后轮廓不动”。先给原生结果，再谈增强。

## 第一次试跑六个技能

用户要试整套流程时，从本技能定位 [try_skills.py](scripts/try_skills.py)。它会从同级目录找到另外五个技能。只装一个时直接用下节。不要把输出写进安装目录。

- 只检查安装时，用 `python -B scripts/try_skills.py --out 工作区/首次试跑`。Python 3.11+ 即可。用实际工作区的绝对路径。
- 要看到两支试片，先检查这个 Python 能否加载 NumPy、SciPy、Pillow 和 imageio-ffmpeg。缺依赖时在工作区建独立虚拟环境，安装同级 `saki-groom`、`test-movie-gen` 下的 `scripts/requirements.txt`。试跑命令再加 `--hair --blender "本机Blender路径"`。打开输出的 `index.html`。一条使用新建相机，另一条拍摄刚返修的三束发片、导向和发丝。
- 展示练习和实测的区别。这里的眨眼是编排样例，呈现计数为合成数据。用户给了原件时要另行处理原件。

## 只安装本技能就能拍一张图

从本文件所在目录运行下列命令，使用 Python 3.11+ 和已安装的 Blender 5.3。脚本路径也可以写成绝对路径。把输出改到自己的工作区，保持每次目录全新。有明确源工程时跳过样件。

~~~sh
python -B scripts/studio.py sample --out work/camera --width 640 --samples 4 --final-samples 16
python -B scripts/studio.py inspect --source "work/camera/camera.blend" --views --out work/geometry
python -B scripts/studio.py render --source "work/camera/camera.blend" --out work/still
~~~

找不到 Blender 时传 `--blender "可执行文件路径"`。`sample` 创建可编辑相机、FBX 和四张图。`inspect` 默认交 `asset.json`，加 `--views` 才渲染白模。`render` 从已有活动镜头拍摄原始、同采样降噪、高采样三张图。依据脚本打印的路径复开网页。检查原图时把白模和成品并排看，不要因面数通过就接受剪影。

若已装 `$saki-groom`，把要改的分区和锁点交给它。人物视线用 `$saki-performance`，设备证据用 `$saki-nvidia`。交付拆解片时给 `$test-movie-gen` 可重演的场景或逐帧素材，复验时给 `$saki-verify` 整个输出目录。没有这些技能也能完成上述三条命令。

## 完整仓库的可选入口

找到含 `saki.py` 的[仓库](https://github.com/SakitamAnler/Saki-Neural-Renderer)再用下文的裸子命令，执行时在仓库根目录加前缀 `python -B saki.py`。只装本技能时使用上面的独立入口。

只想在 Blender 拍片或体验移焦时，直接按[逐帧审片](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/film.md)运行 `film --source` 或 `film --demo`，无需 UE 和制作单。`plan --delivery film` 规划的是交接到 UE 的成片流程。比较增强前后时先用同一条原片验证零差异，再核对切点、亮度、遮挡与编码路径。

1. 找指定的源文件、最近认可的版本、目标镜头与不可改项。分开看原始设计和衍生参考，列出需要保留的轮廓与可以重新解释的结构。已有模型先诊断，有局部返工诉求时保留其余阶段。
2. 无 UE 可直接用 `python -B saki.py`。有 UE 的 Windows 机器也可用 `.\Saki.cmd`。按[制作单](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/workflow.md)选择 `--kind character|prop|scene`、`--delivery still|film|realtime`。只有要绑定或运动验收时才加 `--rig`。角色发型按实物选 `--hair none|mesh|cards|groom`。
3. 先看 `python -B saki.py plan --kind prop --delivery still --effect optix` 这样的预览。新项目可加 `--create 名称`，名称使用英文或数字。已有单用 `status 名称` 找到未完成或发生变化的步骤。没有制作单也能直接检查已有资产。
4. 用户只提到已有 UE 项目时，先 `doctor --project 路径 --engine 路径`。需要正式实验时在获准的隔离副本工作。不要移动用户原件。

## 做到哪一步就读哪一项

| 要做的事 | 具体行动 |
| --- | --- |
| 建模或改造型 | 看[建模与质量](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/modeling.md)。先验证大形和侧后视图，再按实际装配关系分件，保存可编辑母版与导出副本。生成网格只能作为待检输入。 |
| 网格交接 | 用 `inspect --source 文件.blend`。核对可见对象、材质、UV、开放边、负缩放和骨架。静态统计不覆盖变形和外观，逐项看图。 |
| 绑定和动作 | 先做不带动态的基础变形，再做纠正和模拟，测中间姿势、回程与不同角度。已安装且允许时可配合 `$character-rig-craft`。没有该技能时按[动作与交接](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/modeling.md#动作与交接)手动执行。 |
| 毛发问题 | 先辨认网格束、发片或曲线。仅有承载面和源曲线时可用 `inspect --source 文件.blend --scalp 网格名 --guides 曲线名`。先定位静止、变形还是时间重建。见[分支案例](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/cases/groom.md)。 |
| 渲染和引擎接入 | 有活动相机的受信任 Blender 副本可用 `render --source 文件.blend --device cpu`。涉及 NVIDIA 时按 [saki-nvidia](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/skills/saki-nvidia/SKILL.md) 操作。UE 导入、交接、实际呈现分别留证。 |
| 过场与短片 | 按[逐帧拍摄](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/film.md)确认源场景和焦点。检查切点、最强运动和最后一帧，按镜头输出可打开的预览。已有同帧素材用[对照工具](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/compare.md)找闪烁和拖尾。 |
| 交付 | 参照[出图、实时与成片](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/delivery.md)，重开输出和工程、检查目标规格。需要复验工具时读 [saki-verify](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/skills/saki-verify/SKILL.md)。 |

技能不依赖其它全局安装。需要用户另装的美术工具及可选技能，按[调用说明](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/skills.md)核对。不要因为名字出现在教程就假设已经可调用。

## 质量和返工

- 至少保留一台未用于调参的机位。先独立看图，再对照目标。动态资产看起始、最大动作、过渡和回程。写明最先暴露缺陷的状态。
- 先排原生几何、法线与材质，再查蒙皮、模拟和时间重建。每次只改变能回答当前问题的一组条件。修完回看受影响的相邻部件、另一侧和原机位。
- 仅对实际检查过的文件执行 `review 名称 阶段 --files 文件 --note 审看结果`，要退回时加 `--redo`。重跑 `status 名称`。记录写“代理审看”或具体审阅人，不能冒充用户确认。
- 最终提供本轮实际文件、做过的验证、最明显的剩余问题与未测项。用户只要看效果时先给图或能点开的本地报告，附最短复现命令。
