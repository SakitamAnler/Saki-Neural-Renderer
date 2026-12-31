# 让表演在自己的角色上动起来

## 先约定左右和时间

从角色自己的右眼还是左眼更靠近镜头开始。`--near R` 表示角色右眼，正面时通常在画面左边。镜像视频或反方向的眼球控制器先单独试一个向左看的样本。只有水平正方向相反才用 `--flip-x`。反打切换近眼时分段映射。

部门交接前各做一次右眼闭合、左眼闭合、正视、抬眼、张嘴和合嘴。小样只有双眼错峰眨眼，实际项目需要左右眼单测。把眼球、睫毛、眼睑、泪线和高光一起观察，不能只看脸部几何。

## 三个独立的入口

从本技能根目录运行，替换路径，给每次试验一个新目录。第一行是离线练习。第二行读自己的记录。第三行调用本机 UnrealEditor-Cmd 和引擎自带的音频与单目样例。临时工程在 `%LOCALAPPDATA%/Saki/Solve` 下，结束时自动清理，结果和日志写进指定输出目录。

~~~sh
python -B scripts/performance.py --demo --out work/gaze
python -B scripts/performance.py --source take.json --near R --out work/my-take
python -B scripts/performance.py --solve-samples --ue-cmd "D:/UE/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" --out work/solved
~~~

样例在 Windows 的 UE 5.9 上验证，需本机可用的 MetaHuman Animator、配套内容和 Python 支持。用 `audio` 和 `mono` 子目录分别验收。找不到样例或模块时先读当轮日志，对照[样例工程](../examples/SakiAct.uproject)和[解算脚本](../scripts/solve_sample.py)，不要把 `--demo` 改名充当解算结果。

自己的表演输入由 [MetaHuman Performance Asset](https://dev.epicgames.com/documentation/en-us/metahuman/metahuman-performance-asset) 完成求解后，按[提取脚本](../scripts/solve_sample.py)的通道命名整理成 JSON。命令行 `--source` 接收数值曲线，不直接解算 MP4 或 WAV。

## 输入格式

UTF-8 对象，`schema` 为 `saki.mha/1`，`fps` 是固定采样率，`frames` 是按时间递增的对象数组。也可只传数组并另加 `--fps 30`。第一个样本时间为零，第 i 个样本的时间为 (i−1)/fps。先重采样再去掉时间戳。各帧通道集合必须相同，允许附加数值通道。支持每个键前的 `CTRL_expressions_` 前缀，禁止同一通道用两种写法重复出现。

每帧至少 23 个键。下面前 11 个名字各加 `L` 和 `R`，最后一项独立。

~~~text
eyeBlink eyeLookLeft eyeLookRight eyeLookUp eyeLookDown
browRaiseIn browRaiseOuter browDown
mouthCornerPull mouthCornerDepress mouthLipsTogetherU
jawOpen
~~~

| 输出 | 默认控制 | 实际调试 |
| --- | --- | --- |
| NearLid、FarLid | 两眼分别取闭合值 | 单眼逐个测。眼睑、睫毛和泪线同拍 |
| SightX、SightZ | 双眼均值的左右差和上下差 | 确认正负向，保留手工视线偏移 |
| Brow | 内外眉上抬与下压混合 | 注意初始偏置，在中性帧标定 |
| Lips | 张颌乘以未闭唇比例 | 嘴闭合时检查牙齿和反光有无漏出 |
| Smile | 嘴角上拉与下压之差 | 检查负值能否进入目标滑块 |

这是七个针对镜头的简化控制。完整的左右非对称口型、细小肌肉、头部和骨骼需要另外保留。`report.json` 的 `clipped_frames` 记录转换限制。`controls.csv` 用于查看和复验。`performance.bin` 使用小端编码，16 字节头为 `SKA1`、uint32 帧数、float32 帧率、uint32 通道数。每帧按表格顺序存 7 个 float32。

## 接到已有 Blender 5.3 工程

1. 在授权副本中检查相对形态键和滑块方向。复制[映射表](../examples/shape-keys.json)到 `work/map.json`。把 `object` 和 `key` 替换为完整对象名和键名。没有的控制先去掉并标注未绑定。`near` 和输入必须一致。一个源能带动多个对象，每个目标只能出现一次。
2. 目标值为源值乘 `scale` 再加 `offset`，默认 1 和 0，然后裁到目标滑块范围。双向视线只允许正值时，可给同一输入分配两个独立键，其中一个 `scale` 为 −1，两个键各用 0 到 1 的滑块。核对截断是否符合预期。
3. 在本技能目录执行。将 `blender` 换成可执行程序。`--start` 是场景起始帧。`--feather 4` 在片段两端各用四帧混入原表演。选足够长的场景和未使用的输出目录。

~~~sh
blender -b --factory-startup --disable-autoexec "actor.blend" --python-exit-code 1 -P scripts/transfer.py -- --take work/gaze --map work/map.json --start 1 --feather 4 --out work/bound
~~~

脚本按秒线性重采样，例子中的 100 帧 30 fps 输入在 24 fps 下占 80 帧。对关联动作创建副本并保留原动作，目标段内写采样关键帧，边缘补保护帧。检查接缝前后原有曲线的切线。多用户网格、驱动器、NLA、修改器、绝对形态键或锁定曲线需另做适配。未授权时不要移除绑定。原文件不会被保存。

移植前，在 Blender 中取消目标物体上“仅显示活动形态键”的图钉。即使控制曲线写对，单键固定也会阻止其他表情一起显示。首尾渐变会混合旧动作，脚本会把源值和混合值都限制到目标滑块范围，截断数按帧计。

4. 复开新目录 `performance.blend`。`transfer.json` 记录来源、角色近眼、水平翻转、源摘要、重开误差、目标帧段与各键裁切数。只验证了保存后的控制值。以原角度、侧角、睫毛特写检查穿插。脚本替换副本中的活动动作，遇到 NLA 轨道会停下。对照时另开原工程，或按 `original_actions` 切回原动作。不要把测试轨混进原片。如果项目依赖外部贴图，移交时保留原工程引用或另做授权打包。

[返回表演技能](../SKILL.md)
