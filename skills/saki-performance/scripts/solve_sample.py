"""Run with UnrealEditor-Cmd in a throwaway SakiAct project. Use engine-local test data."""

import json
import math
import os
import sys
from pathlib import Path

import unreal as ue


def run(performance, label, directory):
    performance.set_blocking_processing(True)
    if not performance.can_process():
        raise ValueError(f"{label} sample is not ready")
    result = performance.start_pipeline()
    if (
        result != ue.StartPipelineErrorType.NONE
        or not performance.contains_animation_data()
    ):
        raise RuntimeError(f"{label} solve failed: {result}")
    frames = []
    for sample in performance.get_animation_data():
        curve = {
            str(k).removeprefix("CTRL_expressions_"): float(v)
            for k, v in sample.animation_data.items()
        }
        if len(curve) != len(sample.animation_data):
            raise ValueError("Duplicate animation channel after alias normalization")
        if not curve or not all(map(math.isfinite, curve.values())):
            raise ValueError("Empty or invalid animation data")
        if frames and curve.keys() != frames[0].keys():
            raise ValueError("Control set changed during the take")
        frames.append(curve)
    if not frames or performance.get_number_of_processed_frames() != len(frames):
        raise RuntimeError("Incomplete solve")
    # This fixture uses the 30 Hz UE 5.9 fallback for audio and a matching explicit
    # override for the engine's 100-frame image sequence. Never infer a user's rate.
    data = {"schema": "saki.mha/1", "fixture": label, "fps": 30, "frames": frames}
    with (directory / (label + ".json")).open("x", encoding="utf-8") as out:
        json.dump(data, out, allow_nan=False)
    ue.log(f"SAKI_SOLVED {label} frames={len(frames)} controls={len(frames[0])}")


def build(name, cls, factory):
    result = ue.AssetToolsHelpers.get_asset_tools().create_asset(
        name, "/Game/Temporary", cls, factory()
    )
    if not result:
        raise RuntimeError(f"Cannot create {name}")
    return result


def solve():
    project = Path(
        ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())
    ).resolve()
    if (
        "-run=pythonscript" not in ue.SystemLibrary.get_command_line().lower()
        or not (project / "SakiAct.uproject").is_file()
        or str(project) != os.environ.get("SAKI_ACT_HOST")
    ):
        raise RuntimeError("Use the isolated performance.py --solve-samples launcher")
    contents = (
        Path(ue.Paths.convert_relative_path_to_full(ue.Paths.engine_plugins_dir()))
        / "MetaHuman/MetaHumanAnimator/Content"
    )
    folder = contents / "TestData/Color"
    wave = "/MetaHuman/TestData/Audio/16kHz_1channel"
    if (
        not folder.is_dir()
        or not (contents / "TestData/Audio/16kHz_1channel.uasset").is_file()
    ):
        raise FileNotFoundError(
            f"MetaHuman Animator sample files missing in {contents}/TestData"
        )
    # Commandlets can run before the editor's asset registry finishes indexing plugins.
    if not ue.load_asset(wave):
        raise FileNotFoundError(f"Could not load the engine audio sample {wave}")
    out = Path(os.environ["SAKI_ACT_OUTPUT"])
    sys.path.insert(0, str(contents / "Python"))
    from process_audio_performance import create_performance_asset

    run(
        create_performance_asset(wave, "/Game/Temporary", asset_name="AudioTest"),
        "audio",
        out,
    )

    video = build("Images", ue.ImgMediaSource, ue.ImgMediaSourceFactoryNew)
    video.set_sequence_path(str(folder))
    video.set_editor_property(
        "frame_rate_override", ue.FrameRate(numerator=30, denominator=1)
    )
    take = build("Take", ue.FootageCaptureData, ue.FootageCaptureDataFactory)
    take.set_editor_property("image_sequences", [video])
    meta = take.get_editor_property("metadata")
    meta.set_editor_property("frame_rate", 30.0)
    meta.set_editor_property("device_model_name", "Local test sequence")
    take.set_editor_property("metadata", meta)
    perf = build("MonoTest", ue.MetaHumanPerformance, ue.MetaHumanPerformanceFactoryNew)
    perf.set_editor_property("input_type", ue.DataInputType.MONO_FOOTAGE)
    perf.set_editor_property("footage_capture_data", take)
    run(perf, "mono", out)


if __name__ == "__main__":
    solve()
