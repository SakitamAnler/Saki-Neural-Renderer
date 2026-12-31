# 镜头、输出与防闪

## 拍摄

1. 按[短片示例](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/film.md)运行 47 至 50 帧。首尾应完整，在 49 换机位。重开 `index.html`，切到原帧核对当前相机、镜头毫米数、对焦与光圈。再运行全部 96 帧。确认无声 MP4 的实际解码帧数和帧率，未提供 FFmpeg 时只验原帧。
2. 对本次练习单使用相同命令加 `--resume`。应复用已核实的帧并另存审片目录。故意修改参数应停止，不能拼接不同的源场景。缺帧与损坏案例用 `tests/test_film.py` 内的临时目录测试，不改用户的原帧。
3. 原尺寸回看最大运动、切点前后、焦外反光和运动停止处。相机名、运行日志和图像指纹分别核对。静帧不通过时先处理原片。

## 对照

用已确认同一内容、同一剪接的 A 和 B 按[时间轴验证](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/compare.md)运行。检查每个镜头的起止、时间基、左右位置与峰值帧。两条视频可能有一致的时间戳和不同的动作，必须再看原画面。指标只帮助选检查帧。

若要检验[防闪程序](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/temporal.md)，在本地编译后跑包含可执行文件的测试。先做 `--control`，再同强度处理。比较两份输出相对于同一原片的波动。播放原速并逐帧检查遮挡边界、运动字和背景灯，不可仅凭分数交付。

## 可选浏览器回归

本机已有 Playwright 时，使用 `node tools/check-film.cjs "审片页路径"` 和 `node tools/check-compare.cjs "对照页路径"`。必要时将 `SAKI_BROWSER` 指向可解码 H.264 的 Chromium 浏览器。检查 1440、820、390 和 320 四种宽度，以及无外部请求、左右分区、原帧和切点导航。不可用时手工核验并注明范围。
