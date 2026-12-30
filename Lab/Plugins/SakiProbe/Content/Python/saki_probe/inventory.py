"""Read declarations, never load a plugin, render a frame or change a project."""

import csv
import json
import os
import re
import stat
import subprocess
from pathlib import Path

# Discovery hints only. A descriptor match is not a runtime capability.
HINTS = {
    "DLSS", "DLSSRR", "DLSSG", "DLSSNR", "Streamline", "StreamlineCore",
    "StreamlineDLSSG", "StreamlineReflex", "Reflex", "NeuralRendering",
    "NIS", "HairStrands", "SakiProbe", "PythonScriptPlugin",
}
NAMES = {name.casefold(): name for name in HINTS}
_SKIP = {"saved", "binaries", "content", "intermediate", "deriveddatacache",
         "source", "config", "resources", "thirdparty", "build", ".git"}
_SETTINGS = {
    "r.antialiasingmethod": "aa", "r.raytracing": "rayTracing",
    "r.lumen.hardwareraytracing": "hardwareLumen", "r.screenpercentage": "screenPercentage",
    "r.hairstrands.strands": "strands", "r.hairstrands.simulation": "simulation",
    "defaultgraphicsrhi": "graphicsRhi",
}


def _read_json(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def _version(data, keys):
    numbers = [data[k] for k in keys]
    if any(type(n) is not int or n < 0 for n in numbers):
        raise ValueError("Invalid version")
    return ".".join(map(str, numbers))


def _is_link(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _descriptors(root, origin, notices):
    # Restrict walks to the two explicit plugin roots. Never follow junctions.
    if not root.is_dir() and origin == "project" and not root.is_symlink():
        return
    try:
        if _is_link(root):
            notices.add("limited_scan")
            return
    except OSError:
        notices.add("limited_scan")
        return
    for folder, children, files in os.walk(root, onerror=lambda _: notices.add("limited_scan")):
        parent = Path(folder)
        keep = []
        for child in children:
            if child.casefold() in _SKIP:
                continue
            try:
                if _is_link(parent / child):
                    notices.add("limited_scan")
                else:
                    keep.append(child)
            except OSError:
                notices.add("limited_scan")
        children[:] = sorted(keep)
        for file in sorted(files):
            path = parent / file
            name = NAMES.get(path.stem.casefold())
            if not name or path.suffix.lower() != ".uplugin":
                continue
            try:
                if _is_link(path):
                    notices.add("limited_scan")
                    continue
                meta = _read_json(path)
                if type(meta.get("FileVersion")) is not int or meta["FileVersion"] <= 0:
                    raise ValueError("Invalid descriptor")
                version = str(meta.get("VersionName", ""))
                yield {"name": name, "origin": origin,
                       "version": version if re.fullmatch(r"[A-Za-z0-9_. +()-]{1,48}", version) else None,
                       "beta": meta.get("IsBetaVersion") is True}
            except (ValueError, OSError):
                notices.add("invalid_descriptor")


def _declared_settings(path, notices):
    values = {}
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        notices.add("ini_unavailable")
        return values
    section = ""
    for line in lines:
        line = line.strip()
        if line.startswith("["):
            section = line.lower()
        if section not in ("[/script/engine.renderersettings]", "[systemsettings]",
                           "[/script/windowstargetplatform.windowstargetsettings]"):
            continue
        key, sep, value = line.partition("=")
        name = _SETTINGS.get(key.strip().lower())
        if not (name and sep):
            continue
        token = value.split(";")[0].strip().lower()
        if re.fullmatch(r"(true|false|[0-9]{1,5}(?:\.\d{1,4})?|defaultgraphicsrhi_(?:dx11|dx12|vulkan|default))", token):
            values[name] = token.replace("defaultgraphicsrhi_", "")
        else:
            values.pop(name, None)
            notices.add("ini_partial")
    return values


def _gpu_inventory():
    if os.name != "nt":
        return []
    # Never resolve a binary against the project, plugin directories or current directory.
    tool = Path(os.environ["SystemRoot"]) / "System32" / "nvidia-smi.exe"
    if not tool.is_file():
        return []
    try:
        process = subprocess.run(
            [str(tool), "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader,nounits"],
            check=True, capture_output=True, text=True, timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return [{"name": name.strip(), "driver": driver.strip(), "memoryMiB": int(memory)}
                for name, driver, memory in csv.reader(process.stdout.splitlines())]
    except (OSError, ValueError, csv.Error, subprocess.SubprocessError):
        return []


def inspect_files(engine, project, *, probe_gpu=True):
    engine, project = Path(engine), Path(project)
    if engine.name.casefold() != "engine" and (engine / "Engine").is_dir():
        engine = engine / "Engine"
    try:
        build = _read_json(engine / "Build" / "Build.version")
        version = _version(build, ("MajorVersion", "MinorVersion", "PatchVersion"))
        cl = _version(build, ("Changelist",)) if "Changelist" in build else None
    except (KeyError, OSError, ValueError) as e:
        raise ValueError("无法读取 UE 的 Build/Build.version。请指定引擎根目录或 Engine 目录。") from e
    try:
        spec = _read_json(project)
        plugins = spec.get("Plugins", [])
        if (project.suffix.lower() != ".uproject" or type(spec.get("FileVersion")) is not int
                or spec["FileVersion"] < 1 or not isinstance(plugins, list)
                or any(not isinstance(p, dict) or not isinstance(p.get("Name"), str) for p in plugins)):
            raise ValueError("Invalid descriptor")
    except (OSError, ValueError) as e:
        raise ValueError("工程描述缺失或损坏。请指定可读取的 .uproject。") from e
    notices = set()
    association = str(spec.get("EngineAssociation", ""))
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", association):
        association = None
        notices.add("association_unknown")
    elif version.split(".")[:2] != association.split(".")[:2]:
        notices.add("association_mismatch")
    if spec.get("AdditionalPluginDirectories"):
        notices.add("additional_roots")
    declarations = {}
    for plugin in plugins:
        name = NAMES.get(plugin["Name"].casefold())
        if name and isinstance(plugin.get("Enabled"), bool):
            declarations[name] = plugin["Enabled"]
    found = []
    for origin, root in [("engine", engine), ("project", project.parent)]:
        found.extend(_descriptors(root / "Plugins", origin, notices))
    if len({item["name"] for item in found}) != len(found):
        notices.add("duplicate_descriptors")
    settings = _declared_settings(project.parent / "Config" / "DefaultEngine.ini", notices)
    gpus = _gpu_inventory() if probe_gpu else []
    if probe_gpu and not gpus:
        notices.add("gpu_unknown")
    return {
        "engine": {"version": version, "changelist": cl, "association": association},
        "gpus": gpus, "gpuQueried": probe_gpu, "descriptors": found,
        "declarations": declarations, "settings": settings, "notices": sorted(notices),
    }
