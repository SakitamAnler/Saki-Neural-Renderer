# R/01 · 拍一张能复查的产品照

这台虚构相机从 [Blender 建模脚本](../skills/saki/scripts/blender/rangefinder.py)重新构建。机身、玻璃、滚花、刻度、按键、漆面和影棚都可以打开检查。测试不需要用户角色、外部贴图或模型下载。

![R/01，青绿色漆面、金属镜筒和镀膜玻璃](media/camera.png)

## 一次跑完

在根目录使用 Python 3.11+。示例验证环境为 Blender 5.3.1。程序优先读 `--blender`，其次读 `SAKI_BLENDER`，再查本机安装记录与 PATH。安装在其它位置时指定可信的 Blender 程序。

```powershell
python -B saki.py sample --device optix --width 1600 --samples 12 --final-samples 320 --open
```

仅需 CPU 试跑时，选择 `--device cpu --width 640 --samples 4 --final-samples 24`。OptiX 失败时会给出错误和日志位置。CPU 结果单独保存，使用 OpenImageDenoise。

打开本次返回的 `Artifacts/sample-…/index.html`。先用鼠标拖动分界线，或用 Tab 选中分界线后按方向键，再看原尺寸。文件夹内的内容可以单独打开。

| 文件 | 怎样看 |
| --- | --- |
| `camera.blend`、`asset.json` | 看可编辑模型和活动视图层的几何检查。工程保留建模设置，渲染时另设设备与采样 |
| `clay.png` | 用统一材质看体块、接缝、落地阴影。玻璃也被覆盖 |
| `raw.png`、`filtered.png` | 输入采样、机位、种子相同，只改变降噪。先看机身暗部，再看白字和镜片边缘 |
| `beauty.png` | 独立的高采样成图，含降噪。不能把采样增加带来的改善全算给降噪器 |
| `render.json`、`shot.log` | 对应帧、设备、分辨率、采样、降噪类型、计时与文件摘要。日志仅供本机检查 |
| `SM_SakiCamera.fbx` 和旁边的 JSON | [UE 临时交接检查](delivery.md)。合并后的高密度预览网格，材质槽保留，着色网络需重建 |

本页成图的低采样实验中，暗部颗粒降低，细字仍可能变软。优先以小字是否能读清、金属高光是否连贯判断。重复运行可复现构图与参数，不承诺不同 GPU、驱动或 Blender 构建逐像素相同。

## 换成自己的镜头

```powershell
python -B saki.py render --source "D:\Art\夜景副本.blend" --device optix --width 1920 --samples 16 --final-samples 256 --open
```

用受信任、已保存、有活动相机的工程，启用一个完整视图层，关闭材质覆盖、局部渲染与多视图。使用保存时的帧，保留画布比例。宽度为 128 至 4096 像素，高度不超过 8192，总像素不超过 16,777,216。对照和成图分别使用固定采样，后者必须更高。

`render` 只处理现有镜头，不生成样件、白模或 FBX。单独的后台进程禁用脚本自动执行、序列编辑器和合成器，输出 RGB 8 位 PNG。依赖驱动脚本、动态缓存或复杂合成的场景应先在受信任副本中准备好，并用原生工程交付线性图层或成片。运行前后检查源文件摘要，外链资源另行核对。

遇到错误先读目录内对应的 `.log`。诊断日志格式随 Blender 版本变化，缺少设备或实际采样字段时结果保持未确认。切勿仅凭一张看起来干净的图确认光追或降噪。
