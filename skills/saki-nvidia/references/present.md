# 在 UE 独立窗口记录 DLSS 呈现

这份实验测量 Streamline 报告的呈现次数。它不会改变分辨率、打开帧生成或写入工程设置。要回答“哪条发丝消失了”，还需把输出图像和源帧对齐。

## 先用样例练习

在本技能目录运行以下命令。只需要 Python 3.11 或更高版本。

~~~sh
python -B scripts/evidence.py --demo --require-pair
~~~

检查 `input_kind` 为 `synthetic`。四个时间窗里有一个尚未稳定，一个处于后台，剩余两个合计 61 次引擎更新、122 次呈现计数。这个结果只验证读取程序。要看真实记录，打开[绯雪的本地测试摘要](../examples/feixue-summary.json)。

## 在自己的游戏模块采样

在已能运行 DLSS 和 Streamline 的 **C++ 工程副本** 里操作。下述头文件在 UE 5.9.0、DLSS 8.9.1 与 Streamline 2.14.16 部署中编译过。先确认自己的插件版本与模块名。保留未改动的工程。

1. 将 [SakiPresentMeter.h](../scripts/SakiPresentMeter.h) 放进游戏模块。把依赖加到对应 `.Build.cs`。如果在公开头文件引用，就用公开依赖。
2. 在本地玩家控制器或单机 GameMode 中持有一个采样器。每个游戏帧只调用一次。多个世界或玩家分别写日志。在插件初始化和目标视口就绪后开始采样。
3. 使用 Development 构建，重新编译并启动独立窗口。确认 NGX 创建行可见。若默认日志级别隐藏该行，在启动参数里加 `-LogCmds="LogDLSSNGXRHI Log"`。
4. 用同一镜头先拍原生，再单开 SR，最后单独加 FG。每段保留稳定运行的数秒。切出窗口，再切回。各录一局，保留每局原日志。

~~~csharp
PrivateDependencyModuleNames.AddRange(new string[] {
    "DLSSBlueprint", "StreamlineBlueprint",
    "StreamlineDLSSGBlueprint", "StreamlineReflexBlueprint"
});
~~~

若自定义类的头文件需要前置声明，在类外声明 `struct FSakiPresentMeter;`，在类内声明 `TSharedPtr<FSakiPresentMeter> Meter;`。在 `.cpp` 中包含 `#include "SakiPresentMeter.h"`。把下面两条语句分别接到已有的 `BeginPlay` 和 `Tick`，保留 `Super` 调用，并启用该类的 Tick。

~~~cpp
// BeginPlay
Meter = MakeShared<FSakiPresentMeter>();

// Tick, once per ready game view
if (Meter) Meter->Sample();
~~~

编辑器内嵌视口和 `-RenderOffscreen` 适合拍源帧。独立窗口才能完成这里的呈现对照。复核后移除采样调用和本次新增的依赖。

## 读一局记录

~~~sh
python -B scripts/evidence.py --log session.log --out results/run-01.json --require-pair
~~~

脚本接受 UTF-8 的 `LogSakiPresent` 和早期 `LogReply` 逐窗统计，以及 `LogDLSSNGXRHI` 的创建记录。普通工程只有插件加载信息时会输出零个窗口。输出文件已存在时拒绝覆盖。

| 字段 | 读法 |
| --- | --- |
| `size_pairs` | 从左上角为零的 NGX 源与目标矩形读取。只要重新创建资源，就重新统计连续区间。 |
| `sr_size_and_flag_windows` | SR 查询为真，宽高都放大，尺寸比例与屏幕百分比相符。允许 2 像素或目标尺寸 1.2% 中较大的误差，容纳实际分配取整。 |
| `foreground_segments` | 至少两个连续的前台窗口。每窗至少 5 次更新，全部都有多次呈现，倍率相同且总数一致。Streamline 与引擎频率之比偏离该倍率超过 15% 时舍弃，避免把切换时的旧读数算进去。 |
| `first_tick` 与 `last_tick` | 区间首个和末个统计窗口结束时的计数。总更新数看 `ticks`。 |
| `background_single_present_windows` | 在后台的单次呈现窗口。单列，不计入前台倍率。 |
| `invalid_windows` | 计数冲突、缺字段或数值无效。先找日志缺行，避免拼接多局。 |

读取器遇到重复或倒退的 Tick 会拒绝合并。`--require-pair` 在联合观察不足时返回 1，输入错误返回 2。样例的成功不能用于设备验收。

## 哪些结论还缺证据

采样器按游戏线程读取 API。旧格式只保留每窗末次焦点和设置，新格式还在切换时清空当前窗口。两者都没有记录每次扫描输出的时间。动态分辨率、多视图、多交换链或来源不明的日志需要另行核对。中位频率来自各窗口，不能当成端到端延迟。

查清特定画质链路时还要看 GPU 事件、资源和同帧对照。参考 [NVIDIA 帧生成接入指南](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS_G.md)与 [UE 插件入口](https://developer.nvidia.com/rtx/dlss)。

## 让片中的超分署名能追到原图

如果目标是把 UE 的表现剪到分层演示里，在同一局单一超分尺寸稳定后保留原始日志、起止帧和未修改的 PNG。截图必须带 UE 的 UTC 时间戳和原始文件名。第一张之前要有有效测量，最后一张之后再留一个连续窗口。期间没有截图的计数窗口也必须连续。即使输入输出尺寸相同，中途重建超分资源也要拆成两段重新采集。从技能目录执行。

~~~sh
python -B scripts/evidence.py --log session.log --captures frames --frames 196 238 --out session-bound.json
~~~

示例范围包括 196 和 238，共 43 张。记录行应含 `Tracing Screenshot "F196" taken with size: 2560 x 1080`，文件则为 `F196.png`。文件名若有补零，保持日志中的形式。检查 NGX 输入输出矩形、SR 运行标记、呈现 Tick 连续性、原始尺寸、帧序与时间。允许写入时间比 UTC 记录早 2 秒或晚 4 秒，用于文件系统精度与写盘延迟。不要为通过检查修改文件时间。

未带采样器、跨会话、切换了超分尺寸、缺帧、文件被重新导出或写入时间丢失时保留普通统计，补采单局证据。不要把 `--require-pair` 加到单测 SR 的任务上。只有同时要验证帧生成时才要求联合观察。

生成的 `capture.frames` 按源帧号登记原图 SHA-256。交给 `$test-movie-gen` 时把 `sr_report` 指向此 JSON，保持原图和源编号。若有 `$saki-verify` 可用 `--source session-bound.json --against frames` 逐张重读。此链路只把用户提供的运行记录和输入图片对应起来，不能单凭一个 JSON 证明厂商签名、最终屏幕扫描、神经渲染或审美质量。
