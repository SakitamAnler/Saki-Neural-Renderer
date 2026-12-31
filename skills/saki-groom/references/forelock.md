# 从发根追到内侧尖端

遇到分缝下陷、刘海像拧了一圈或眨眼时突然截断，先固定光线、曝光和相机。用一张正面、一张斜侧和一段垂眼到睁眼的原速回放，沿同一撮发束找最早出错的位置。截图里的“左”指画面左边。记下对应的物体名、组号、母线和导向线，再开始返修。

| 现象 | 第一项检查 | 最小改动 |
| --- | --- | --- |
| 头顶分缝发黑 | 关掉外层，检查发根、头皮底色和内层覆盖 | 修一小段弧度，保留已认可的轮廓 |
| 外层变顺，内层仍有断口 | 独显相邻束，顺着里缘看到眉骨和眼睑 | 修内层的过渡区，再看交叠顺序 |
| 眉上只在闭眼时缺一截 | 检查眼皮变形后的表面与发尖，区分掠过画面和穿入几何 | 只给碰到的末几段留间隙，复测睁眼、闭眼和极值 |
| 只在风动、停下或导入后出错 | 对照静态、随骨骼、缓存、实时模拟，查组件和旧缓存 | 修出问题的那一路，重新导出对应缓存并核对运行关卡 |

## 跑一次小修

从安装后的 `saki-groom` 目录运行，使用已经安装 [依赖](../scripts/requirements.txt) 的 Python。两个输出目录都应当是新的。

~~~sh
python -B scripts/groom.py --demo --out work/before
python -B scripts/groom.py --source examples/fringe-retouch.json --out work/after
~~~

对照 [原例](../examples/fringe.json) 与 [返修版](../examples/fringe-retouch.json)。只有第一区的 `retouch` 不同。查看 `work/after/inspection.json` 的 `zones[0].retouch`。本例应改动 12 条母线对应的 60 根细丝和 3 条导向线。发尖单独避让只涉及其中 20 根细丝和 1 条导向线。需要可编辑工程时，两条命令都加 `--blender "本机 Blender 路径"` 并选新的输出目录。

- `sources` 从 0 编号。使用本次生成里保留下来的母线顺序。`copies` 决定每条母线产生的连续细丝数。步长 `guide_stride` 为 4 时，导向来自母线 2、6、10……。原片拆分或剔除短线后要重新核对映射。无记录的外部 Groom 不可按发根距离猜归属。
- `pin_root` 和 `pin_tip` 表示锁定的点数。`span` 的四个采样编号依次为开始、升到全量、开始回落、归零。普通笔触不可越过锁定段。位移 `offset_mm` 以发束制作坐标的毫米数填写，三轴方向先在副本中核实。
- `max_move_mm` 限制所有笔触叠加后的位移。发现折返、超限、导向缺失或修完又碰到代理面时停止。回看弧长变化和侧面轮廓，减弱位移或拉长过渡。
- `tip_clearance` 只在定位到内侧发尖穿面后单独使用。明确选中母线和位移，在末 `pin_tip` 个点渐入。保留至少三个过渡点，其他发尖与所有发根保持固定。示例数据不适用于别的角色。
- 自有生成器可以调用 [propagate](../scripts/retouch.py)，提供同采样数的渲染线、导向线、两份真实母线索引和逐点偏移。参数单位都是毫米。对照未选区、宽度、颜色、UV 和其他分区，另存后重建依赖这一版导向的缓存。

## 把练习拍成一条片子

从安装目录运行以下示例，当前目录应能看到 `saki-groom` 和 `test-movie-gen`。将 Blender 路径和 `work` 改为自己的路径。相同的命令也适用于自己的网格配方。

~~~sh
python -B saki-groom/scripts/groom.py --demo --blender "D:/Blender/blender.exe" --stage --out work/tuft
python -B test-movie-gen/scripts/reveal.py --source work/tuft/Study.blend --hair-pair Cards Strands --guide-collection Guides --title SILK --width 1024 --samples 20 --stack-samples 12 --blender "D:/Blender/blender.exe" --out work/silk
python -B saki-verify/scripts/verify.py --source work/silk --against work/tuft/Study.blend --decode
~~~

