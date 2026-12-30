"""What a user gets who installs the package from GitHub."""

import tomllib
from pathlib import Path


def test_no_package_comes_from_a_folder_of_this_computer():
    # uv reads these settings on the computer of the user too, and stopped there.
    text = Path(__file__).parents[1].joinpath("pyproject.toml").read_text("utf-8")
    sources = tomllib.loads(text).get("tool", {}).get("uv", {}).get("sources", {})
    assert not [name for name, own in sources.items() if "path" in own]


def test_no_two_test_files_share_a_name():
    # pytest cannot run them in one call, as the README tells people to do.
    names = [path.name for path in Path(__file__).parent.rglob("test_*.py")]
    assert not {name for name in names if names.count(name) > 1}
