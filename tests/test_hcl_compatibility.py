from pathlib import Path

import pytest

from tfutility.controllers.sourceswap import SWITCH_DIRECTION, SourceSwapHandler
from tfutility.core.hcl import parse_hcl
from tfutility.core.tffile import TfFile

FIXTURE = Path(__file__).parent / "testcode" / "compatibility.tf"


def test_hcl_compatibility_corpus():
    file = TfFile(FIXTURE)
    blocks = {block.id: block for block in file.blocks}
    assert set(blocks) == {
        "terraform",
        "variable.enabled",
        "locals",
        "module.alpha",
        "module.beta",
        "resource.example_resource.demo",
        "import",
        "moved",
        "output.name",
    }
    assert blocks["module.alpha"].content["source"] == "../module"
    assert blocks["module.alpha"].has_decorator("forcedremotesource")
    assert blocks["module.alpha"].has_decorator("sourceswap")
    assert blocks["module.beta"].start == blocks["module.beta"].end
    assert file.lines[blocks["module.beta"].start - 1].startswith('module "beta"')
    nested = blocks["terraform"].content["required_providers"][0]
    assert (
        file.lines[nested["__start_line__"] - 1]
        .strip()
        .startswith("required_providers")
    )
    assert blocks["locals"].content["settings"] == {
        "source": "unchanged",
        "version": "unchanged",
    }
    assert "source =" in blocks["locals"].content["message"]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_corpus_source_swap_preserves_unrelated_syntax(tmp_path, newline):
    path = tmp_path / "compatibility.tf"
    original = FIXTURE.read_text().replace("\n", newline)
    path.write_bytes(original.encode())
    handler = SourceSwapHandler(None, None)
    file = TfFile(path)
    remote = handler.plan(file, SWITCH_DIRECTION.TO_REMOTE)
    file.write_text(remote)
    assert handler.plan(file, SWITCH_DIRECTION.TO_REMOTE) == remote
    data = parse_hcl(remote)
    for name, version, source in [
        ("alpha", "2.0", "example.com/team/module/aws"),
        ("beta", "3.0", "example.com/team/other/aws"),
    ]:
        module = next(entry[name] for entry in data["module"] if name in entry)
        assert module["version"] == version
        assert module["source"] == source
    assert "# keep source comment" in remote
    assert 'source = "not an attribute"' in remote
    assert 'settings = { source = "unchanged", version = "unchanged" }' in remote
    local = handler.plan(file, SWITCH_DIRECTION.TO_LOCAL)
    data = parse_hcl(local)
    for entry in data["module"]:
        module = next(iter(entry.values()))
        assert "version" not in module
        assert module["source"].startswith("../")
    assert ("\r\n" in local) == (newline == "\r\n")


def test_repeated_block_metadata():
    data = parse_hcl('module "same" {}\nlocals {}\nmodule "same" {}\n')
    assert [entry["same"]["__start_line__"] for entry in data["module"]] == [1, 3]
