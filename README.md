# Saki Neural Renderer

**在 Unreal Engine 里看清每一束头发，弄明白每一次画质变化。**

[项目路线](ROADMAP.md) · [实际操作](docs/quickstart.md) · [工程设计](docs/architecture.md) · [验收方法](docs/validation.md) · [技能用法](docs/skills.md)

> **0.1 · 预检可用**　UE 编辑器菜单、命令行和离线报告已实现。还没有接入 NVIDIA 渲染功能。第一组镜头会先拍两遍原生画面，测出发丝本身造成的差异。

角色转头时，额前的一簇头发忽然截断，可能是碰撞、遮挡、时间累积，也可能是两次回放时发丝已经不在原位。Saki 从同机位回放入手，让美术可以放大看发尖、耳后和瞳孔，让开发可以追到那一帧执行了什么。

[![Saki Lab 离线路线页。宿主预检已经可用，其余步骤依次验证。](docs/media/roadmap.png)](ROADMAP.md)

## 先看效果路线

| 要看的地方 | 对照方法 | 判断依据 |
| --- | --- | --- |
| 额前刘海和睫毛 | 同尺寸原生抗锯齿 ↔ DLAA | 转头时发尖是否消失，瞳孔有没有残影 |
| 耳后发根、花饰反射 | 固定光追路径，比较两种降噪结果 | 发根暗斑是否跟着光线移动，金属是否闪烁 |
| 皮肤和眼白 | 原生 ↔ 只调整选中的材质区 | 不该改变的区域有没有被压暗 |
| 马尾和游戏界面 | 同一次运动，分开统计渲染帧和显示帧 | 补出的帧是否真的显示，边缘和文字是否稳定 |

**先看规划**　下载后直接打开[离线路线页](Lab/Plugins/SakiProbe/Content/Report/index.html)。GitHub 上的同一文件显示源码，也可以直接阅读[路线图](ROADMAP.md)。

**在本机检查**　Windows 下双击 [Saki.cmd](Saki.cmd)。有匹配的 UE 自带 Python 时会生成并打开报告，缺少运行环境时会打开离线路线页。

**在 UE 里用**　用 UE 5.9 打开 [SakiLab](Lab/SakiLab.uproject)。空地图是预期行为。在顶部选择 **Saki → 打开本机预检与路线图**。想从终端检查，可在仓库根目录执行以下命令。

```powershell
.\Saki.cmd doctor
.\Saki.cmd report
.\Saki.cmd next
```

脚本优先使用本机 UE 自带的 Python。`report` 返回可直接打开的 HTML 路径。若想只读检查自己的工程，或在没有 UE 的机器上验证仓库，见[操作指南](docs/quickstart.md)。

## 如何读结果

**找到描述文件 → 当前环境支持 → 指定帧执行 → 进入目标画面**。首次预检只覆盖第一项。显卡名称、帧率上涨、菜单勾选和外部截图都无法独自证明后面三项。

| 入口 | 现在能做什么 |
| --- | --- |
| [SakiProbe](Lab/Plugins/SakiProbe) | 列出 UE 构建、设备、相关插件文件和部分工程声明 |
| [隔离宿主](Lab) | 在空白工程验证编辑器入口，保留原项目的材质和设置 |
| [验收技能](.agents/skills/verify-saki/SKILL.md) | 用 `$verify-saki` 复跑预检、离线报告和编辑器自检 |
| [实现任务](.scratch/renderer/issues)与[待定问题](.scratch/decisions/map.md) | 了解下一步可以做什么、哪些选择还需要证据 |

## 接入边界

- 引擎内的分区调色、外部 Magpie 参考和 NVIDIA 原生渲染分别验收。外置档位可以帮助确定审美方向。
- 初选 NVIDIA 官方 UE 插件，先核对精确构建。光线重建、帧生成与 DLSS 5 神经渲染各有独立前提。见[兼容性与来源](docs/nvidia.md)。
- 工程不包含用户角色、采集视频、厂商 SDK 或运行库。复现方式和数据边界见[贡献指南](CONTRIBUTING.md)。

项目以同机位的实测结果作为交付依据。形状穿插、缺发和错误的发根归属仍要回到 Groom 处理。
