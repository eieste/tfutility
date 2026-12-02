import json
from datetime import date

import pytest

from tfutility.core.policy import date_rule, source_type
from tfutility.core.tffile import TfFile
from tfutility.main import main


def cli(monkeypatch, *args):
    monkeypatch.setattr("sys.argv", ["tfutility", *map(str, args)])
    try:
        main()
    except SystemExit as exc:
        return exc.code
    return 0


def test_check_default_and_formats(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    file = tmp_path / "main.tf"
    file.write_text(
        '# @forcedremotesource\nmodule "local" { source = "../local" }\nmodule "unmarked" { source = "../local" }\nimport { id = "sample"\n to = example.sample\n}\n'
    )
    before = file.read_bytes()
    assert cli(monkeypatch, "check", ".", "--format", "json") == 1
    findings = json.loads(capsys.readouterr().out)["diagnostics"]
    assert [(x["rule"], x["block"], x["line"]) for x in findings] == [
        ("forcedremotesource", "module.local", 2),
        ("importdate", "import", 4),
    ]
    assert cli(monkeypatch, "check", ".", "--format", "sarif", "--allow-failure") == 0
    sarif = json.loads(capsys.readouterr().out)
    assert sarif["version"] == "2.1.0"
    assert len(sarif["runs"][0]["results"]) == 2
    assert file.read_bytes() == before


def test_config_and_inventory(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".tfutility.toml").write_text(
        'rules = ["modulepin", "registryhosts", "forcedremotesource"]\nall_modules = true\nallowed_hosts = ["registry.terraform.io"]\nexclude = ["ignored/**"]\n'
    )
    ignored = tmp_path / "ignored"
    ignored.mkdir()
    (ignored / "ignored.tf").write_text("not HCL")
    (tmp_path / "main.tf").write_text(
        'module "a" {\n source = "example.com/team/name/aws"\n version = "~> 1.0"\n}\nmodule "b" { source = "git::https://example.com/team/name.git?ref=main" }\nmodule "c" {\n source = "team/name/aws"\n version = "1.2.3"\n}\nmodule "d" { source = "../local" }\n'
    )
    assert cli(monkeypatch, "check", ".", "--format", "json") == 1
    findings = json.loads(capsys.readouterr().out)["diagnostics"]
    assert {(x["rule"], x["block"]) for x in findings} == {
        ("modulepin", "module.a"),
        ("registryhosts", "module.a"),
        ("modulepin", "module.b"),
        ("forcedremotesource", "module.d"),
    }
    assert cli(monkeypatch, "inventory", ".", "--format", "json") == 0
    entries = json.loads(capsys.readouterr().out)["entries"]
    assert [x["source_type"] for x in entries] == [
        "registry",
        "git",
        "registry",
        "local",
    ]


@pytest.mark.parametrize(
    "config",
    [
        'rules=["typo"]',
        'all_modules="yes"',
        'rules=["registryhosts"]',
        "[expire_after]\nimportdate=-1",
        "unexpected=true",
    ],
)
def test_invalid_config(tmp_path, monkeypatch, config):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".tfutility.toml").write_text(config)
    assert cli(monkeypatch, "check", ".") == 2


def test_date_policy_boundary(tmp_path):
    file = tmp_path / "main.tf"
    file.write_text('# @importdate(create="01-01-2024")\nimport {}\n')
    block = TfFile(file).blocks[0]
    assert not list(
        date_rule(block, "importdate", expire_after=2, today=date(2024, 1, 2))
    )
    assert list(date_rule(block, "importdate", expire_after=2, today=date(2024, 1, 3)))


@pytest.mark.parametrize("comment", ["# marker", "// marker"])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_version_comment_roundtrip(tmp_path, monkeypatch, comment, newline):
    file = tmp_path / "main.tf"
    original = (
        '# @sourceswap(remote_source="team/name/aws", remote_version="2.0.0", local_source="../local")\nmodule "example" {\n  source = "team/name/aws"\n  version = "2.0.0"  '
        + comment
        + "\n}\n"
    )
    before = original.replace("\n", newline).encode()
    file.write_bytes(before)
    args = ("sourceswap", file, "--switch-to")
    assert cli(monkeypatch, *args, "local") == 0
    assert "version" not in TfFile(file).blocks[0].content
    assert comment in file.read_text()
    local = file.read_bytes()
    assert cli(monkeypatch, *args, "local") == 0
    assert file.read_bytes() == local
    assert cli(monkeypatch, *args, "remote") == 0
    assert file.read_bytes() == before


@pytest.mark.parametrize(
    "source,kind",
    [
        ("github.com/team/repo", "git"),
        ("git::https://example.com/team/repo.git?ref=main", "git"),
        ("team/name/aws", "registry"),
        ("git::file:///path", "local"),
        ("https://example.com/archive.zip", "http"),
    ],
)
def test_source_types(source, kind):
    assert source_type(source) == kind
