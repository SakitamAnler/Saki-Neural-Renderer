# 核对 Sequencer 与 Movie Render Queue 的镜头交接

Status: ready-for-agent
Blocked by: 16, 20
Requires decision: -

## Parent

[三维制作与渲染](../spec.md)

## What to build

带着多镜头示例进入 UE，核对坐标、焦点、曝光与帧编号。

## Acceptance criteria

- [ ] 源端与 UE 各自生成帧号、切点、实际相机与渲染记录。
- [ ] 导出的帧可完整解码，列出重建差异。中断时保留可续拍信息。
