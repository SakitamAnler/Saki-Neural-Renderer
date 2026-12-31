<p align="right">
  <a href="docs/reply.md">《回信》镜头拆解</a>　·　<a href="README.en.md" lang="en">English</a>
</p>

<h1 align="center">
  <a href="docs/reply.md"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/saki/layers-still.webp">
    <img src="assets/saki/layers.webp" width="100%" alt="NEURALRENDERER · 《回信》。从雪山片名到绯雪的发片、导向线和发丝，再看肤质、雪光、UE 的 DLSS 超分和 Blender 暖光特写。">
  </picture></a>
</h1>

[**NEURALRENDERER**](https://github.com/SakitamAnler/Saki-Neural-Renderer)　从三维建模到动画成片。用 Blender 制作角色与场景，在 Unreal Engine 里重演同一个镜头。

## 快速安装

装好 Git 和 [Node.js 22.20+](https://github.com/vercel-labs/skills#quick-start)，在项目目录打开终端，运行下面的命令。

~~~sh
npx skills add SakitamAnler/Saki-Neural-Renderer -a codex --skill "*" -y
~~~

在同一项目新开 Codex 会话，附上素材，输入技能名和你的要求。想先看演示，输入 `$test-movie-gen 用自带风铃试拍`。想检查[整套安装](docs/skills.md#希望直接检查整套安装)，可以这样说。

> $saki 用装好的六个技能试拍一遍。把相机和三束刘海分别拍成短片，展开时给我看真实导向，最后打开审片页。

- [**`$saki`**](#saki)　制作角色、道具与场景，安排材质、绑定、布光和拍摄。
- [**`$saki-groom`**](#saki-groom)　把发片做成分组毛发，修刘海穿插和耳后露底。
- [**`$saki-performance`**](#saki-performance)　让视线、表情和镜头一起讲故事，测试 MetaHuman Animator。
- [**`$saki-nvidia`**](#saki-nvidia)　实测路径追踪、超分和帧生成，核对每项效果的开关。
- [**`$saki-verify`**](#saki-verify)　从交付文件和原件复核发束、表演、运行证据与成片。
- [**`$test-movie-gen`**](#test-movie-gen)　做首页这样的分层短片，导出无声主片、动图和逐帧审片页。

<details>
<summary>只安装一个技能</summary>

把末尾的技能名换成上面任意一个，去掉 `$`。

~~~sh
npx skills add SakitamAnler/Saki-Neural-Renderer -a codex --skill saki-groom
~~~

</details>

<details>
<summary>第一次使用要准备什么</summary>

六个技能都有[独立入口和依赖说明](docs/skills.md)。建模和渲染使用本机软件。想运行完整的制作工具，先下载仓库。有 Python 3.11+ 即可试跑下列命令。

~~~sh
git clone https://github.com/SakitamAnler/Saki-Neural-Renderer.git
cd Saki-Neural-Renderer
python -B tools/try_skills.py --out Artifacts/first
python -B saki.py check
~~~

- [环境配置](docs/quickstart.md) · Windows 装有 UE 5.9 时，双击 [Saki.cmd](Saki.cmd) 打开本地制作页。
- [相机样件](docs/sample.md) · 用 Blender 和 CPU 也能试做。示例可从代码重建。
- [分区发束](docs/saki-groom.md) · 练习使用自带的示例网格。绯雪仅展示精选画面，模型、贴图、毛发缓存和厂商运行库不随仓库分发。

</details>

## Saki

<p align="center">
  <a href="docs/workflow.md"><img src="assets/saki/valley.webp" width="740" alt="从绯雪肩后望向飘雪的山谷，檐铃和远处的塔出现在同一条视线上。"></a>
</p>

从一张设定图、一份模型或一段没做完的镜头开始。先确定观众要看清什么，再决定哪里需要细做。

~~~text
$saki 我有一个角色模型，想拍一段雪夜等信的戏。
先拍她看向山谷，再让远处的塔窗一盏盏亮起来。
把场景搬进 UE，给我看能实时播放的版本。
~~~

<p align="center">
  <a href="docs/workflow.md">制作教程</a> · <a href="docs/modeling.md">建模</a> · <a href="docs/lighting.md">电影布光</a> · <a href="docs/reply.md">镜头拆解</a> · <a href="skills/saki/">源码</a>
</p>

## Saki Groom

<p align="center">
  <a href="docs/saki-groom.md"><img src="assets/saki-groom/front.webp" width="740" alt="绯雪正面头像，同一机位与灯光。左侧原发片，右侧分六组制作的 Groom 毛发。"></a>
</p>

**左边是原发片，右边是 Groom。** 看刘海怎样分束，光怎样沿着发丝落到鬓角。没有角色模型也可以用三束刘海试做。

~~~text
$saki-groom 保留原发型，把刘海和马尾分开做。
先给我看正面头像对照。转头时别让发梢穿过眉骨。
导入 UE 后再查一遍，确认没有多出一层头发。
~~~

<p align="center">
  <a href="docs/saki-groom.md">制作教程</a> · <a href="assets/saki-groom/front.webp">放大对比</a> · <a href="skills/saki-groom/examples/fringe.json">试做刘海</a> · <a href="skills/saki-groom/">源码</a>
</p>

## Saki Performance

<p align="center">
  <a href="docs/reply.md"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/saki-performance/chime-still.webp">
    <img src="assets/saki-performance/chime.webp" width="740" alt="从风铃的红穗拉焦到绯雪的眼睛，她抬眼看向远方。">
  </picture></a>
</p>

《回信》用了六个镜头。檐铃引出视线，塔灯给出答案。正片保留手工表演，MetaHuman Animator 单独做音频与单目画面测试。

~~~text
$saki-performance 让她先听见铃响，再抬眼找声音的方向。
等她认出远处的信号，嘴角才有一点变化。
先看这段无声表演能不能讲清楚。
~~~

<p align="center">
  <a href="docs/reply.md">六镜头拆解</a> · <a href="docs/reply.md#第-226-帧">同帧对照</a> · <a href="skills/saki-performance/references/curves.md">绑定表情</a> · <a href="skills/saki-performance/">源码</a>
</p>

## Saki NVIDIA

<p align="center">
  <a href="assets/saki-nvidia/cycles-226.webp"><img src="assets/saki-nvidia/cycles-226.webp" width="49%" alt="左图，第 226 帧，Blender Cycles 使用 OptiX。"></a>
  <a href="assets/saki-nvidia/ue-226.webp"><img src="assets/saki-nvidia/ue-226.webp" width="49%" alt="右图，第 226 帧，Unreal Engine 5.9 使用 DLSS 超分。"></a>
</p>

**左图 Blender Cycles，右图 Unreal Engine 5.9。** 点图放大，比较眼睛里的反射、发梢透光和背景散景。另一次实时测试记录到 DLSS 超分和 2 倍帧生成。DLSS 5 神经渲染仍待验证。

~~~text
$saki-nvidia 固定镜头，依次测试原生、超分和两倍帧生成。
告诉我哪些功能真正跑起来了，哪些只是在设置里打开了。
~~~

<p align="center">
  <a href="docs/nvidia.md">接入教程</a> · <a href="skills/saki-nvidia/references/present.md">帧生成实测</a> · <a href="docs/reply.md">DLSS 5 测试计划</a> · <a href="skills/saki-nvidia/">源码</a>
</p>

## Saki Verify

<p align="center">
  <a href="docs/film.md"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/camera.png">
    <img src="docs/media/focus.webp" width="670" alt="用仓库自带的相机样件复拍，检查取景窗、镜圈刻字和反光。">
  </picture></a>
</p>

用自带的 R/01 相机复拍四秒动画。拿到自己的片子，也可以定位到某一帧，检查小字、反光或细发有没有闪动。

~~~text
$saki-verify 我有原片和优化版。先把相同镜头对齐，
指出从哪一帧开始出现闪烁，再给我看前后对照。
~~~

<p align="center">
  <a href="skills/saki-verify/features/artifacts.md">复验手册</a> · <a href="docs/verification.md">实测记录</a> · <a href="docs/compare.md">同帧对照</a> · <a href="docs/temporal.md">防闪测试</a> · <a href="skills/saki-verify/">源码</a>
</p>

## Test Movie Gen

<p align="center">
  <a href="skills/test-movie-gen/references/production.md"><picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/test-movie-gen/windbell-still.webp">
    <img src="assets/test-movie-gen/windbell.webp" width="740" alt="风铃从白模、穗丝、金色纹样到雪光与景深，三层展开后合回同一个机位。">
  </picture></a>
</p>

用一枚风铃试做首页的分层短片。先看形体，再拆开穗丝，最后让灯光和焦点接上来。可以换成自己的 Blender 工程或两组逐帧图。

~~~text
$test-movie-gen 用自带的风铃做一支无声演示片，片名用 WINDBELL。
分层时慢一点，让我看清结构。合回原位后再亮灯。
交一份能逐帧看的主片和一张能在首页循环的动图。
~~~

<p align="center">
  <a href="skills/test-movie-gen/references/production.md">制作教程</a> · <a href="skills/test-movie-gen/examples/reply.json">首页时间表</a> · <a href="docs/shot-language.md">怎么描述镜头</a> · <a href="skills/test-movie-gen/">源码</a>
</p>

---

[技能联动](docs/skills.md) · [项目架构](docs/architecture.md) · [开发路线](ROADMAP.md) · [参与贡献](CONTRIBUTING.md) · [回到安装](#快速安装)
