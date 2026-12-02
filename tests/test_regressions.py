from pathlib import Path

import pytest

from tfutility.core.tffile import TfFile
from tfutility.main import main


DECORATOR = '# @sourceswap(remote_source="example.com/team/module/aws", remote_version="2.0", local_source="../module")\n'


def run_cli(monkeypatch, *args):
    monkeypatch.setattr("sys.argv", ["tfutility", *(str(arg) for arg in args)])
    try:
        main()
    except SystemExit as exc:
        return exc.code
    return 0


def test_block_ids_and_adjacent_decorators(tmp_path):
    file = tmp_path / "main.tf"
    file.write_text(
        'terraform {}\n# @first\n# @second(key="value")\nmodule "m" {\n source = "../m"\n}\n'
    )
    blocks = TfFile(file).blocks
    assert [block.id for block in blocks] == ["terraform", "module.m"]
    assert blocks[0].decorators == []
    assert {dec.name for dec in blocks[1].decorators} == {"first", "second"}
    assert blocks[1].get_decorator("first").parameter("missing") is None


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_sourceswap_multiple_blocks_and_preview(tmp_path, monkeypatch, capsys, newline):
    file = tmp_path / "main.tf"
    original = (
        DECORATOR
        + 'module "a" {\n  source = "../module" # keep\n  extra = { source = "unchanged" }\n}\n'
        + DECORATOR
        + 'module "b" {\n  source = "old"\n  version = "1.0" # keep version note\n}\n'
    )
    file.write_bytes(original.replace("\n", newline).encode())
    before = file.read_bytes()
    args = ("sourceswap", file, "--switch-to", "remote")
    assert run_cli(monkeypatch, *args, "--dry-run") == 0
    assert "---" in capsys.readouterr().out
    assert run_cli(monkeypatch, *args, "--diff") == 0
    assert run_cli(monkeypatch, *args, "--check") == 1
    assert file.read_bytes() == before
    assert run_cli(monkeypatch, *args) == 0
    result = TfFile(file)
    assert len(result.blocks) == 2
    for block in result.blocks:
        assert block.content["source"] == "example.com/team/module/aws"
        assert block.content["version"] == "2.0"
    assert result.blocks[0].content["extra"]["source"] == "unchanged"
    assert "# keep" in result.original_text
    assert (b"\r\n" in file.read_bytes()) == (newline == "\r\n")
    mtime = file.stat().st_mtime_ns
    assert run_cli(monkeypatch, *args, "--check") == 0
    assert run_cli(monkeypatch, *args) == 0
    assert file.stat().st_mtime_ns == mtime
    assert run_cli(monkeypatch, "sourceswap", file, "--switch-to", "local") == 0
    for block in TfFile(file).blocks:
        assert block.content["source"] == "../module"
        assert "version" not in block.content
    assert "# keep version note" in file.read_text()


def test_sourceswap_prevalidates_all_files(tmp_path, monkeypatch):
    first = tmp_path / "a.tf"
    second = tmp_path / "b.tf"
    first.write_text(DECORATOR + 'module "a" {\n source = "../module"\n}\n')
    second.write_text(DECORATOR + 'module "b" {}\n')
    before = first.read_bytes()
    assert (
        run_cli(monkeypatch, "sourceswap", first, second, "--switch-to", "remote") == 1
    )
    assert first.read_bytes() == before


@pytest.mark.parametrize(
    "source, version, expected",
    [
        (None, None, 1),
        ("", None, 1),
        ("../module", None, 1),
        ("/tmp/module", None, 1),
        ("git::file:///tmp/module", None, 1),
        ("git::https://example.com/team/module.git", None, 0),
        ("https://example.com/module.zip", None, 0),
        ("team/module/aws", None, 1),
        ("team/module/aws", "1.0", 0),
        ("example.com/team/module/aws", None, 1),
    ],
)
def test_remote_sources(tmp_path, monkeypatch, source, version, expected):
    file = tmp_path / "main.tf"
    body = "" if source is None else f'  source = "{source}"\n'
    if version:
        body += f'  version = "{version}"\n'
    file.write_text('# @forcedremotesource\nmodule "a" {\n' + body + "}\n")
    assert run_cli(monkeypatch, "forcedremotesource", file) == expected


@pytest.mark.parametrize(
    "decorator", ["# @importdate", '# @importdate(create="invalid")']
)
def test_invalid_dates(tmp_path, monkeypatch, decorator):
    file = tmp_path / "main.tf"
    file.write_text(decorator + '\nimport {\n id = "x"\n to = test.x\n}\n')
    assert run_cli(monkeypatch, "importdate", file) == 1
    assert run_cli(monkeypatch, "importdate", file, "--allow-failure") == 0


def test_no_command_and_invalid_hcl(tmp_path, monkeypatch):
    assert run_cli(monkeypatch) == 2
    file = tmp_path / "invalid.tf"
    file.write_text('module "broken" {\n')
    assert run_cli(monkeypatch, "forcedremotesource", file) == 2


def test_path_dedup_and_hidden_files(tmp_path, monkeypatch):
    from tfutility.main import TfUtility

    file = tmp_path / "main.tf"
    file.touch()
    hidden = tmp_path / ".terraform"
    hidden.mkdir()
    (hidden / "ignored.tf").touch()
    handler = TfUtility()
    handler._init_parser()
    command = handler.commands["forcedremotesource"].handler_obj
    assert command.get_file_list([tmp_path, Path(file)]) == [file]
