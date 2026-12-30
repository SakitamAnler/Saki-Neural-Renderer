# 从一缕刘海到一次可复验的切换

**第一件事**是固定镜头，在同一台机器上将同一段动作原样跑两遍。若这两遍就有明显差异，开关超分后的差异很难归因。先处理复现问题，再进入画质评审。

[需求规格](.scratch/renderer/spec.md) · [决策地图](.scratch/decisions/map.md) · [验收协议](docs/validation.md) · [怎样继续](docs/handoff.md)

## 交付顺序

```mermaid
flowchart LR
    Host["宿主预检"] --> Replay["原生复拍"]
    Replay --> Motion["发丝运动回放"]
    Replay --> Mask["分区与调色"]
    Replay --> Ext["外置参考"]
    Host --> Build["兼容组合实测"]
    Build --> AA["DLAA"]
    Motion --> AA
    AA --> SR["超分"]
    AA --> RR["光线重建"]
    Build --> FG["独立呈现与插帧"]
    Motion --> FG
    Build --> NR["神经渲染可行性"]
    Motion --> NR
    Access["SDK 访问条件"] -.-> NR
```

图中实线表示本项目选择的实施顺序，虚线是外部条件。图中的分支可以独立退出。具体前置条件由任务文件维护，执行 `.\Saki.ps1 next` 可查当前能推进的工作。

| 交付 | 作者能亲自检查什么 | 停下来的条件 |
| --- | --- | --- |
| [宿主预检](.scratch/renderer/issues/01-probe.md) | 菜单和命令行看到同一份真实插件线索 | 把未知能力当成功 |
| [原生复拍](.scratch/renderer/issues/02-replay.md) | 两次同帧截图可对齐，取消后能回到原设置 | 镜头、曝光或帧号漂移 |
| [发丝运动回放](.scratch/renderer/issues/03-motion.md) | 同步慢放转头和阵风，定位突然截断的那一帧 | 模拟起点无法重现 |
| [角色分区](.scratch/renderer/issues/04-look.md) | 切换银发、眼睛、皮肤、金属和背景，逐区检查边缘 | 眼白被染色，发丝出现硬边 |
| [兼容组合](.scratch/renderer/issues/05-compat.md) | 同一 UE 构建加载官方插件并查询目标功能 | 发行版不匹配、能力未知或缺少授权 |
| [DLAA](.scratch/renderer/issues/06-dlaa.md) | 原生尺寸下检查细发轮廓 | 回退、缩放或缺少执行证据 |
| [超分](.scratch/renderer/issues/07-sr.md) | 输入尺寸相同，比较重建、闪烁和成本 | 实际输入或模型预设无法核对 |
| [光线重建](.scratch/renderer/issues/08-rr.md) | 近看耳后和花饰，回放反射与遮挡 | 缺少匹配的光追信号或重复重建 |
| [帧生成](.scratch/renderer/issues/09-fg.md) | 用真实显示帧和延迟记录检查转头 | 仅有静帧或平均帧率 |
| [神经渲染](.scratch/renderer/issues/10-nr.md) | 先核对接入权与可观测接口，再决定是否制作 | 缺少许可、版本或独立证明 |
| [Magpie 参考](.scratch/renderer/issues/11-external.md) | 对照外部档位，留存原生输入 | 两路取景、裁切或显示变换不一致 |

## 哪些事情可以同时做

引擎适配受阻时，仍可完成原生复拍、Groom 排查和角色分区。两组画面都漂移时先修宿主。只有候选漂移时，再查候选路径。面部质感、发型、工程恢复与性能单独给结论，避免用高帧率抵消明显的穿模。

小版本以能展示的行为来划分。**0.1** 交付预检。**0.2** 目标是可复验的原生回放。下一阶段交付分区和第一条有逐帧证据的 NVIDIA 路径。后续分支按可用性推进，不预设发布日期。
