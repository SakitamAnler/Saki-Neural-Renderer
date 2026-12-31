---
name: saki-nvidia
description: 在 Saki 工程中验证 NVIDIA 画质路径。用于实际运行 Cycles OptiX 同采样降噪对照，核查 Unreal DLAA、DLSS 超分、光线重建、帧生成与 Reflex、神经渲染的官方接入与回退证据。
---

# 在对应宿主取得证据

先确定用户想看的输出位置和要解决的视觉问题。导出静帧、游戏实时呈现、电影序列分别给结论。已指定 UE 时不可用 Blender 成图冒充接入成功。只需确认可用性时先做只读检查。

在完整仓库根目录运行下文的 `saki.py` 命令。只安装本技能时，先在技能目录按[前台呈现实验](references/present.md)运行自带脚本。要用主程序，先检出 [Saki-Neural-Renderer](https://github.com/SakitamAnler/Saki-Neural-Renderer) 并核实根目录有 `saki.py`。采用本机已有依赖，不把 SDK 或用户日志上传。

## 先把“像开了 DLSS”说清楚

问法有歧义时先看原生片、设备和用户指的帧。想让眼神光、发丝和散景更有层次，固定焦点与曝光先拍原生图。边缘只在运动后闪烁，查遮挡解除、输入分辨率、运动向量和历史重建。动作是否更流畅要比应用帧和实际呈现。三种需求的证据不能互换。

## 只安装本技能时

在技能目录用 Python 3.11+ 运行第一行，验证能区分活动与退回。第二行仅在本次 UE 主机已写出时间戳、呈现计数和原始 PNG 时使用。没有这些数据就用 `--log` 单独读数。

~~~sh
python -B scripts/evidence.py --demo
python -B scripts/evidence.py --log session.log --captures frames --frames 196 238 --out session-bound.json
~~~

交给 `$test-movie-gen` 的是同一局输出的 `session-bound.json` 和未经转码的逐帧原图。先看 `capture.frames` 是否完整，换帧、调色和改尺寸会破坏对应关系。日志不含观测行时按[记录格式](references/present.md)补采。不要用合成记录给实片署名。

## 前台呈现与回退

1. 读用户提供的单局记录，区分应用帧、Streamline 呈现计数和显示器实际扫描。没有计数器时按[采样方法](references/present.md)在隔离副本加入观测，保留原始基线。
2. 在技能目录运行 `python -B scripts/evidence.py --log session.log --require-pair`。先看有效窗口数，核对源目标矩形，再报告连续前台区间与失焦区间。样例必须标明是合成输入。
3. 联合读数只能支持对应窗口的 SR 和 FG 观察。若问 DLSS 5，另找神经渲染的官方模块、功能状态、逐帧事件和同源开关对照。缺证时明确保留待验。不要合并 RR、外置滤镜或路径追踪的结论。

## Blender 静帧

1. 从仓库根目录运行 `python -B saki.py render --source "已保存的场景.blend" --device optix --samples 8 --final-samples 128`。用本地信任的场景副本。没有用户资产且只要求验证工具时使用 `sample --device optix`。详见[样件与约束](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/sample.md)。
2. 打开本次返回的 `index.html` 和同目录 `render.json`，逐项看 `raw` 与 `filtered` 的相机、采样、尺寸、设备与日志分段。检查 `shot.log` 中对应的硬件追踪、降噪器类型和实耗时。缺字段时说明未确认。路径追踪设备和降噪器分别核实。
3. 打开原尺寸，先找变差的纹理或小字，再看暗部和高光。高采样 `beauty` 另列，不能拿来归因同采样降噪。没有设备、日志不完整或退出失败时保留记录。CPU 可以验证资产，手动另跑并单独标注。
4. 工具用于单相机、单视图层的预览。交付透明、线性 EXR、合成器或动态画面时保留制作要求，返回对应工程原生导出并另验。

## 逐帧与外部增强

- 对动画按[拍摄说明](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/film.md)使用 `film`。先看目标帧和切点，检查每帧的设备、采样、相机与光圈。不同降噪器的静帧和移动画面分别复核。
- 对同源录制按[同帧对照](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/compare.md)使用 `compare`。先核实捕获帧号和镜头边界，再看指标找异常。原片、原强度增强、防闪和创作调色分开留存。减弱处理或压缩引起的变化不能算作防闪收益。
- 后期需要防闪时，可按[等强度试验](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/temporal.md)先跑 `--control` 再跑 `stabilize` 同一设置。保持切镜列表一致，交代视频是否带音轨与相同片源的解码检查。此步骤是 CPU 参考后期。
- 用户要原生插件时，外部处理只能作为独立参考。已有 Streamline SDK 时运行 `sdk --source 本机压缩包.zip`。记录目录实查与头文件声明，不能把其中任何一项当运行结论。

## UE 实时接入

1. 查[接入手册](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/nvidia.md)和当前官方发布说明。先 `doctor --target editor --effect dlaa --json`，明确目标工程和引擎。已给路径时补 `--project`、`--engine`，Windows 可用 `.\Saki.cmd`。说明精确版本、适用范围和缺件。不能用别的 UE 构建强行替换现有工程。
2. 有对应官方包、授权和工程副本后，核对模块实际加载、渲染设备、RHI、目标与逐功能查询结果。没有对应入口就报告阻塞。外部 Magpie、Epic 同名模块、驱动开关、OptiX 运行回执都不能代替 UE DLSS。
3. 选择一个可复验的场景。先锁镜头拍两次基线。DLAA 同尺寸，SR 同低分辨率输入，RR 核实带噪信号和被替换的阶段，FG 在独立显示链核实真实帧和延迟。记录请求和实际生效的预设，不能仅按字母认定组合。
4. 每次切换跟踪同一视图、源帧、输出资源、执行和呈现。未证实的项写未知。复验另一台机位，分开报告几何、反射、动态细节、GPU 耗时和回退。非实时序列不使用插帧证明渲染质量。
5. 结束后核对现场恢复。通用验收按[验证方法](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/validation.md)。需要试验新的版本、下载需要额外授权的组件或接管交换链时，先说明影响和可选路线。工程只包含代码和可公开的证据，不收集私有运行库。
