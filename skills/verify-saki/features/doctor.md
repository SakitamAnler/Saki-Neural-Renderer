# 只读预检

## Sub-features

引擎版本与关联、插件描述、设备清单、目标与配置声明。

## How to get to it (user POV)

在根目录运行 `.\Saki.ps1 doctor`。若指定其它工程，把 `--project` 和它的完整文件路径一起传入。

## Driving it with PowerShell

运行 `.\Saki.ps1 doctor --effect dlaa --json --no-gpu`。核对 `kind` 为 `static_inventory`，`gpuQueried` 为假，所有项的 `execution` 和 `presentation` 保持 `not_measured`。再运行 `.\Saki.ps1 doctor --target editor --effect fg`，应明确提示独立呈现。对不存在的 `.uproject` 应返回 2。

## Gotchas

读取的是磁盘声明，编辑器中未保存的更改不会出现。额外目录和链接只提示。Reflex、NIS 和 Epic 实验插件不能当作 DLSS 证据。
