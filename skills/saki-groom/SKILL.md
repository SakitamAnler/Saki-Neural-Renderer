---
name: saki-groom
description: 从有根尖权重的发片或手绘母线生成分区毛发。用于 Blender Hair Curves、Alembic、UE Groom 导入，返修刘海穿插、耳后露底、发顶接缝和动画里多出的碎发，逐帧核对内层发尖与眼皮。
---

# 从发片到镜头里的毛发

先确定素材、允许改动的分区和最终镜头。保留原版。把脸、眼球、睫毛、发饰、原发片、渲染毛发、导向线和额外造型曲线分开看。能拿到原模型就从原模型做同机位基线。对比图原模放左，毛发放右，保持脸、姿势、灯光和曝光不变。

## 先找到差异从哪一层出现

- 只有截图时指出位置，要求拿到目标工程才能判断对象来源。只有一个异常时先关闭相应层做一次对照，不要全头重算。
- 在源文件、导出数据、引擎关卡和运行视口分别清点毛发。用 [audit_layers.py](scripts/audit_layers.py) 查 Blender 独立曲线与 UE 附属网格。记录导入前后的对象、标签、渲染线、导向线和点数。多出来的几何可能在 Groom 之外。
- 区分发束造型、静态穿插与模拟不稳定。依次回放静态、只转头、开风和急停。若静态也有黑斑，先查贴图、发根覆盖和底网格。风动时才露底，回查碰撞与根部约束。

## 先让修前和修后可以比较

“头顶空”可能是分缝露底、导向成团或绑定滑动。把原发片、内层底发、外层和模拟引导逐层开关。原位就有洞查覆盖，停住后只有光斑查法线和材质，转头才离开头皮再查绑定。主轮廓已经被认可时，留一张正面和未参与调整的侧逆光机位。先比较同一帧的发根，再沿内侧看发尖。

## 制作一束，再扩到全头

仅安装本技能时从当前技能目录运行。依赖在 [requirements.txt](scripts/requirements.txt)。核对数量只用 Python 标准库。生成时用已装 NumPy 和 SciPy 的 Python，不改宿主自带环境。

~~~sh
python -B scripts/groom.py --case
python -B scripts/groom.py --demo --out work/fringe-01
python -B scripts/groom.py --source examples/fringe-retouch.json --compare work/fringe-01 --out work/fringe-02
~~~

打开 `work/fringe-02/index.html`。按“定位最大改动”查看内层，开关导向，沿正、侧、俯视去看。`inspection.json` 记录全量曲线，网页只画抽样。参照需要同一份未返修母线、密度和种子。锁根偏移大于 0.001 mm 会拒绝比较，先查版本和根序。练习预期见[局部检查](references/forelock.md)。如需其他软件，先分开验证生成、导出、导入与实际运动。

1. 按发根、轮廓和运动拆分。把不连通的发片分开。先选贴眉或掠过耳缘的小束。检查顶点组是否从发根向发尖单调增长。用 [Blender 桥](scripts/blender_io.py) 导出原网格、活动 UV 和根尖权重。手绘母线也可直接输入。
2. 复制[三束刘海练习](examples/fringe.json)。每区选用 `mesh`、`guides_mm` 或 `example_lock` 之一。实作前替换练习用的代理碰撞体。检查单位和正向。`width_mm` 是直径，进入 Blender 后半径取一半。
3. 截面用于组织同一束里的母线。先检查分叉、根尖方向和收束，再复制细丝。第一次扫母线，第二次扫新增细丝。若固定根段穿入，修根或代理面。在结果里核对 `short_dropped` 和 `remaining_hits`。没有代理体时只能说未测。
4. 用 `--blender` 生成并重开工程。用 `--writer` 生成与回读 Alembic，配合 `--ue-cmd` 在临时空工程检查组数、导向与点数。仅导入通过时继续实际灯光、材质与运动测试。
5. 正面观察刘海、瞳孔和分缝。背面与侧逆光查发顶、耳缘、后颈和马尾。旋转时检查发饰与皮肤，停下后检查回弹。看原尺寸动态与逐帧结果，确保额外造型没有随另一条导出路径回来。

## 直接交给成片技能

当输入各组都有原发片（`example_lock` 或 `mesh`），生成时加 `--blender "程序路径" --stage`。保留 `Groom.blend` 作数值检查，另外交付可编辑的 `Study.blend`。它在同一坐标里放好原发片、导向与渲染发丝，加上灯光和 120 帧镜头。

把 `Study.blend` 交给 `$test-movie-gen`，要求用 `--hair-pair Cards Strands --guide-collection Guides`。核对中间层真的是曲线。导向线只在试拍副本里加粗。摄影样件展示静态造型，绑定和动态避让另测。没有网格时保留母线制作结果，不编造原发片。参见[两步试拍](references/forelock.md#把练习拍成一条片子)。

## 对方认可大形，只改一撮时

按[从发根追到内侧尖端](references/forelock.md)操作。先固定母线编号和原来满意的部分。顺着下陷处向下检查内层、眉弓、眼皮和发尖。保留分缝、瞳孔遮挡和尖端的长短关系，外层已顺就不改外层。使用 [局部返修练习](examples/fringe-retouch.json) 核对导向同步、未选区和锁点。

用 [check_contact.py](scripts/check_contact.py) 对修前、修后副本检查同一段真实变形，复核最危险的帧。只有确认发尖穿面才为对应母线单独指定 `tip_clearance`。重导后检查缓存、根部和旧对象，并重开引擎播放。报告限定到实际测过的对象、选区和帧段。

## 交付

写清软件版本、输入、修改范围、绑定方式、复跑命令和失败项。交同机位图、可编辑副本、检查报告和实际引擎回放。明确哪些是位置缓存，哪些做过实时物理测试。角色模型、贴图和缓存只留在授权位置。

[绯雪分区记录](examples/feixue.json) · [生产步骤与排错](https://github.com/SakitamAnler/Saki-Neural-Renderer/blob/main/docs/saki-groom.md)
