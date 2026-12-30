# 让 DLAA 在一段细发镜头中可核实

Status: ready-for-agent
Blocked by: 03, 05
Requires decision: -

## Parent

[角色渲染对照台](../spec.md)

## What to build

在相同原生分辨率下比较当前抗锯齿和 DLAA，输出回看与功能执行记录。

## Acceptance criteria

- [ ] 读回输入输出尺寸、抖动、步长、动态分辨率和锐化，锁定非试验变量。
- [ ] 记录视图、帧标识、执行信号及对应输出资源。证据不足时标待核实。
- [ ] 检查刘海、眼睫和瞳孔的动态边缘，保留回退及恢复记录。
- [ ] 单列 GPU 耗时、可观测的显存指标和原生复拍误差。

## Blocked by

[在转头和阵风中逐帧复验刘海](03-motion.md)、[让匹配构建报告一次真实能力查询](05-compat.md)。
