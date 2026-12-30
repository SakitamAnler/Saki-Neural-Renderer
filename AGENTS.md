# Saki Neural Renderer

从 [README](README.md) 和 [接班入口](docs/handoff.md) 开始。用 `python saki.py next` 查看可推进的任务，用 `python saki.py check` 验证离线行为。作品制作按 [saki](.agents/skills/saki/SKILL.md) 选择入口。涉及 NVIDIA 时读 [saki-nvidia](.agents/skills/saki-nvidia/SKILL.md)，真机复验使用 [verify-saki](.agents/skills/verify-saki/SKILL.md)。

## Agent skills

### Issue tracker

[本地 Markdown 工作方式](docs/agents/issue-tracker.md)。实现任务和待决问题分开，未授权时不代发外部议题。

### Triage labels

[分流与关闭](docs/agents/triage-labels.md)。只从已满足前置条件的任务中选取下一步。

### Domain docs

[领域文档](docs/agents/domain.md) · [术语](GLOSSARY.md) · [架构决策](docs/adr) · [手动技能入口](docs/skills.md)。

只读检查可以指向目标工程。运行实验使用隔离宿主。硬件运行的判断依据见[验收协议](docs/validation.md)。
