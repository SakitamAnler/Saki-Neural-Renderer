# 逐帧拍摄，复核机位并补拍缺帧

Status: done
Blocked by: 14
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

输出电影序列、审片页、可选分层 EXR 和视频。

## Acceptance criteria

- [x] 两台机位与移焦样例能按 24 fps 播放，切点两侧可回看。
- [x] 修改输入会阻止拼接，缺帧可补，成功验收的帧可复用。

## Evidence

[样片与复现](../../../docs/film.md)，[续拍测试](../../../tests/test_film.py)。
