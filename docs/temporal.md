# 防闪试验

[准备同帧输入](compare.md) · [处理器源码](../Pipeline/post/temporal.cpp) · [运行入口](../tools/stabilize.py)

当原片本身稳定，但增强后静止区域忽明忽暗时，可以把连续画面里的变化拆成两部分。A 是原片，B 是增强版。保留当前的 A，只处理附加的部分 B − A。这个 CPU 示例用于后期对照，独立运行，无需引擎插件、显卡或网络。

## 准备

需要 Python 3.11+、可信的本机 FFmpeg 和 C++17 编译器。两段输入遵守[同帧对照要求](compare.md)，且每条边至少 64 像素。先确认两边的眼睛、相机和动作在同一帧对齐。所有命令从仓库根目录运行。

选择一组编译命令。二进制和编译中间文件留在 `Artifacts`，仓库不提供预编译程序。

```powershell
# Visual Studio 的开发人员 PowerShell
New-Item -ItemType Directory -Force Artifacts | Out-Null
cl /nologo /std:c++17 /O2 /EHsc /openmp Pipeline\post\temporal.cpp /FoArtifacts\temporal.obj /Fe:Artifacts\saki-temporal.exe
```

```bash
# Clang 或 GCC。使用 Windows 工具链时将输出名改为 saki-temporal.exe
mkdir -p Artifacts
c++ -O3 -std=c++17 -fopenmp Pipeline/post/temporal.cpp -o Artifacts/saki-temporal
```

没有 OpenMP 时可去掉 `/openmp` 或 `-fopenmp`，速度会有所下降。使用 LLVM/MinGW 的动态运行库时保持对应的 `bin` 在当前终端的 PATH。编译后的程序会被直接执行，请核对来源。

## 先验证处理器

```powershell
$env:SAKI_TEMPORAL = (Resolve-Path 'Artifacts\saki-temporal.exe').Path
$env:SAKI_TEST_FFMPEG = 'D:\ffmpeg\bin\ffmpeg.exe'
python -B -m unittest discover -s tests -p test_temporal.py
```

这两项环境变量只作用于当前终端。未指定程序时会跳过对应真机检查。测试覆盖固定增益、原片的强运动、交替闪动、硬切和不完整输入。正常时七项均通过，含 FFmpeg 实际编解码。

## 同强度开关

```powershell
$pair = @('--base', 'D:\Review\A.mp4', '--candidate', 'D:\Review\B.mp4',
          '--cuts', '1,49', '--amount', '100', '--ffmpeg', $env:SAKI_TEST_FFMPEG,
          '--processor', $env:SAKI_TEMPORAL)
python -B saki.py stabilize @pair --control
python -B saki.py stabilize @pair
```

第一条输出 `control.mp4`，第二条输出 `stabilized.mp4`，各自在新建的 `Artifacts/temporal-时间戳` 中。`temporal.json` 保留片源和工具指纹、切点、强度、时间轴和输出记录。两次都经历相同的颜色转换和无声视频编码。不要拿已经编码的防闪结果反复处理。若要混合 65% 的增强量，两次同时改用 `--amount 65`。

使用 [compare](compare.md) 时，先以同一份 A 为基准，分别测 `control.mp4` 和 `stabilized.mp4`。检查平均亮度差是否仍接近，再看差值波动。最后直接对照两条输出，原尺寸看睫毛、雾、散景边缘和亮字，原速看有无拖尾和停顿。保留原片与未经处理的直出。

## 适用范围和代价

- 每次只需要五帧，内存随分辨率变化。需要后续两帧，因此适合离线处理。帧数和时长不变，不插帧，不自动合并音轨。
- 从原片估计前后运动。先用三层亮度图找对应块，再做亚像素估计。根据双向一致性和颜色差异降低错误匹配的影响，切镜处中断历史。
- 发生遮挡或大幅光变时，宁可保留未消除的跳动，也不要把旧画面混入新区域。大位移、重复纹理、透明反射和高频细发仍可能匹配错误。
- 这条实现处理显示端 SDR 信号，无法修补源模型、光追噪声、运动矢量或模拟穿插。发现原片也闪时，先回到采样、模拟、曝光和[镜头检查](film.md)。正式线性合成应在对应工作色彩空间中另验。
