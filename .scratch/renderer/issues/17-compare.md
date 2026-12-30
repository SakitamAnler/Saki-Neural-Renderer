# 在同一解码时钟下检查两路输出

Status: done
Blocked by: 16
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

对已导出视频定位差值异常的帧，避免用容器时长代替帧验证。

## Acceptance criteria

- [x] 时间戳不连续或色彩不符时拒绝合并。
- [x] 单视频分界线可拖动，时间测量排除切镜。

## Evidence

[对照流程](../../../docs/compare.md)和[测试](../../../tests/test_compare.py)。
