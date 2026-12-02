"""Guard the filesystem package layout consumed by HA integration discovery."""

from pathlib import Path

import custom_components


def test_custom_components_paths_are_enumerable():
    """Editable installs must not add virtual namespace hooks to HA's scan roots."""
    directories = [Path(path) for path in custom_components.__path__]
    assert directories
    manifests = [
        child / "manifest.json"
        for directory in directories
        for child in directory.iterdir()
        if child.name == "comed_tariff"
    ]
    assert any(manifest.is_file() for manifest in manifests)
