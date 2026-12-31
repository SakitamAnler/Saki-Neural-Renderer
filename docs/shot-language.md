# 从一句反馈到一组能比较的镜头

“像开了 DLSS，画面再有电影感一点。”这句话可以指三件不同的事。先把原片停在观众指出的那一帧。

| 现象 | 优先检查 | 第一个对照 |
| --- | --- | --- |
| 停住时仍没看懂人物在看谁，眼里没有光 | 视线匹配与焦点 | 关掉风雪，先放人物、风铃、反应三镜 |
| 静帧舒服，转头才露黑边，停住会恢复 | 遮挡解除与时间重建 | 同一动作，关物理一遍，再关重建一遍 |
| 单个镜头自然，发片交接或片尾突然顿一下 | 速度连续性 | 逐帧看眼角位置、分层距离、运动速度和曝光 |

本片的重点是第三项。反馈集中在从原模换到 Groom，以及 UE 到暖光特写的交界。先给画面找相同的锚点，再调整运动速度。用另一个渲染器重拍全部镜头，会把最需要保留的对照也换掉。

## 最影响成片的十二个词

顺序按本片的返工成本排列。点击术语能看到使用它的实际系统或范例。

| 用户的说法 | 术语和含义 | 可以直接让助手做什么 |
| --- | --- | --- |
| “这个转场卡一下” | [速度连续性](https://developer.apple.com/videos/play/wwdc2023/10158/)让运动换目标时接着原来的速度走。 | `$test-movie-gen` 画出三张分层的位移曲线，把反向前的停顿和归位瞬间分别放慢看。 |
| “角色在发呆” | [视线匹配](https://filmglossary.ccnmtl.columbia.edu/term/eye-line-match/)通过看向画外的人与下个镜头的目标建立联系。 | `$saki-performance` 先让我看到她在看风铃，再切到她认出来的反应。 |
| “我想要镜头光圈的感觉” | [手动对焦距离](https://dev.epicgames.com/documentation/en-us/unreal-engine/cinematic-cameras-in-unreal-engine)决定哪一段距离最清晰，UE 电影机用厘米。 | `$saki` 记录离镜头较近的眼睛到相机的距离，在 UE 同帧验证后再改光圈。 |
| “头发跟着头走却浮起来了” | [Groom Binding Asset](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-bindings-for-grooms-in-unreal-engine)把毛发连接到有蒙皮的目标网格。 | `$saki-groom` 关掉风，核对根部对应的表面，比较原位、转头和回程。 |
| “内层一撮扭来扭去” | [Guide Influence](https://dev.epicgames.com/documentation/en-us/unreal-engine/groom-asset-editor-user-guide-in-unreal-engine)显示哪些渲染发丝跟随同一束模拟引导。 | `$saki-groom` 隔离那束引导，看是否带动了另一侧的发丝。 |
| “耳后有脏点” | [Root UV](https://dev.epicgames.com/documentation/en-us/unreal-engine/groom-asset-editor-user-guide-in-unreal-engine)指每根发丝在根部取得的 UV 坐标。 | `$saki-groom` 同角度切到纯色材质和 Root UV 视图，区分采样错误和底层漏空。 |
| “一转头边上就花” | [Disocclusion](https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-super-resolution-in-unreal-engine)指先前被挡住的表面刚露出来，缺少可用的历史信息。 | `$saki-nvidia` 对照原生与重建，记录第一次露出的帧和后续五帧。 |
| “新画面细节更多了” | [DLSS Super Resolution](https://developer.nvidia.com/rtx/dlss)从较低的渲染分辨率重建目标画面。 | `$saki-nvidia` 交出该段实际输入和输出尺寸，并把原始截图与会话对上。 |
| “帧数也应该更高” | [Multi Frame Generation](https://developer.nvidia.com/rtx/dlss)在渲染帧之外生成额外的呈现帧。 | `$saki-nvidia` 分别报应用帧和呈现计数，注明前台状态，别用导出视频的帧率作证明。 |
| “我想接 MetaHuman” | [MetaHuman Performance Asset](https://dev.epicgames.com/documentation/en-us/metahuman/metahuman-performance-asset)用音频或影像等输入求解表演。 | `$saki-performance` 先验样例，再把自己的输入和目标形态键逐项对应，保留手工轨。 |
| “优雅一点，别弹回来” | [临界阻尼](https://developer.apple.com/videos/play/wwdc2023/10158/)让从静止出发的理想弹簧快速靠近目标而不振荡。 | `$test-movie-gen` 只给分层倾转一点回弹，检查亮度和轮廓有没有反向跳动。 |
| “我拖到这里却不是那一帧” | [mediaTime](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback)是浏览器交给本次视频帧的媒体时间。 | `$saki-verify` 用实际呈现时间对拍帧号，再从解码文件复核，不要拿电脑时钟猜。 |

## 可以借用的三种经验

- **交互设计。** 从 Apple 的[弹簧动画](https://developer.apple.com/videos/play/wwdc2023/10158/)借用速度连续性。界面可以等用户下一次操作，影片必须在指定帧落位，所以末端要检查残速和首尾接缝。需要减少动效的观众有[静态替代](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion)。
- **电影剪辑。** 视线匹配能在两个机位间维持方向。做技术对照时，正反打会改变材质反射角。第二遍需回到同机位、同姿态、同曝光。
- **实时图形调试。** 分层查看 Guide Influence 和遮挡解除能找到毛发的第一处异常。它们不能判断演员该不该眨眼，这要回到人物动机和镜头节拍。

最容易漏掉的是时间基准。30 fps 求解的第 30 帧、24 fps 工程的第 30 帧和加入分层演示后的输出第 30 帧，代表三个不同的时刻。保存原始时间、场景帧号和输出帧号。不要把页面进度条上的数值直接当作引擎帧号。

## 可以复制给助手的一段话

> 从认可的暖光近景往回设计。把发片、引导和发丝在同一姿态拆开，保持轮廓归位和速度连续。眼睛先看向铃铛，合焦后再给反应。最后两镜先接光再接细节，片尾用风铃的运动回到开头。保留原生画面，分开说明实际运行的 SR 和未验证的 FG。交 2560 × 1080、24 fps 无声主片、网页动图、静帧和能查到原始帧的审片页。最后让另一个人只靠副本独立复验。

[返回六个技能](skills.md) · [按本片时间表制作](../skills/test-movie-gen/references/production.md)
