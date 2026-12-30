# NVIDIA 接入前先核对哪几件事

核对时间为 2026-12-30。下载页、头文件和访问范围会变化。安装前按当时的正式版本重新检查。这个项目与 NVIDIA、Epic 没有隶属关系。

## 从哪里开始

1. 在 [NVIDIA DLSS 官方入口](https://developer.nvidia.com/rtx/dlss) 查看 UE 插件支持的具体版本和限制。核对 UE 发行渠道、构建号、插件包、目标平台和图形接口。记录所用版本的发布说明。
2. 在隔离副本确认模块能加载，读取当前目标的能力查询和实际选择。只有文件名与开关时保留“待核实”。
3. 先跑一次原生复拍，再从 DLAA 开始。逐步加入 SR、RR 和独立呈现测试。把执行信号和输出资源关联到同一视图、同一帧。
4. 只有官方 UE 集成确实无法提供必要控制或观测，并且具备相应开发条件时，再评估 [Streamline](https://developer.nvidia.com/rtx/streamline)。不要让两条接入路径争用同一个渲染阶段或交换链。

**版本提醒**　核对时官方入口将 UE 5.9 的 Beta 包限定在 Preview 2，另列 UE 5.8 的包。5.9 正式版需要独立核对。保持当前工程版本，不通过修改描述文件来绕过构建检查。若选择其他版本，可在新的空白宿主中用可重导的测试素材试验。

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
