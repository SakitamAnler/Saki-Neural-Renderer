---
name: saki-verify
description: 独立复验资产清单、六机位、渲染、发束、表情曲线与形态键、呈现记录和拆解影片。在完整仓库中验证制作单、Blender 样件、影片续拍、同帧对照、CPU 防闪、UE 预检与编辑器入口。用于检查目标工程具备哪些线索、区分静态声明和真实 NVIDIA 运行证据，以及复验报告。不会安装驱动或改变目标工程。
---

# 验证 Saki

## 拿到输出先复验

用户说“看起来不对”，先区分交错文件、缺运行证据和视觉缺陷。哈希或帧号不一致先核对本轮目录。只有插件名、配置或截图时把设备状态记为未知。记录一致仍有破绽时打开最早异常帧，与前后各五帧及对照组一起查。不要为了变绿重写原报告。

从本技能目录运行。Python 3.11+ 即可。把 `work/output` 改成对方交付的目录。只有最后一条需要 FFmpeg 或可用的 imageio-ffmpeg。

~~~sh
python -B scripts/verify.py --demo
python -B scripts/verify.py --source work/output --out work/review.json
python -B scripts/verify.py --source work/movie --decode
~~~

第一条自己制造一个损坏字节，确认被拒绝。正式复验只读原件，`--out` 只写新文件。多个报告混放时指定确切的 JSON。输出 `consistent` 仅说明记录内能互相核对。先看 `limits`，再按[交付文件表](features/artifacts.md)做肉眼复验。失败给出最小复现、影响和退回工序。人工审查写明从哪个角度、哪一帧看见什么。

对有参照的交付加 `--against`。对照毛发须指向独立的修前目录。表演移植用原表演目录，核对数据来源与左右眼。UE 超分使用原截图目录。来自单个 Blender 主工程的试拍可用 `--against Study.blend --decode`，只能证明文件版本和视频数据对应，造型要另看。

## 完整仓库的专项复验

下面的项目命令从含 `saki.py` 的[仓库](https://github.com/SakitamAnler/Saki-Neural-Renderer)根目录运行。根据任务只打开相关的[功能地图](features/README.md)。若用户指定现有工程，只读预检使用它的 `.uproject`。编辑器测试始终在自己的 SakiLab 中完成。

## Launch

先运行 `python -B saki.py next`，应列出可推进工作和待核实的问题。Windows 可用 `.\Saki.cmd next` 或 `.\Saki.ps1 next` 使用 UE 自带 Python。若系统限制脚本，诊断和报告命令用 `.\Saki.cmd`，无需更改执行策略。没有常驻服务或登录要求。只看路线可直接打开[离线页](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/Lab/Plugins/SakiProbe/Content/Report/index.html)。

## Doctor

运行 `.\Saki.ps1 doctor --no-gpu`，核对 UE 版本、构建号和目标。如果当前目录无法推断引擎，显式传入可信的 `--engine`，现有工程另加 `--project`。没有 UE 时运行 `python -B saki.py check`，报告离线结果并注明本机与编辑器验证缺失。

## Drive

1. [只读预检](features/doctor.md)核对默认结果和所选目标。
2. [离线报告](features/report.md)验证选择、数据与页面是否一致。
3. 涉及 UE 菜单时运行[编辑器自检](features/editor.md)。若同一 SakiLab 正在使用，改在独立检出中验证。
4. 涉及任务调整时运行[任务读取](features/queue.md)，再从根目录执行 `python -B saki.py check`。
5. 制作单、样件或 SDK 清单按[资产验证](features/production.md)检查。动画与视频对照按[镜头和防闪](features/film.md)检查。

## Evidence

报告实际命令、退出码、目标和关键观察。命令行结果留在本地 `Artifacts`，UE 结果在 `Lab/Saved/Saki` 和 `Lab/Saved/Logs`。用本次返回的路径，核对 HTML、JSON 与日志标识。对现有工程可以比较执行前后配置和文件清单。静态预检只能支持文件线索，`-nullrhi` 不能证明画质。实测判断按[验收协议](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/validation.md)分开报告。

## Cleanup

命令行自行退出。编辑器自检只等待它启动的进程，不能按名称关闭其它编辑器。手动查看完关闭本次打开的报告或独立窗口，检查证据仍存在。不要把原始报告、日志和私人素材加入 Git。

## Helpers

[Windows 快捷入口](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/Saki.cmd) · [PowerShell 包装器](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/Saki.ps1) · [编辑器脚本](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/tools/Smoke-Editor.ps1) · [浏览器脚本](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/tools/check-report.cjs) · [操作与参数](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/quickstart.md)
