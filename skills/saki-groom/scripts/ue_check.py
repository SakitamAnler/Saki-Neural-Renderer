"""Check one Groom in a temporary project. Only generated assets in memory."""

import json
import os
import uuid
from pathlib import Path


def match(record, got, strips):
    """Some 5.9 platform builds extend each render curve by a single tip point."""
    n, g, k = (record[x] for x in ("strands", "guides", "samples"))
    want = [record["group"], n, g, n * k, g * k]
    if got == want:
        return 0
    padded = [*want]
    padded[3] += n
    if strips > 0 and got == padded:
        return 1
    raise ValueError(f"Group mismatch got={got} expected={want} strips={strips}")


def check():
    import unreal as ue

    work = Path(os.environ["SAKI_GROOM_DIR"]).resolve()
    expected = json.loads((work / "inspection.json").read_text(encoding="utf-8"))[
        "zones"
    ]
    abc = work / "Groom.abc"
    if not abc.is_file():
        raise FileNotFoundError(abc)
    options = ue.GroomImportOptions()
    options.set_editor_property("conversion_settings", ue.GroomConversionSettings())
    task = ue.AssetImportTask()
    task.set_editor_properties(
        {
            "filename": abc.as_posix(),
            "destination_name": "Strands",
            "destination_path": "/Game/SakiScratch/Test_" + uuid.uuid4().hex,
            "automated": True,
            "replace_existing": False,
            "save": False,
            "options": options,
        }
    )
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    objects = task.get_objects()
    if len(objects) != 1 or not isinstance(objects[0], ue.GroomAsset):
        raise RuntimeError(
            "Expected one Groom Asset. Check HairStrands and AlembicHairImporter."
        )
    groups = objects[0].get_editor_property("hair_groups_info")
    if len(groups) != len(expected):
        raise RuntimeError(f"Expected {len(expected)} groups, found {len(groups)}")
    strips = ue.SystemLibrary.get_console_variable_int_value(
        "r.HairStrands.Strands.UseTriangleStrips"
    )
    keys = (
        "group_index",
        "num_curves",
        "num_guides",
        "num_curve_vertices",
        "num_guide_vertices",
    )
    rows = []
    for info, record in zip(groups, expected):
        got = [info.get_editor_property(k) for k in keys]
        pad = match(record, got, strips)
        rows.append({**dict(zip(keys, got)), "end_pad": pad})
        ue.log(f"SAKI_GROUP got={got} strips={strips} end_pad={pad}")
    report = {"triangle_strips": strips, "groups": rows}
    with (work / "ue-groups.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    ue.log(f"SAKI_GROOM_PASS groups={len(groups)}")


if __name__ == "__main__":
    check()
