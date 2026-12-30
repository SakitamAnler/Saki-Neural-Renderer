# 让匹配构建报告一次真实能力查询

Status: ready-for-agent
Blocked by: 01
Requires decision: 04

## Parent

[角色渲染对照台](../spec.md)

## What to build

在选定构建的一次独立试验中读取指定功能的支持状态和拒绝原因。

## Acceptance criteria

- [ ] 记录官方来源、插件版本、UE 构建号、平台、图形接口与目标，只提交可分享摘要。
- [ ] 核对模块加载和实际选用的设备，展示官方查询的原始结果或不可观测原因。
- [ ] 缺件、禁用和不兼容时不产生执行结论。
- [ ] 隔离副本移走选装依赖后，空白宿主和预检仍可用。

## Blocked by

[在空白宿主得到一份可信的预检报告](01-probe.md)。需要确认[选择宿主](../../decisions/issues/04-host-choice.md)。
