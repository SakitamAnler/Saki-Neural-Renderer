"""Read a Streamline SDK archive in place. Do not load, extract or redistribute binaries."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

from tools.studio import fingerprint

PLUGINS = {
    "sr": ("sl.dlss.dll", "nvngx_dlss.dll"),
    "rr": ("sl.dlss_d.dll", "nvngx_dlssd.dll"),
    "fg": ("sl.dlss_g.dll", "nvngx_dlssg.dll"),
    "nr": ("sl.dlss_nr.dll",),
}
# This records a single public distribution. Accept newer versions without
# guessing their identity, availability, permissions or runtime requirements.
RELEASES = {
    "32041e51db0cab709a271b72a352281b690c2abbd669a827809401a5dd23956b": "v2.14.16"
}


def inspect_sdk(path):
    if not path.is_file() or path.suffix.lower() != ".zip":
        raise ValueError("请提供 NVIDIA Streamline 的本地 Windows x64 ZIP。")
    digest = fingerprint(path)
    with zipfile.ZipFile(path, "r") as sdk:
        names = {}
        for entry in sdk.infolist():
            if entry.is_dir():
                continue
            key = entry.filename.replace("\\", "/").casefold()
            parts = key.split("/")
            if any(p in {"", ".", ".."} or ":" in p for p in parts) or key in names:
                raise ValueError("发现重名或有歧义的路径，请用原始压缩包复验。")
            names[key] = entry
        # The package may be nested under a named directory.
        headers = [n for n in names if n == "include/sl_core_types.h" or n.endswith("/include/sl_core_types.h")]
        if len(headers) != 1:
            raise ValueError("未能定位唯一的 include/sl_core_types.h。此命令仅识别 Streamline SDK 目录结构。")
        head = names[headers[0]]
        if head.file_size > 2_000_000 or head.flag_bits & 1:
            raise ValueError("头文件过大或已加密，无法检查。")
        text = sdk.read(head).decode("utf-8", "replace")
        defs = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
        ident = re.search(r"\bkFeatureDLSS_NR\s*=\s*(\d+)\s*;", defs)
        root = headers[0][:-len("include/sl_core_types.h")]
        packages = {}
        for key, location in [("production", "bin/x64/"), ("development", "bin/x64/development/")]:
            folder = root + location
            dlls = {n[len(folder):] for n, e in names.items()
                    if n.startswith(folder) and "/" not in n[len(folder):] and e.file_size > 0}
            packages[key] = {name: {"present": sorted(set(need) & dlls),
                                    "missing": sorted(set(need) - dlls)}
                             for name, need in PLUGINS.items()}
        other = [n for n in names if PurePosixPath(n).name == PLUGINS["nr"][0]
                 and n not in {root+"bin/x64/sl.dlss_nr.dll", root+"bin/x64/development/sl.dlss_nr.dll"}]
    if fingerprint(path) != digest:
        raise ValueError("读取期间压缩包已变更，请重新检查。")
    return {"schema": "saki.streamline-inventory/1", "sha256": digest,
            "knownRelease": RELEASES.get(digest), "platform": "Windows x64",
            "headerFeatureDLSS_NR": int(ident[1]) if ident else None,
            "folders": packages, "additionalNRNames": other,
            "evidence": "names-only", "runtimeVerified": False, "accessVerified": False}


def cli():
    p = argparse.ArgumentParser(description="只读核查 NVIDIA Streamline SDK 的接口和目录，不加载 DLL。")
    p.add_argument("command", choices=["sdk"])
    p.add_argument("--source", required=True, type=Path, help="本地 Streamline SDK 的 ZIP 包")
    p.add_argument("--engine", help=argparse.SUPPRESS)
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    try:
        result = inspect_sdk(args.source)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise ValueError("无法读取该 SDK 压缩包。") from exc
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print("Streamline  /  Windows x64  / ", result["knownRelease"] or "未收录此包的校验值")
    print("SHA-256 ", result["sha256"])
    print("头文件 kFeatureDLSS_NR ", result["headerFeatureDLSS_NR"] or "未识别")
    for folder, features in result["folders"].items():
        print(folder)
        for name, files in features.items():
            print(f"  {name.upper():<3}  找到 {', '.join(files['present']) or '—'}"
                  f"    缺少 {', '.join(files['missing']) or '—'}")
    if result["additionalNRNames"]:
        print("其它目录也有同名 NR 文件，请单独确认架构与用途。")
    print("仅核对目录项与头文件。授权、运行库完整性、硬件支持和实际调用均需另验。")
    return 0
