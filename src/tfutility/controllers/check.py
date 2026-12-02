"""Combined read-only policy checks and structured reporting."""

import json
import sys
from dataclasses import asdict
from pathlib import Path
from urllib.parse import quote

from tfutility.core.base import Command
from tfutility.core.config import load_config
from tfutility.core.policy import date_rule, hosts_rule, pin_rule, remote_rule
from tfutility.core.tffile import TfFile
from tfutility.core.tfpaths import TfPaths


def evaluate(block, config):
    for rule in config.rules:
        if rule == "forcedremotesource":
            yield from remote_rule(block, all_modules=config.all_modules)
        elif rule in ("importdate", "moveddate"):
            yield from date_rule(
                block, rule, expire_after=config.expire_after.get(rule)
            )
        elif rule == "modulepin":
            yield from pin_rule(block)
        elif rule == "registryhosts":
            yield from hosts_rule(block, config.allowed_hosts)


def sarif_report(findings, rules):
    return {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "tfutility",
                        "rules": [{"id": rule, "name": rule} for rule in rules],
                    }
                },
                "results": [
                    {
                        "ruleId": item.rule,
                        "level": "error",
                        "message": {"text": item.message},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {
                                        "uri": Path(item.path).absolute().as_uri()
                                        if Path(item.path).is_absolute()
                                        else quote(Path(item.path).as_posix(), safe="/")
                                    },
                                    "region": {"startLine": item.line},
                                }
                            }
                        ],
                    }
                    for item in findings
                ],
            }
        ],
    }


class CheckHandler(TfPaths, Command):
    command_name = "check"
    help = "Run configured static policy checks"

    def add_arguments(self, parser):
        parser = super().add_arguments(parser)
        parser.add_argument(
            "--config",
            type=Path,
            help="TOML configuration (default: .tfutility.toml in current directory)",
        )
        parser.add_argument(
            "--format", choices=("text", "json", "sarif"), default="text"
        )
        parser.add_argument("--allow-failure", action="store_true")
        return parser

    def handle(self, options):
        config = load_config(options.config)
        findings = []
        for path in self.get_file_list(options.paths):
            if config.excludes(path):
                continue
            for block in TfFile(path).blocks:
                findings.extend(evaluate(block, config))
        if options.format == "json":
            print(
                json.dumps(
                    {"diagnostics": [asdict(item) for item in findings]}, indent=2
                )
            )
        elif options.format == "sarif":
            print(json.dumps(sarif_report(findings, config.rules), indent=2))
        else:
            for item in findings:
                print(f"{item.path}:{item.line}: [{item.rule}] {item.message}")
            print(f"{len(findings)} policy violation(s)")
        if findings and not options.allow_failure:
            sys.exit(1)
