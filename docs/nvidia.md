# NVIDIA · 两个宿主分别验证

核对时间为 2026-12-30。下载页、头文件和访问范围会变化。安装前按当时的正式版本重新检查。这个项目与 NVIDIA、Epic 没有隶属关系。

## Blender 主机上的真实路径追踪

```powershell
python -B saki.py sample --device optix --width 1600 --samples 12 --final-samples 320
```

Cycles 负责路径积分，光线依次与场景相交，按材质继续采样。[OptiX](https://developer.nvidia.com/rtx/ray-tracing/optix) 提供 GPU 光线追踪能力，OptiX 降噪是另一项可单独开关的处理。上面的命令使用 Blender 自带的 Cycles 后端，仓库没有嵌入 NVIDIA SDK。

本机验证过 Blender 5.3.1 与 RTX 5070 Ti。检查同一次 `shot.log` 的 `SAKI_BEGIN_raw` 至 `SAKI_END_raw`，以及相邻的 `filtered` 和 `beauty` 分段。`render.json` 汇总以下证据。

| 问题 | 对照什么 |
| --- | --- |
| 谁在追踪光线 | `observed.pathTracingOn` 包含 OptiX 设备，`hardwareRayTracing` 为 `On`。不要只看请求的设备名 |
| 采样有没有跑完 | 核对每一段最终统计的 `observed.samples`，单个进度块不代表全部采样 |
| 降噪真的执行了吗 | 原始图没有降噪记录。候选图检查设备、`filterReported` 与非零耗时 |
| 光线一定反弹了这么多次吗 | `maxBounces` 是上限，不能推断每条光路都达到了上限 |
| 结果够好吗 | [同采样看原图和降噪图](sample.md)，再独立看高采样结果。运行证据无法替代美术判断 |

## 只读核对 Streamline

从 [NVIDIA-RTX 的正式发布页](https://github.com/NVIDIA-RTX/Streamline/releases)取得可信的 SDK 压缩包。核对发布方给出的摘要和适用条款。保存在仓库以外。

```powershell
python -B saki.py sdk --source 'D:\SDK\streamline-sdk-v2.14.16.zip'
```

可加 `--json`。脚本核对版本、头文件定义、Windows x64 目录和不同配置下的文件名，不解压或加载 DLL。

实查 [v2.14.16](https://github.com/NVIDIA-RTX/Streamline/releases/tag/v2.14.16) 的这一份压缩包时，`kFeatureDLSS_NR` 为 1004，production 和 development 中都能找到 SR、RR、FG 对应的文件，两个目录内均未见 `sl.dlss_nr.dll`。这条记录只描述本次包内容。它不能证明其他发行方式或授权情况，也不能证明设备执行过某项功能。重新下载后请以实查为准。

## UE 实时路径

项目已提供引擎构建与插件声明盘点、编辑器入口、临时道具导入。UE 路径追踪器、硬件光追效果、DLSS 光线重建与 Blender OptiX 分别验证。UE 内的正式 NVIDIA 插件加载、能力查询和逐帧调用仍待实施。

1. 在 [NVIDIA DLSS 官方入口](https://developer.nvidia.com/rtx/dlss) 查看 UE 插件支持的具体版本和限制。核对 UE 发行渠道、构建号、插件包、目标平台和图形接口。记录所用版本的发布说明。
2. 在隔离副本确认模块能加载，读取当前目标的能力查询和实际选择。只有文件名与开关时保留“待核实”。
3. 先跑一次原生复拍，再从 DLAA 开始。逐步加入 SR、RR 和独立呈现测试。把执行信号和输出资源关联到同一视图、同一帧。
4. 只有官方 UE 集成确实无法提供必要控制或观测，并且具备相应开发条件时，再评估 [Streamline](https://developer.nvidia.com/rtx/streamline)。不要让两条接入路径争用同一个渲染阶段或交换链。

**版本提醒**　核对时官方入口将 UE 5.9 的 Beta 包限定在 Preview 2，另列 UE 5.8 的包。5.9 正式版需要独立核对。保持当前工程版本，不通过修改描述文件来绕过构建检查。若选择其他版本，可在新的空白宿主中用可重导的测试素材试验。

### 一次引擎验证如何走

- **启动**　记录实际 UE 构建与 RHI、驱动、设备、编辑器或独立目标、模块版本、功能可用性和失败原因。描述文件只证明本机有线索。
- **配置视图**　先保留原生相机、曝光、尺寸和画质记录。确认由谁负责升频、降噪、锐化和最终呈现。记录输入输出区域及缓冲区有效期。
- **跟踪一帧**　同一视图的源帧、深度、运动、抖动、曝光、历史重置和实际输出纹理要能对应。观察 API 状态、GPU 事件和最终使用的资源。暂停恢复、切镜、变更尺寸时另测。
- **呈现与恢复**　FG 用带真实交换链的窗口验证，单独跟踪 HUD 和延迟。退出或失败时恢复项目原配置与原生路径，复查没有残留覆盖。

## 每一条路径要什么证据

| 路径 | 最少要观察的内容 | 经常被误判的情况 |
| --- | --- | --- |
| DLAA | 原生输入输出、模式回读、对应帧执行 | 屏幕百分比为 100 只能说明一项配置 |
| DLSS SR | 输入颜色、深度、运动矢量、抖动、曝光处理、实际尺寸与执行记录 | 画面变锐或换了显示比例 |
| RR | 当前帧未降噪信号、表面属性、运动与深度、重建后的输出 | 开了光追阴影、硬件 Lumen，或仍走原降噪路径 |
| FG 与 Reflex | 有效呈现目标、生成帧与源帧对应、延迟标记、显示时序与失败状态 | 只看平均 FPS，或只找到 Reflex 模块 |
| DLSS 5 神经渲染 | 官方访问条件、目标构建支持、该功能自己的调用与结果 | Epic 同名实验插件、公开头文件、外置处理结果 |

具体信号按所用版本核对 [SR 编程指南](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS.md)、[RR 编程指南](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS_RR.md) 与 [FG 编程指南](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS_G.md)。公开接口名称属于技术线索，不等同于本项目已取得某项功能或已成功执行。

## M 和 F 怎么测

在核对的 Streamline 定义中，[SR 的 M](https://github.com/NVIDIA-RTX/Streamline/blob/main/include/sl_dlss.h#L63) 对应性能模式的预设，[RR 的 F](https://github.com/NVIDIA-RTX/Streamline/blob/main/include/sl_dlss_d.h#L39) 属于另一组重建预设。同一个字母在两个功能里含义也可能不同。记录请求值、实际确认值及其来源三列。没有回读能力时保留“实际未知”。

先在独立试验中验证 SR，再验证用 RR 替换原方案的试验。RR 路径检查是否重复执行了升频。[官方 RR 验收表](https://github.com/NVIDIA-RTX/Streamline/blob/main/plugins/streamline-agent-skills/skills/integrate-dlss-rr/references/validation-checklist.md)明确要求排除在 RR 后再次运行 DLSS SR 的情况。不能因为选择界面同时出现 M 和 F 就声称两种模型逐道生效。

## 神经渲染独立跟踪

[NVIDIA 开发者论坛答复](https://forums.developer.nvidia.com/t/official-dlss-5-neural-rendering-plugin-access-for-unreal-engine-5-8-2/382731/11)说明答复时 SDK 面向合作伙伴。项目尚未确认可用的公开接入包或单独授权。涉及账号、许可证或分享限制时，先明确适用范围。该分支不阻挡其余工作。

[Magpie 的相关实现](https://github.com/SAOG0721/Magpie)可用于研究显示端采集和档位设计。外置处理可能使用厂商技术，外部记录不足以证明 UE 内部提供了真实的深度、运动或材质输入。明确区分两边的观察位置。


对外置增强、电影后期或两种输出的变化，可以用[同帧视频对照](compare.md)找问题帧。相同画面在不同捕获路径的读数可能不同。保留原片与输出、效果设置、帧号映射和当时的日志。
