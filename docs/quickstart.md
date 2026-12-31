# 本机操作

只安装六个技能时先读[独立使用与整套试拍](skills.md#在一台新电脑上试跑)。下文的 `saki.py` 命令在完整仓库中运行。

## 从哪一个入口开始

| 目标 | 本机需要什么 | 使用入口 |
| --- | --- | --- |
| 看流程和复制提示词 | 浏览器，下载完整仓库 | [制作页](../Lab/Plugins/SakiProbe/Content/Report/index.html#workflow) |
| 用制作单和审看记录 | Python 3.11+，仅标准库 | [建单](workflow.md) |
| 检查模型、布光和实际出图 | 另需 Blender，已验证 5.3.1。OptiX 需要兼容显卡和驱动 | [建模](modeling.md) · [样片](sample.md) |
| 生成可旋转的分组发束 | Python、NumPy 和 SciPy | [局部练习](../skills/saki-groom/references/forelock.md) |
| 表情与眼神联动 | Python 标准库。移植需 Blender，求解样例需 UE | [表演输入](../skills/saki-performance/references/curves.md) |
| 做首页同款分层演示 | 视频依赖和 Blender，纯图片序列可不启用三维展板 | [拍摄与转场](../skills/test-movie-gen/references/production.md) |
| 从交付文件反查 | Python 标准库，完整解码另需 FFmpeg | [交付物复验](../skills/saki-verify/features/artifacts.md) |
| 检查 UE 插件线索 | 可信引擎目录与工程描述文件 | 下方的 `doctor` 和 `report` |
| 验证样件实际导入 | Windows、UE 5.9 编辑器和 PowerShell | [临时交接](delivery.md) |

```powershell
python -B saki.py plan --kind scene --delivery film
python -B saki.py inspect --source "D:\Art\场景.blend" --views --open
```

自动查找 Blender 失败时加 `--blender "D:\Tools\Blender\blender.exe"` 或设置 `SAKI_BLENDER`。启动失败看本次工作目录里的脚本日志。不要用来源不明的程序或工程做本机验证。

## 不装 UE 也能开始

- 想先看一件物体，从[白模到布光](sample.md)做一台相机。
- 想看景深，运行 `python -B saki.py film --demo --start 47 --end 50 --width 448 --samples 3`。本机需要 Blender，程序找不到时加 `--blender` 指向可执行文件。再按[完整拍摄步骤](film.md)输出视频。
- 已经有两段素材，用[同帧对照](compare.md)检查闪动。只需要 Python 和本机 FFmpeg。
- 手上有官方 Streamline 压缩包，用 `python -B saki.py sdk --source "本机文件.zip"` 核对目录。命令不安装或加载库。

## 只读规划

打开 [离线页面](../Lab/Plugins/SakiProbe/Content/Report/index.html) 或阅读[项目路线](../ROADMAP.md)。下载后的 HTML 可以断网使用。没有预检数据时只显示规划。GitHub 上直接点 HTML 文件看到的是源码。

## 用命令行预检

**Windows 快捷入口**　双击根目录的 [Saki.cmd](../Saki.cmd)。脚本查找可信的 `SAKI_ENGINE` 或用户目录、Program Files 下的 UE 5.9。找到时用引擎的 Python 生成并打开报告。没有可用的引擎 Python 时，双击只打开静态规划页。带参数时，缺少该运行环境会明确返回 2。终端里可以使用 `.\Saki.cmd doctor`、`.\Saki.cmd report`、`.\Saki.cmd check` 和 `.\Saki.cmd next`。它们不依赖 PowerShell 脚本执行权限。

Windows 可使用 PowerShell 与可信 UE 安装自带的 Python。离线命令本身只需 Python 3.11 或更高版本，无第三方包。下列命令从仓库根目录运行。

```powershell
.\Saki.ps1 doctor
.\Saki.ps1 doctor --effect rr --target editor --json
$page = .\Saki.ps1 report
$page
```

打开最后一行返回的文件即可。报告写入 `Artifacts/<UTC 时间>/index.html`，旁边是 `preflight.json`。同一命令重复运行会另建目录。终端输出可以重定向，`doctor` 本身不生成报告。

如果安装位置不同，或想检查已有工程，先将对应路径放入变量。下面的路径需要替换成自己的实际路径。

```powershell
$env:SAKI_ENGINE = 'D:\Epic Games\UE_5.9\Engine'
$project = 'D:\MyProject\MyProject.uproject'
.\Saki.ps1 doctor --project $project --effect dlaa
.\Saki.ps1 report --project $project --target standalone --effect fg
```

`--engine` 可以指定可信 UE 根目录或其中的 Engine 目录。包装脚本依次尝试显式路径、`SAKI_ENGINE`、用户目录及 Program Files 下的默认 UE 5.9，再寻找本地 Python。若脚本执行受限，使用自己的 Python 直接运行，不必更改系统安全设置。

```powershell
python -B saki.py check
python -B saki.py next
python -B saki.py doctor --engine $env:SAKI_ENGINE --project $project --no-gpu
```

| 参数 | 可用值 | 含义 |
| --- | --- | --- |
| `--effect` | `native look dlaa sr rr fg nr external` | 选择报告的起始项，默认 `dlaa` |
| `--target` | `editor standalone packaged` | 计划验证的目标，默认 `editor`。不会启动该目标 |
| `--no-gpu` | 开关 | 跳过 Windows 本机设备查询 |
| `--json` | `doctor` 使用 | 输出完整预检记录，适合脚本 |
| `--open` | `report` 使用 | 请求默认浏览器打开刚生成的本机页面 |

**退出码**　预检返回 0 表示完成盘点。即使缺插件也能成功盘点。输入错误返回 2，离线测试失败返回 1。

## 在 UE 里看

1. 使用 UE 5.9 打开 [Lab/SakiLab.uproject](../Lab/SakiLab.uproject)。工程不含角色，默认空白地图。
2. 选择顶部 **Saki → 打开制作流程与 UE 预检**。插件会在本项目的 `Saved/Saki` 写入报告，再请求默认浏览器打开。若没有自动打开，从输出日志查 `SAKI_REPORT`。
3. 进入 UE 预检，选择 DLAA，再选帧生成。前者检查文件线索，后者在编辑器目标下提示改用独立呈现。回到制作流程查看后续步骤。
4. 关闭报告和隔离编辑器即可。其它工程无需安装插件。若系统阻止启动脚本，保留原权限，先用终端路径检查。

## 能读什么

- 读取 `Build/Build.version`、指定 `.uproject`、其 `Config/DefaultEngine.ini` 及引擎与工程 Plugins 中**已知名称**的描述文件。路径链接和额外目录不会自动展开。未发现仅表示本次范围内没有线索。
- Windows 下可用系统 `nvidia-smi` 读取设备名、驱动与显存。它无法证明 UE 选择了哪张卡。省略设备查询仍能检查描述文件。
- 不执行目标工程的启动脚本，不读取角色内容与第三方密钥，不安装依赖，不动全局偏好。使用 UE 打开独立宿主时，UE 会产生自身的缓存和日志。
- 详细 JSON 和 HTML 保留元数据。公开提交前请勿附上本机报告或原始日志。

编辑器入口缺失时先核对 SakiProbe 和 PythonScriptPlugin 的项目声明，再运行[自检](verification.md)。进入采集阶段前先读[验收方法](validation.md)。
