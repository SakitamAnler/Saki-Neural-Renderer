# 从设定到镜头

[工作流](docs/workflow.md) · [项目目标](.scratch/renderer/spec.md) · [决策地图](.scratch/decisions/map.md) · [接手开发](docs/handoff.md)

提交作品时，先选目标。电影需要源帧和时间连续性，实时交付还要考虑帧时间、输入与呈现。无需等 UE 插件到齐才能做模型、调镜头或在 Blender 拍摄。

```mermaid
flowchart LR
    Intent["设定和用途"] --> Shape["建模与分件"]
    Shape --> Surface["材质与灯光"]
    Shape --> Pose["按需绑定和模拟"]
    Surface --> Shoot["静帧与多镜头"]
    Pose --> Shoot
    Shoot --> Check["审片与同帧对照"]
    Shape --> Host["UE 交接"]
    Host --> Replay["原生复拍"]
    Host --> Build["插件兼容验证"]
    Replay --> AA["DLAA"]
    Build --> AA
    AA --> SR["超分"]
    AA --> RR["光线重建"]
    Build --> FG["呈现与帧生成"]
    Replay --> FG
    Build --> NR["神经渲染"]
    Access["独立访问条件"] -.-> NR
```

## 已经可以复现

| 入口 | 验证什么 |
| --- | --- |
| [选择步骤](.scratch/renderer/issues/12-plan.md) | 角色、道具与场景可以进入同一套制作单，上游变化触发复审 |
| [检查资产](.scratch/renderer/issues/13-asset.md) | 用原创相机或自己的模型检查尺寸、部件、角度与遮挡 |
| [验证渲染](.scratch/renderer/issues/14-optix.md) | 分开核对 Cycles、硬件追踪与降噪，查看原图和同采样对照 |
| [拍摄序列](.scratch/renderer/issues/16-film.md) | 多镜头、光圈和焦平面、逐帧回执、续拍和可选 MP4 |
| [比较两段视频](.scratch/renderer/issues/17-compare.md) | 核对时间轴，拖动分界线，定位要仔细检查的帧 |
| [防闪参考](.scratch/renderer/issues/22-temporal.md) | 比较同一增强强度下的波动和运动拖影 |
| [预检](.scratch/renderer/issues/01-probe.md) 与 [交接](.scratch/renderer/issues/15-uefbx.md) | UE 的安装线索、菜单、临时静态网格导入、尺寸、槽位和 UV |
| [SDK 清单](.scratch/renderer/issues/18-sdk.md) | 从已有 Streamline 压缩包核对目录和头文件，不执行厂商库 |

## 下一轮制作工具

- [角色变形](.scratch/renderer/issues/19-deform.md)　用可分发的原创关节样件，核对权重、变形与极限姿态。
- [材质交接](.scratch/renderer/issues/20-lookdev.md)　让样件的玻璃、漆面、金属和刻字进入 UE，核对曝光与高光。
- [影片交接](.scratch/renderer/issues/21-movie.md)　将时间线和机位交给 Sequencer，复核 Movie Render Queue 的实际输出。

## 引擎接入

| 任务 | 通过条件 |
| --- | --- |
| [原生复拍](.scratch/renderer/issues/02-replay.md) | 两轮同条件输出可对齐，故意改机位能被发现，退出能复原 |
| [发丝运动](.scratch/renderer/issues/03-motion.md) · [材质分区](.scratch/renderer/issues/04-look.md) | 可选压力样例，检查穿插、遮挡和边缘 |
| [兼容组合](.scratch/renderer/issues/05-compat.md) | 同一构建能加载官方包，读回功能支持和失败原因 |
| [DLAA](.scratch/renderer/issues/06-dlaa.md) · [超分](.scratch/renderer/issues/07-sr.md) | 锁定输入尺寸与运动，核对实际模式、输出、稳定性和成本 |
| [光线重建](.scratch/renderer/issues/08-rr.md) | 确认可用的带噪光线、材质信号和被替换的渲染阶段 |
| [帧生成](.scratch/renderer/issues/09-fg.md) | 在有效显示链记录源帧、生成帧、呈现时间和延迟 |
| [神经渲染](.scratch/renderer/issues/10-nr.md) | 先独立确认官方访问条件、版本和可观测接口 |
| [外部参考](.scratch/renderer/issues/11-external.md) | 显示端与原生输出可以同帧核对，记录捕获和恢复条件 |

上图是制作路线。开发任务的实际依赖由各任务头部维护，运行 `python -B saki.py next` 查看未被阻塞的条目。具体能力以[当前验证记录](docs/verification.md)为准。
