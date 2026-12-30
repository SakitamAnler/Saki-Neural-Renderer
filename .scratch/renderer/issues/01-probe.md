# 在空白宿主得到一份可信的预检报告

Status: done
Blocked by: -
Requires decision: 01, 02

## Parent

[三维制作与渲染](../spec.md)

## What to build

从编辑器菜单或终端检查插件、设备与工程声明，共用一个判定入口。

## Acceptance criteria

- [x] 编辑器注册 Saki 菜单并导出同一次预检的 HTML 与 JSON。
- [x] 仅有 Reflex 或 Epic NeuralRendering 时不推断 DLSS、RR 或 NR 可用。
- [x] 预检不写入被检查的工程，错误输入返回非零状态。
- [x] 无 UE 与 GPU 时可以运行离线测试。

## Blocked by

无实现前置。需要确认[隔离实验](../../decisions/issues/01-isolate.md)、[证据判定](../../decisions/issues/02-evidence.md)。

## Evidence

见[验证记录](../../../docs/verification.md)。用 `python saki.py check` 复跑离线验收，再用 [UE 自检](../../../tools/Smoke-Editor.ps1) 验证隔离宿主。
