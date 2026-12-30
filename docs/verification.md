# 如何复验 0.1

**结论范围**　本次验证了只读盘点、路线页、任务依赖、编辑器插件自动注册和导出。没有运行 NVIDIA 图像重建，没有制作新角色，也没有实测帧率或渲染质量。

## 离线

在根目录执行以下命令。测试使用临时工程，不修改本机角色文件。

```powershell
python -B saki.py check
python -B saki.py next
```

`check` 运行行为测试、依赖检查、仓库内部相对链接及关键忽略项检查。测试环境没有 Git 检出时，忽略项测试会标为跳过。`next` 列出无阻塞实现与问题，不写状态。预检返回成功仅表示读取完成。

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

## 已复验的范围

2026-12-30，Windows，UE 5.9.0。在 Python 3.11 和引擎自带的 3.13 下检查了命令行。实际启动隔离编辑器验证菜单注册和导出。浏览器检查使用本机 Edge 的无头实例，另检查了桌面和窄屏截图。原始日志与包含设备信息的预检记录只在本地保留。仓库中的[路线截图](media/roadmap.png)来自没有设备记录的离线模板。

Windows PowerShell 5.1 环境实测可能阻止本地脚本。在该环境用 `.\Saki.cmd doctor --no-gpu` 复查成功，无需改动系统执行策略。UE 编辑器自检使用可运行本地脚本的 PowerShell 7。另对已有工程比对预检前后的工程描述和两份配置文件，校验值没有变化。

本次还发现并修正了两处 Windows 路径问题。传给 UE 的 Python 脚本路径使用正斜杠，防止反斜杠被解释为转义。测试报告归属时会解析长短文件名，避免同一目录用两种名字被误判。
