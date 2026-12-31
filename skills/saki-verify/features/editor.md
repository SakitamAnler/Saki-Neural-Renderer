# 编辑器入口

## Sub-features

启动注册、菜单入口、当前宿主解析、输出目录和恢复。

## How to get to it (user POV)

在独立的 SakiLab 空白工程打开顶部 Saki 菜单，点击“打开制作流程与 UE 预检”。核对输出日志指向 `Lab/Saved/Saki` 且浏览器打开同一路径。

## Driving it with PowerShell

设置 `SAKI_ENGINE` 后执行 `.\tools\Smoke-Editor.ps1 -Engine $env:SAKI_ENGINE`。只使用本仓库的宿主。要求同次日志包含 `SAKI_MENU_READY`、`SAKI_REPORT`、`SAKI_SMOKE_PASS`，没有 Python 错误，进程退出码为 0，返回的目录包含 HTML 与 JSON。

样件交接可在命令后加 `-SampleDirectory 'Artifacts\sample-本次时间戳'`。检查同次 `SAKI_HANDOFF_PASS` 和 `handoff.json`，逐项核对[交接结果](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/delivery.md)。

## Gotchas

脚本在真实 UE 编辑器里确认自动注册和导出逻辑，不点击菜单或拉起浏览器。它使用 NullRHI，不能对渲染、交互点击或系统默认浏览器作通过结论。若脚本被阻止，保留日志，不修改全局权限。
