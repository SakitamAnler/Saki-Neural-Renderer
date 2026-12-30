"""Startup is intentionally limited to the editor menu. No project/settings writes."""

import unreal


def _saki_register():
    if "-run=" in unreal.SystemLibrary.get_command_line().lower():
        return
    from saki_probe import editor
    editor.install()


_saki_register()
