# 验证只处理增强差值的防闪参考实现

Status: done
Blocked by: 17
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

在已经对齐的本地 SDR 素材上测试基于运动估计的时间平滑。保留等强度的关闭对照。

## Acceptance criteria

- [x] 编译 CPU 版本，检查无增强的运动、静止偏色、交替亮度、跨镜头与错误输入。
- [x] 在两路真实短片上分别导出开关两条视频，逐帧检查时间戳、长度和格式。

## Evidence

[编译与复验步骤](../../../docs/temporal.md) · [数据流测试](../../../tests/test_temporal.py) · [可审计的实现](../../../Pipeline/post/temporal.cpp)
