# 从交付物反查制作过程

不需要联网、UE 或原作者的环境。打开包含 `SKILL.md` 的技能目录。运行 `python -B scripts/verify.py --source 完整目录`，保留报告相邻的输出。若要另存说明，添加 `--out 自己的新文件.json`。工具成功返回 0，无法复核返回 2。

| 交付 | 自动核对 | 还要打开什么 |
| --- | --- | --- |
| `asset.json` | 源摘要格式、单位、对象与总三角数。用 `--against actor.blend` 校验原件的字节 | 隐藏对象、轮廓、视图层和外部引用 |
| `views.json` | 六个既定机位方向、比例和 6 或 12 张 PNG 的尺寸 | 逐角对比完整与移开部件后的残留 |
| `render.json` | 样件四阶段或实拍三阶段。同采样、降噪、设备、PNG 和源摘要 | 重新看日志与同帧微细节。必要时传 `--against camera.blend` |
| `inspection.json` | 毛发二进制、组、采样、碰撞代理、导向及存在的导入记录。可选的试拍副本也核对摘要 | 关模拟、转头、风、急停。用 `--against 修前目录` 重算所有曲线的位移，复核峰值编号与发根 |
| `report.json` | 七个控制的顺序、二进制与 CSV 每帧数值、采样间隔和范围 | 滑动到眨眼或口型峰值，区分练习和表演输入 |
| `transfer.json` | 移植副本哈希、时长、重开误差、重复映射、滑块截断。`--against 表演目录` 核对来源类型、近眼、水平翻转、二进制和时间基准 | 同视角看睫毛和泪线，检查头尾接入原表演的切线 |
| `saki.present/1` 的 JSON | 前台与后台窗口、呈现计数、超分尺寸和绑定的帧号。`--against 原始PNG目录` 校验原图 | 看原日志、采样位置、设备事件。无绑定的报告只能核对计数 |
| `verification.json` | 影片、循环总时长、静帧、章节、时间表与分层，检查导向帧。有逐帧展板轨迹时，重新计算速度、加速度峰值和首尾位置误差。`--decode` 重新解码 MP4。单一主镜头来源可用 `--against Study.blend` | 看动作峰值、首尾、闪动和静音，自己在播放页试一次定位 |

同一目录同时有 `asset.json` 和更具体的视图或渲染报告时优先后者。单独检查清单请指定文件。呈现 JSON 名称由制作者指定，所以请直接传文件路径。`--against` 提供外部参照，不能自己拿一份新报告当修前基线。影片复验使用系统 FFmpeg、显式 `--ffmpeg 程序路径` 或本环境内的 imageio-ffmpeg。需要 FFmpeg 的 `showinfo` 滤镜。

### 动起来不顺，先排哪一层

1. 先做 `--decode`。它读取每帧的播放时间戳，按报告帧率检查间隔。允许容器时间单位带来的半个刻度舍入。平均帧率相同也可能有单帧错拍。
2. 查看成片的“浏览器播放统计”。刷新后直接播放，不拖动。若浏览器报告掉帧而源文件时间戳等间隔，用系统播放器重播，或换一台机器核对。读数只代表这次播放环境。
3. 两项都正常但切换仍突兀，检查眼神、机位、速度和曝光。时间戳正常也无法排除两个相邻画面内容相同。

~~~sh
python -B scripts/verify.py --source work/after --against work/before
python -B scripts/verify.py --source work/session-bound.json --against work/frames
python -B scripts/verify.py --source work/bound --against work/take
python -B scripts/verify.py --source work/movie --decode --out work/movie-audit.json
~~~

## 怎么写结论

成片中的 `open_peak_frame` 和 `close_peak_frame` 从 1 开始，标记三层中投影位移最大的时刻。播放器能直接跳转。它们和解码画面的最大明暗变化是三项独立读数。用检查页看观察点，不能单凭峰值推断穿插或闪烁。

先说哪一帧、哪个部件和哪个开关会复现问题，给出最小复现命令、证据位置与下一步。示例为“原始截图 43 张逐帧对上。毛发关掉模拟后仍有暗斑，回到贴图和底发检查。未测快速转头。”哈希能说明两份文件是否一致。文件与同一份报告同时被改动、镜头好不好看、效果是否真实来自某张卡，需要分别查原件、画面和运行记录。

[返回复验技能](../SKILL.md)
