"""Start an isolated Unreal 5.9 project. Keep the results in the requested local folder."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def solve(editor, out):
    if not editor or not editor.is_file():
        raise ValueError("需要指定本机 UnrealEditor-Cmd 的完整路径")
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Saki" / "Solve"
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="Act", dir=base.resolve()) as temp:
        root = Path(temp)
        project = Path(
            shutil.copy2(HERE.parent / "examples" / "SakiAct.uproject", root)
        )
        script = Path(shutil.copy2(HERE / "solve_sample.py", root))
        (root / "Content").mkdir()
        log = out / "solver.log"
        cmd = [
            str(editor.resolve()),
            str(project),
            "-run=pythonscript",
            f"-script={script.as_posix()}",
            "-EnablePlugins=MetaHuman",
            "-NoLiveCoding",
            "-unattended",
            "-nosplash",
            "-NoSound",
            "-NoSourceControl",
            "-AllowCommandletRendering",
            "-dx12",
            "-NoCrashDialog",
            f"-abslog={log}",
            "-stdout",
            "-FullStdOutLogOutput",
        ]
        try:
            result = subprocess.run(
                cmd,
                cwd=editor.resolve().parent,
                check=False,
                timeout=900,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                env={
                    **os.environ,
                    "SAKI_ACT_OUTPUT": str(out.resolve()),
                    "SAKI_ACT_HOST": str(root.resolve()),
                },
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError(
                "MetaHuman Animator 超时，请核对本机插件、着色器与日志"
            ) from exc
        text = (
            log.read_text(encoding="utf-8", errors="replace")
            if log.exists()
            else result.stdout
        )
        if result.returncode or not all(
            "SAKI_SOLVED " + tag + " " in text and (out / (tag + ".json")).is_file()
            for tag in ("audio", "mono")
        ):
            tail = [
                line[-210:]
                for line in text.splitlines()
                if "Error:" in line or "SAKI_SOLVED" in line
            ]
            raise ValueError(
                "UE 样例未全部完成。检查 solver.log 与引擎自带测试数据。\n"
                + "\n".join(tail[-7:])
            )
