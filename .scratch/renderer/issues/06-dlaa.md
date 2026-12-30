# 验证 DLAA 原生尺寸抗锯齿

Status: ready-for-agent
Blocked by: 02, 05
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

在相同原生分辨率下比较当前抗锯齿和 DLAA，输出回看与功能执行记录。

## Acceptance criteria

- [ ] 读回输入输出尺寸、抖动、步长、动态分辨率和锐化，锁定非试验变量。
- [ ] 记录视图、帧标识、执行信号及对应输出资源。证据不足时标待核实。
- [ ] 检查移动中的细边、文字与高光，角色分支另看刘海和眼睫，保留回退及恢复记录。
- [ ] 单列 GPU 耗时、可观测的显存指标和原生复拍误差。

## Blocked by

[原生复拍](02-replay.md)、[让匹配构建报告一次真实能力查询](05-compat.md)。
