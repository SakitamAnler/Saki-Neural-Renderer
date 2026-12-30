# 本地任务清单

任务随 Git 保存，不依赖在线账号。这里选用本地 Markdown，技能提及发布时按本地文件处理。同步 GitHub Issues 需要单独的发布决定。

## 实现任务

[规格](../../.scratch/renderer/spec.md)与[实现任务](../../.scratch/renderer/issues)遵循 `.scratch/renderer/issues/NN-slug.md`。首行写标题，依次写 `Status:`、`Blocked by:` 和 `Requires decision:`。用两个数字表示同一目录内的编号，多个以英文逗号隔开，无前置填 `-`。每项要能独立演示，包含 `## What to build`、`## Acceptance criteria`、`## Blocked by`。完成时保留 `## Evidence` 与复验方式，讨论追加在 `## Comments`。

## Wayfinding operations

[决策地图](../../.scratch/decisions/map.md)只记录去向和已定结论，子问题在同级 `issues/NN-slug.md`。`Type:` 可以是 `task`、`prototype`、`grilling`、`research`。`Blocked by:` 只引用决策。认领前检查前置，改 `open` 为 `claimed`，写入 `## Answer` 后改 `resolved`，在地图加一行带链接的结论。需要用户判断的 `grilling` 等待本人回答。

## 读取顺序

`python saki.py next` 列出无阻塞且已准备好的实现任务，以及独立待决问题。它只读文件，不自动认领。`python saki.py check` 检查依赖、链接与行为。新迭代若增加清单，应先将其加入读取器并验证。
