# 分区调整材质，保护相邻区域

Status: ready-for-agent
Blocked by: 02
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

建立材质分类和覆盖预览。按住快捷键回到原渲染，比较同一项调色与边缘。

## Acceptance criteria

- [ ] 分别查看不透明、透明、金属与背景，角色分支再区分皮肤、头发和眼睛。
- [ ] 检查遮挡处的漏色和硬边，记录目标区域外的差异。
- [ ] 保留基线、遮罩、候选及恢复记录，注明为自研调色。
- [ ] 采集阶段无法提供可靠遮罩时保留原生输出，说明缺失通道。

## Blocked by

[复拍同一张原生画面，确认误差来自哪里](02-replay.md)。
