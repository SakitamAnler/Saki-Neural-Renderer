# 首版怎样隔离实验

Type: task
Status: resolved
Blocked by: -

## Question

怎样让美术先看到可运行的入口，并确保实验不会改动原项目？

## Answer

建立空地图宿主和项目内的编辑器插件。终端读取已有工程的声明，报告写到独立位置。编辑器自检只打开仓库内的宿主。见[隔离决策](../../../docs/adr/0001-host.md)及[复核命令](../../../docs/quickstart.md)。
