# 复验记录 · 0.2

| 路径 | 本机做过的检查 | 哪些结论仍需单独验证 |
| --- | --- | --- |
| 制作流程 | 枚举角色、道具与场景分支，检查审看、返工和证据过期 | 每个项目自身的美术通过条件 |
| [R/01](sample.md) | 重新打开模型、导出静态样件、核查不同机位与 Cycles 光追分段 | 贴图制作、游戏预算与角色权重 |
| [硬件](nvidia.md) | Blender 5.3.1 在 RTX 5070 Ti 使用 OptiX，另跑 CPU。核查 Streamline v2.14.16 发布包目录 | UE 内 DLSS 执行与呈现、独立的新宿主兼容性 |
| [多镜头](film.md) | 1152 × 504、64 次采样、CPU、24 fps。96 个原帧，完整播放 4 秒，49 切镜，另做四帧分层 EXR 小样 | 私有项目合成、声音和模拟的准确性 |
| [视频与防闪](temporal.md) | 本机编译 C++17。对同源两段 444 帧视频独立导出控制和处理版，回读时间戳。另用确定性数据检验强度、硬切和缺帧 | HDR、实时帧率、厂商插件与实际创作效果 |
| [UE 交接](delivery.md) | UE 5.9 独立宿主通过菜单、预检和临时静态网格导入自检 | 渲染、材质重建、模拟、Sequencer 与打包 |

### 两条可复核的对照

1. 从相同的 96 帧 PNG 两次生成 R/01 审片视频。在本机的 FFmpeg 9.0.2 下，固定编码选项后，两份文件的 SHA-256 一致。另用[已知变化](compare.md#用四秒样片检查工具)做对照。零差异不标检查帧，加亮两帧后分别命中第 24 和 72 帧，切点两侧没有混算。
2. 另取一对本地 896 × 392、24 fps 的同源视频，用 `stabilize` 的同一组参数分别开关时间处理，均重新编码再解码。以共同原片为 A，五个镜头里有 434 帧可评分。平均亮度差为 14.728 与 14.718，差值波动为 0.384 与 0.228。读数按 [160 像素宽的亮度检查图](compare.md)计算。它只衡量指定条件下的变化，不代表其他视频或整幅画面的观感。

## 离线

在根目录执行以下命令。测试使用临时工程，不修改本机角色文件。

```powershell
python -B saki.py check
python -B saki.py next
```

`check` 运行行为测试、依赖检查、仓库内部相对链接及关键忽略项检查。测试环境没有 Git 检出时，忽略项测试会标为跳过。`next` 列出无阻塞实现与问题，不写状态。预检返回成功仅表示读取完成。

CPU 参考处理器与 FFmpeg 的额外测试需要显式指定可执行文件，未提供时会列为跳过。按[防闪说明](temporal.md)准备后再运行 `check`。程序不需要自动下载依赖。

### 本地审看页

在可用的 Playwright 环境中，按实际输出路径选择以下检查。不要把个人报告、视频或机器清单提交到仓库。

```powershell
node tools/check-review.cjs "Artifacts/sample-实际时间戳/index.html"
node tools/check-film.cjs "Artifacts/film-实际时间戳/review-实际时间戳/index.html"
node tools/check-compare.cjs "Artifacts/compare-实际时间戳/index.html"
```

无浏览器依赖时手工核对原帧、降噪对照、切点、时间条、方向键和移动端布局。高采样样件与首帧动画的实际外观仍需人工查看。

## 真机预检与报告验证

```powershell
.\Saki.ps1 doctor --effect dlaa --json
.\Saki.ps1 doctor --effect fg --target editor
$page = .\Saki.ps1 report --effect rr
$page
```

确认 HTML 与同目录 JSON 一致。切换至帧生成，目标为编辑器时应要求独立呈现。点击项目路线再返回，选择应该保留。检查扫描范围说明和所有验证项。未启动任何渲染时，执行与呈现都应为“未测”。

### 可选浏览器验收

已有 Node.js、Playwright 与 Chromium 时，可选择运行下列命令。若使用本机的 Edge，可将 `SAKI_BROWSER` 设为该浏览器程序的绝对路径。无需改默认浏览器。没有这些工具时可以按上面步骤手工核对。

```powershell
node tools/check-report.cjs "$page" Artifacts/browser-proof
```

脚本启动独立、离线、无头浏览器，测试 1440、820、390、320 像素宽度，要求所有验证项可选，页面不横向溢出，切换不发起外部请求，最后输出 `SAKI_BROWSER_PASS`。可选的第二个参数指定本地截图目录。

## UE 编辑器验收

设置 `SAKI_ENGINE` 指向可信的 UE 5.9 Engine 目录。确保当前检出中的 SakiLab 没有被其它编辑器使用。

```powershell
.\tools\Smoke-Editor.ps1 -Engine $env:SAKI_ENGINE
```

[启动器](../tools/Smoke-Editor.ps1)只启动本仓库的 SakiLab，使用 NullRHI，在 300 秒超时后仅结束本次启动的进程。脚本在退出后检查本次唯一日志，要求以下标识都存在，且没有 Python 错误。

| 标识 | 说明 |
| --- | --- |
| `SAKI_MENU_READY` | 插件启动脚本已注册菜单 |
| `SAKI_REPORT` | 写出自包含页面与相邻的预检记录 |
| `SAKI_SMOKE_PASS` | 编辑器脚本找到菜单、描述文件与报告，没有越权声明渲染已执行 |

测试脚本没有点击真实菜单或触发系统浏览器。实际打开流程见[操作指南](quickstart.md)。这项检查不能代替未来的 DX12、Groom 或厂商功能测试。

## 补充环境记录

2026-12-30，Windows，UE 5.9.0。在 Python 3.11 和引擎自带的 3.13 下检查了命令行。实际启动隔离编辑器验证菜单注册和导出。浏览器检查使用本机 Edge 的无头实例，另检查了桌面和窄屏截图。原始日志与包含设备信息的预检记录只在本地保留。仓库中的[路线截图](media/roadmap.png)来自没有设备记录的离线模板。

Windows PowerShell 5.1 环境实测可能阻止本地脚本。在该环境用 `.\Saki.cmd doctor --no-gpu` 复查成功，无需改动系统执行策略。UE 编辑器自检使用可运行本地脚本的 PowerShell 7。另对已有工程比对预检前后的工程描述和两份配置文件，校验值没有变化。

本次还发现并修正了两处 Windows 路径问题。传给 UE 的 Python 脚本路径使用正斜杠，防止反斜杠被解释为转义。测试报告归属时会解析长短文件名，避免同一目录用两种名字被误判。
