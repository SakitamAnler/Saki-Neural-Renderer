# 在转头和阵风中逐帧复验刘海

Status: ready-for-agent
Blocked by: 02
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

在本地副本使用获准的 Groom，分别记录静止、转头和阵风下的双回放，支持锁步、慢放、逐帧和按住切换。

## Acceptance criteria

- [ ] 同一时间轴包含正面、耳后和留作复核的斜侧，标出眉上和后颈观察区。
- [ ] 区分静止、关闭模拟和开启模拟，把发梢截断定位到时间码。
- [ ] 缓存回放与实时模拟单列。保存起点、LOD、步长、风力、预热和每帧标识。
- [ ] 无法可靠重现时，显示不可比原因。

## Blocked by

[复拍同一张原生画面，确认误差来自哪里](02-replay.md)。