打开 `work/silk/index.html` 看展开、归位与内层发尖。120 帧的运镜中插入 116 帧三层展示。发片从用于采样的网格重建并换成蓝灰色检查材质。中间板使用同一批导向曲线，为了在小画面能看清，每组单独着色并放大显示半径。第三层保留发丝的位置、直径和逐点颜色。对照 `inspection.json` 里的物理数量和原始 `Groom.blend`。

试拍场景沿 Z 轴向上，从负 Y 方向拍摄。自带样例的尾镜靠近发尖。外部网格保持整体取景，先在 Blender 检查主轴和分布，必要时另存一份调整摄影机。该场景不带原角色的脸、动作、贴图、骨骼或求解器。需要这些内容时在角色工程副本里绑定和复拍。不要把试拍的蓝色原发片当成用户原有材质。

## 在角色动画上查穿插

用有活动动画、经过授权的 Blender 工程副本。例中的物体名、曲线范围、材质槽和帧号换成自己文件的值。选取 Hair Curves 对象和会随表情变形的 Mesh 对象。在该技能目录执行。

~~~powershell
& $Blender --background "shot.blend" --disable-autoexec --python-exit-code 1 -P scripts/check_contact.py -- --hair "Fringe" --mesh "Face" --slot 2 --curves "80:120,125" --tips 5 --frames 1 96 --out work/contact.json
~~~

`--frames` 含首尾，`--curves` 从零起算且不含区间上限。`--tips` 是末端线段数。省略这两项即检查所有曲线的完整折线。可重复传入 `--slot` 限定从零起算的材质槽，省略时用整个网格。未设场景单位时指定 `--mm-per-unit`。`--margin-mm` 可加安全余量，默认零。采样顺序必须跨帧一致，需有逐点 `radius`。脚本检查点数和偏移，不能自动识别同长度曲线换序。

[check_contact.py](../scripts/check_contact.py) 逐帧读取求值后的曲线与三角面，换算到同一世界空间。用线段中点到表面的距离减去半段长、两端最大半径，得到保守的距离下界。靠近表面的线段再直接测穿面并细分。报告中的 `crossings` 是明确检出的中心线穿面帧。`review` 还包括余量不足、半径贴面和无法排除的段。存在复核项会先写报告再返回非零退出码。按 `first_crossing` 或 `closest` 的曲线号、段号回查。

这是整数帧上采样折线与指定表面的检查。整根位于封闭网格内部、样条段间弯曲、快门子帧、UE 插值及模拟需要另外核查。对照原速视频，先看穿插最明显的帧及两侧，再看侧逆光和原尺寸近眼。单次导入成功不能代替动态验证。

## 在自己的机器上重做一次局部返修

从技能目录运行。可以复用已有 Python，缺少依赖时在隔离环境安装 `python -m pip install -r scripts/requirements.txt`。

~~~sh
python -B scripts/groom.py --demo --out work/base
python -B scripts/groom.py --source examples/fringe-retouch.json --compare work/base --out work/local
~~~

打开 `work/local/index.html`，切到 Fringe_Left，按“定位最大改动”。沿侧面查看旧线与新线的相对位置，再看俯视图。切回另两组，确认它们不受影响。网页为了响应速度只绘制抽样，并保留位移最大的曲线。精确数值来自 `groom.payload`。

这份练习有 960 根渲染发丝、48 条导向，左侧局部修改了 60 根发丝和 3 条导向，峰值约 0.444 mm。中、右两组没有移动，根部最大偏移为 0。数字只对应当前练习，不能当作真实人物的返修目标。

- 不能比较时，先从相同母线、种子、顺序、采样和密度重出基线。检查 `baseline_sha256`。不同版本不能强行按距离配对，尤其在交叉发束处。
- 旧发束仅用作参照。修改后在 `inspection.json` 找 `compared_with` 与各组 `comparison`。`index` 从零起算，`peak_mm` 是整条曲线的最大改动，不代表发根位移。
- 如果已安装 `$saki-verify`，传 `--source work/local --against work/base` 用另一条读取路径重新核对两个二进制。然后在实际镜头中测内侧发尖与眨眼。锁根不等于发尖一定安全，导入成功也不代表实时碰撞已经验证。
