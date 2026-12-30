# 制作单与返工

从最终用途倒推工作。游戏里可能从背面看角色，过场要经得起连续运动，一张封面可以把预算留给一个镜头。先决定谁会在什么距离看到什么，再决定网格密度、材质分辨率、动作和输出规格。

[![离线制作页，可选择资产、目标、阶段和渲染路径。](media/roadmap.png)](../Lab/Plugins/SakiProbe/Content/Report/index.html#workflow)

下载后双击 `Saki.cmd` 或在浏览器打开上面的 HTML。选资产和用途，点阶段，查看产物与返工条件。页面可以复制指令，浏览器不会代你运行程序或写入制作单。详细步骤来自[同一份清单](../Pipeline/workflow.json)。

## 选择路线

| 资产 | 起稿先看什么 | 最易漏掉的另一面 |
| --- | --- | --- |
| 角色 | 轮廓、五官比例、表情与分层 | 抬头时的下颌，耳后，衣领下方，手掌握合时的夹缝 |
| 道具 | 真实尺寸、装配顺序、主次比例 | 背面开口、铰链位置、可转动部件和倒角的反光宽度 |
| 场景 | 镜头走向、尺度、视线与光源动机 | 镜头横移露出的新区域，门框背面，镜面反射里的空间 |

```powershell
python -B saki.py plan --kind character --hair mesh --rig --delivery realtime --effect dlaa --create portrait01
python -B saki.py plan --kind prop --delivery still --effect optix --create lens01
python -B saki.py plan --kind scene --delivery film --create hall01
```

不加 `--create` 只预览。创建后读取 `Local/jobs/<名称>/制作单.md`。`job.json` 固定建单时的步骤，后续更新仓库不会重写这张单。名字可用英文、数字、短横线与下划线，首位用英文或数字。保留旧版本时用新名称另建。

- `--delivery still` 选择 Blender 静帧，可以额外选 `optix`。`film` 对应 UE 成片。`realtime` 可规划 `dlaa`、`sr`、`rr`、`fg`、`nr`。三条路都能选 `native` 原生基线。
- `--rig` 按需加入绑定与运动。活动机械、门窗等也适用。`--hair` 仅角色可选 `mesh`、`cards` 或 `groom`。没有这类资产就用 `none`。
- 计划只排步骤。已有半成品时，可以直接用 [inspect](modeling.md) 或 [render](sample.md) 检查，再把已有交付逐项补入记录。

## 跑一次审看与返工

先准备真实的镜头要求和模型文件。以下示例中的文件路径替换为你自己的。只有看过对应结果后才登记。

```powershell
python -B saki.py status lens01
python -B saki.py review lens01 brief --files "D:\Art\镜头单.md" --note "美术审看，确定正面三分之四视图和背侧复核机位"
python -B saki.py review lens01 prop --files "D:\Art\机身.blend" --note "代理审看，背盖转轴离开连接座" --redo
python -B saki.py status lens01 --json
```

修好后再次提交 `prop`，写清修复部位，去掉 `--redo`。`--files` 可跟多个文件。每次都会写一条新的 `reviews/*.json`，包含时间、说明、文件路径、内容摘要和上一步的记录标识。文件不随记录复制。敏感资料和带本机路径的审看记录只留在本地。

| 状态 | 接下来怎么做 |
| --- | --- |
| 可开始 | 打开这一项所列的交接物 |
| 待前置 | 先检查最早未通过的步骤 |
| 已审看 | 对应文件和上一步记录仍与本次审看一致 |
| 返工中 | 按记录修复，用同一机位和另一机位检查 |
| 需复查 | 关联文件丢失、内容改变，或前一步已换版本。由最早变化处依次重新确认 |

同一个 `.blend` 反复覆盖，会让早期记录一并过期。建议按里程碑保存独立副本。外链贴图、缓存和镜头配置也要列在 `--files` 中，单独对工程文件做摘要无法发现外链被替换。审看结果由人或代理填写，显卡是否执行由[渲染证据](nvidia.md)判断。

[建模与动作](modeling.md) · [灯光与镜头](lighting.md) · [交付](delivery.md) · [技能](skills.md)
