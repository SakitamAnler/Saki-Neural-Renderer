# 工程设计

**美术只选一个效果。** Saki 应该先告诉作者这次能测什么。缺插件、渲染回退、模拟顺序不同，分别给出原因。只有两边都记录完整才进入正式对照。

## 现有代码

```text
Lab/
  SakiLab.uproject               独立 UE 5.9 空白工程
  Config/DefaultEngine.ini       入口地图、图形接口和本地脚本设置
  Plugins/SakiProbe/
    SakiProbe.uplugin            只在编辑器启用的诊断入口
    Content/Python/
      init_unreal.py             注册菜单
      saki_probe/
        editor.py                编辑器路径、菜单和报告打开动作
        inventory.py             有限范围的本地文件读取和可选设备清单
        policy.py                从事实得出静态预检结论
        report.py                同一次记录导出 JSON 和离线网页
    Content/Report/index.html     空数据时显示规划，带记录时显示检查结果
saki.py                          命令行入口
Saki.ps1                         Windows Python 定位
tools/                           编辑器、网页验收和本地任务读取
tests/                           公开接口与仓库完整性检查
.agents/skills/verify-saki/       本项目的验证手册
.scratch/                        受版本管理的规格、任务和决策问题
```

```mermaid
flowchart LR
  Menu["UE 的 Saki 菜单"] --> Inspect["读取本机声明"]
  CLI["终端"] --> Inspect
  Inspect --> Assess["预检判定"]
  Assess --> Print["终端或 JSON"]
  Assess --> Report["本地报告"]
  Report --> View["离线回看建议"]
```

`inspect_files(engine, project)` 读取已知的插件描述文件、构建和项目声明。`preflight(snapshot, target, focus)` 是两个入口的共同判定点。`write_report(result, directory)` 生成同一时刻的 JSON 与 HTML。页面切换验证项只读快照，不会向 UE 发送指令。

设备清单是机器级信息。读取器没有解析 UE 的全部配置合并、设备配置、命令行或运行时覆盖。工程声明和实际 GPU、RHI、功能模式分开记录。发现指向其它目录的链接时保持有限扫描，报告会提示范围。

## 下一阶段的接口约定

以下是设计，尚未实现。直到存在真实用例，再为对应功能创建 C++ 模块。

```text
Preflight(effect, shot, target) -> Plan | Blocked(reason, nextStep)
Compare(plan) -> Review(pair, observations) | Incomplete(reason, restore)
```

1. **预检**收集本次宿主的事实。计划包含唯一待比变量、必需证据、镜头和恢复范围。不能满足条件时直接返回原因。
2. **采集**重新核对计划与当前宿主。拍摄前保存现场，按相同起点和预热时间分别回放。两边都写实际参数，保留动作时间与视图标识。
3. **判定**检查两边是否可比、目标路径是否执行、输出到了哪里。发现错帧或静默回退只产生故障记录。取消和失败也要恢复原设置并核对。
4. **回看**用一个播放头驱动两侧。按住空格回看基线，松开看候选。放大、移动和逐帧都共享坐标。不可比时显示原因，禁用排名。

| 后续职责 | 放置位置 | 应由它拥有的事实 |
| --- | --- | --- |
| 采集与判定 | `SakiCompare` 运行时模块 | 镜头、允许变化、采集顺序、恢复和证据归属 |
| 编辑器操作 | `SakiEditor` 编辑器模块 | 当前选择、回看缩放和交互，不保存厂商功能真假 |
| 角色分区 | `SakiLook` 渲染模块 | 覆盖率、目标通道、颜色空间与渲染顺序 |
| 官方接入 | 可选的 `SakiNvidia` 适配模块 | 具体版本的能力调用、失败码与逐帧观测 |

UE Python 仅用于编辑器协作和离线预检。打包程序不能依赖它驱动渲染。下一阶段先让 C++ 采集原生帧，Python 消费落盘记录。运行时逻辑不在两种语言各写一遍。版本差异留在已验证的适配边界。仅有一个接入方时保持直接调用，避免提前维护通用插件框架。

## 采集协议草案

采集记录与现有 `saki.preflight/1` 分开。记录至少使用一组本地唯一标识将 `run → target → view → source frame → output` 串起来。帧生成还要关联实际呈现序列，不能用显示端帧号反推引擎帧号。

| 记录 | 产生位置 | 必须能回答 |
| --- | --- | --- |
| 实验计划 | 操作入口 | 比的是哪一个变化，哪些输入可以变 |
| 宿主快照 | 引擎与设备查询 | 用哪个版本、图形接口、目标、设备、插件 |
| 采集条件 | 控场时回读 | 相机、尺寸、曝光、预热、模拟是否一致 |
| 运行证据 | 官方接口、帧捕获与输出跟踪 | 哪一项功能处理了哪个视图的哪一帧 |
| 呈现证据 | 具体输出目标 | 结果进了视口、显示队列，还是已被实际显示 |
| 结论 | 规则判定 | 是否可比、支持何种结论、哪些项仍未知 |
| 恢复 | 宿主回读 | 起始值、恢复值、失败字段及人工恢复方式 |

每次尝试独立存入本地 `Saved` 或 `Artifacts`。失败不能复用上次输出。参考[验收方法](validation.md)与[设计取舍](adr/0001-host.md)。
