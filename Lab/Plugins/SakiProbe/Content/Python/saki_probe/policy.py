"""Only static evidence is accepted here. Runtime assertions have no input path."""

from datetime import datetime, timezone

# key, label, possible descriptor names, comparison protocol, primary region, next step
ROUTES = (
    ("native", "原生复拍", (), "相同设置复拍两次，检查相机、预热和物体运动能否重现。", "薄边、投影和高光", "在隔离工程里录两次原生镜头，先检查两次的自然误差。"),
    ("look", "材质分区调色", (), "锁定光照与原生渲染，逐区查看底色、透明层、金属和背景。", "相邻材质与透明交界", "先做分区预览，确认遮罩不污染邻区和背景。"),
    ("dlaa", "DLAA", ("DLSS",), "同尺寸输入与输出，用原生抗锯齿作基线。保持锐化、曝光和取景一致。", "斜边、刻度和半透明轮廓", "先验证原生尺寸，再读取当前视图的 DLAA 执行信号。"),
    ("sr", "DLSS Super Resolution", ("DLSS",), "用相同输入和输出尺寸对照引擎升频。先固定画质档，再比较可用预设。", "细线、纹理与出遮挡区域", "锁定输入尺寸并核对运动矢量、深度、抖动和视图标识。"),
    ("rr", "Ray Reconstruction", ("DLSS", "DLSSRR"), "在相同光追路径下对比降噪组合，记录输入信号与实际生效的重建路径。", "粗糙表面与镜面反射", "确认可取得降噪前信号与表面属性，检查重建路径是否替换成功。"),
    ("fg", "Frame Generation + Reflex", ("StreamlineDLSSG", "DLSSG"), "在独立窗口或打包程序回放同一段运动，记录渲染帧、生成帧、呈现间隔与延迟。", "高速运动、相机平移和 UI", "验证独立呈现链，保持两边 Reflex 一致，再检查生成帧是否提交。"),
    ("nr", "DLSS 5 Neural Rendering", ("DLSSNR",), "单独核对开发权限、SDK、适配版本与执行证据。外置画面不能替代引擎内部验证。", "几何和材质的跨帧一致性", "取得可用 SDK 和相应许可后，再定义执行与呈现验收。"),
    ("external", "Magpie 外部参考", (), "对准同一个镜头，保留原始输入和显示端输出，单列采集阶段与外置档位。", "轮廓细节和整体调色", "保留原有档位。外置画面只用于视觉参考，不计入原生功能验收。"),
)
TARGETS = {"editor": "编辑器视口", "standalone": "独立窗口", "packaged": "打包程序"}
NOTICES = {
    "additional_roots": "工程声明了额外插件目录，预检未跟随。",
    "association_mismatch": "工程关联版本与所选引擎的主次版本不同，请核对宿主。",
    "association_unknown": "工程未指定数字版引擎，关联关系待确认。",
    "duplicate_descriptors": "同名插件出现多次，实际加载来源待确认。",
    "gpu_unknown": "未读到 NVIDIA 设备清单，暂不推断显卡能力。",
    "ini_unavailable": "没有可读的 DefaultEngine.ini，渲染设置未知。",
    "ini_partial": "部分设置无法解析，需在引擎中回读实际值。",
    "invalid_descriptor": "存在无法解析的候选插件描述，已跳过。",
    "limited_scan": "部分目录不可访问或为链接，未扫描其内容。",
}
_CAUTION = {"additional_roots", "invalid_descriptor", "limited_scan"}


def _route(row, snapshot, target):
    key, name, hints, protocol, focus, action = row
    candidates = [d["name"] for d in snapshot["descriptors"] if d["name"] in hints]
    found = "found" if candidates else "not_seen"
    if not candidates and _CAUTION.intersection(snapshot["notices"]):
        found = "partial"
    state = "planned"
    if not hints:
        found = "not_applicable"
        if key == "external":
            state = "reference"
    elif key == "nr":
        state = "access_unverified"
    elif key == "fg" and target == "editor":
        state = "requires_presentation"
        action = "把验收目标改为独立窗口或打包程序。视口静帧无法证明插帧。"
    elif not candidates:
        state = "no_candidate"
        action = "核对官方包与引擎构建版本。扫描范围内未确认对应插件，请勿强装预览包。"
    elif "association_mismatch" in snapshot["notices"]:
        state = "check_host"
        action = "先确认选用的引擎与工程关联版本，再做能力查询。"
    elif all(snapshot["declarations"].get(n) is False for n in candidates):
        state = "declared_disabled"
        action = "工程显式关闭了候选插件。核实原因和版本，再在隔离工程试用。"
    else:
        state = "check_runtime"
        action = "描述文件只提供线索。核对版本、模块加载与目标能力。" + action
    return {
        "key": key, "name": name, "protocol": protocol, "focus": focus, "next": action,
        "descriptors": sorted(set(candidates)), "discovery": found, "decision": state,
        "support": "unknown" if hints else "not_applicable",
        "execution": "not_measured", "presentation": "not_measured",
    }


def preflight(snapshot, target="editor", focus="dlaa"):
    if target not in TARGETS or focus not in {r[0] for r in ROUTES}:
        raise ValueError("未知的效果或验收目标。")
    return {
        "schema": "saki.preflight/1", "kind": "static_inventory",
        "timeUtc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "target": target, "targetName": TARGETS[target], "focus": focus,
        "inventory": snapshot,
        "warnings": [NOTICES[n] for n in snapshot["notices"]],
        "routes": [_route(row, snapshot, target) for row in ROUTES],
    }
