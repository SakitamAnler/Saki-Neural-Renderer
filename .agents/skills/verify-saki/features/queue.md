# 当前任务

## Sub-features

实现前置、决策前置、状态、关闭证据和链接。

## How to get to it (user POV)

运行 `python -B saki.py next`，选择显示的实现项。用任务文件和决策文件核对其前置。

## Driving it with the CLI

运行 `python -B saki.py check`，确认无缺失或前向依赖、无悬空链接。`next` 列出的实现必须处于 `ready-for-agent`，实现前置为 `done` 且所有依赖决策已解决。决策列表独立，不会认领工单。

## Gotchas

任务不是按编号顺序强制串行。多个无依赖事项可以一起出现。错误清单先修文件，再重新执行。
