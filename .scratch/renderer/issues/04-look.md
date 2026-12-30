# 只改变发丝质感，保住眼白和发饰

Status: ready-for-agent
Blocked by: 02
Requires decision: -

## Parent

[角色渲染对照台](../spec.md)

## What to build

建立材质分类和覆盖预览。按住快捷键回到原渲染，比较同一项调色与边缘。

## Acceptance criteria

- [ ] 分别查看银发、皮肤、眼睛、金属与背景，标出覆盖缺口与交叉遮挡。
- [ ] 检查刘海下的眼白，记录目标区域外的差异。
- [ ] 保留基线、遮罩、候选及恢复记录，注明为自研调色。
- [ ] 采集阶段无法提供可靠遮罩时保留原生输出，说明缺失通道。

## Blocked by

[复拍同一张原生画面，确认误差来自哪里](02-replay.md)。
