# 核查本地 Streamline 发布包

Status: done
Blocked by: 01
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

从可信 ZIP 仅读必要清单和头文件。

## Acceptance criteria

- [x] 生产与开发目录分开输出，拒绝歧义项。
- [x] 缺少 NR 时不推断获得资格或运行成功。

## Evidence

[核对结果](../../../docs/nvidia.md)和[测试](../../../tests/test_sdk.py)。
