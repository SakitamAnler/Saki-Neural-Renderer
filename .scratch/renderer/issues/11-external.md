# 给外部参考保留可解释的同机位对照

Status: ready-for-agent
Blocked by: 02
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

使用现有 Magpie 档位做同场景开关对照。获准画面只留本机。

## Acceptance criteria

- [ ] 记录原设置、输入几何、采集阶段、色域、裁切和曝光。
- [ ] 记录外部档位和显示输出，不以档位名称推断实际模型。
- [ ] 无法对齐时只记录审美方向，不和引擎结果合并评分。
- [ ] 确认前台窗口和原档位恢复。

## Blocked by

[复拍同一张原生画面，确认误差来自哪里](02-replay.md)。
