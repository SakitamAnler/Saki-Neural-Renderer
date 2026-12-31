# 制作单和资产

## 从用户手上的文件开始

没有 UE 时用 Python 3.11+。先运行 `python -B saki.py plan --kind prop --delivery still --effect optix`。检查步骤里有相机与材料，没有角色骨架、Groom 或 UE 运行依赖。另选角色电影与场景实时路线，比对真正不同的步骤。

按[制作单](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/workflow.md)在新建的练习单中测试一份交接文件。审看后登记，改动副本再看状态。检查下游是否要求复核，其他独立步骤不得无故清零。只改自己的副本。

## 几何与画面

1. 运行[原创样件](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/sample.md)的 CPU 版本。重开 `camera.blend`，按标签确认机身、镜片、刻字和拨盘能分别选择。
2. 对副本运行 `inspect`。[独显、移开和多机位检查](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/modeling.md)至少复查一次仅看部件和一次移开部件。核对原件指纹。没有私有角色时勿把相机验证写成角色制作成功。
3. 在有条件的 NVIDIA 机器上再执行 OptiX。逐段看 `raw`、`filtered` 与 `beauty` 的日志、设备和采样。用 [check-review.cjs](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/tools/check-review.cjs) 检查实际 `index.html`。同时看缩小图和原图的差异。
4. 已有 SDK 压缩包时用 `sdk --source 文件.zip`，核对头文件和开发、生产两套目录。未执行插件时结论止于目录线索。

## 发束返工

从 [局部返修练习](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/skills/saki-groom/references/forelock.md) 生成两份工程。对固定发根、普通发尖、明确避让的发尖和未选区分别核对坐标，同一母线的细丝与导向线须同步。确认生成、重开、Alembic 回读、UE 导入和实际演出各自的证据。用动画副本和相同参数运行穿插检查，先查已知穿面的帧，再查修后整段。检查范围不包含的部位标成未测。

## 验证边界

脚本只检查能从文件确认的内容。镜头表现、贴图遮挡、交接误差、模拟和许可分别列项。不要把设备名称、渲染完成或菜单出现当作客户验收。
