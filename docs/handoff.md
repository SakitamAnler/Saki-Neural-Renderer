# 从哪一步接着做

1. 从仓库根目录执行 `python -B saki.py next`。读第一项可推进任务和它的前置。需要全局视角时看[路线](../ROADMAP.md)。
2. 运行 `python -B saki.py check`，再按 [saki-verify](../skills/saki-verify/SKILL.md) 选择实际入口。
3. 制作工具可从[角色动作](../.scratch/renderer/issues/19-deform.md)接手。引擎可从[原生复拍](../.scratch/renderer/issues/02-replay.md)接手。已有可复建设备与证据见[验证记录](verification.md)。离线同帧视频只能验证导出结果，不能代替引擎复拍。
4. 涉及 NVIDIA 时先读[版本与权限](nvidia.md)。若兼容组合未确认，保留原工程和当前插件环境。
5. 结束时给出这次实际看见的结果、如何复跑、哪些项没测。更新对应任务及[功能地图](../skills/saki-verify/features/README.md)。

## 收到单个技能或别人的成片

先按[空项目试跑](skills.md#在一台新电脑上试跑)确认技能在当前目录独立可用。实际出片时保存源工程版本、角色近眼、原始帧率、镜头帧号和分层时间表。收到输出用[复验表](../skills/saki-verify/features/artifacts.md)核对。模拟、引擎呈现和最终镜头各自留证。只需修一处时从对应模块开始，避免让其他人重跑整条流程。

## 可直接交给下一次会话

```text
请从 Saki Neural Renderer 当前任务清单继续，先读可推进的第一项。
本轮先在独立宿主完成原生复拍。我要能切换两次拍摄、放大细节、看见误差和恢复结果。
不要改正在使用的角色工程，不要把缺少运行证据的能力标为成功。
```
