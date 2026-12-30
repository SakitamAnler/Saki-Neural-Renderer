# 实现任务分流

| Status | 含义 |
| --- | --- |
| `needs-triage` | 目标、成本或范围尚未归类 |
| `needs-info` | 缺少复现条件或外部信息 |
| `ready-for-agent` | 条件明确，解除依赖后可以着手 |
| `ready-for-human` | 需要操作者的判断或权限 |
| `wontfix` | 不推进，保留理由，不算完成 |

`done` 是本地的关闭状态。所有验收项完成、证据可复验后才能关闭。决策文件使用[另一套状态](issue-tracker.md)。
