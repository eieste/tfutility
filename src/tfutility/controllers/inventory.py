"""Read-only module and migration block inventory."""

import json
from datetime import date
from pathlib import Path

from tfutility.core.base import Command
from tfutility.core.config import load_config
from tfutility.core.policy import expiry_date, source_type
from tfutility.core.tffile import TfFile
from tfutility.core.tfpaths import TfPaths


class InventoryHandler(TfPaths, Command):
    command_name = "inventory"
    help = "List modules and import/moved block dates"

    def add_arguments(self, parser):
        parser = super().add_arguments(parser)
        parser.add_argument("--format", choices=("text", "json"), default="text")
        parser.add_argument("--config", type=Path)
        return parser

    def handle(self, options):
        config = load_config(options.config)
        entries = []
        for path in self.get_file_list(options.paths):
            if config.excludes(path):
                continue
            for block in TfFile(path).blocks:
                entry = {"path": str(path), "line": block.start, "block": block.id}
                if block.id.startswith("module."):
                    source = block.content.get("source")
                    entry.update(
                        source=source,
                        source_type=source_type(source),
                        version=block.content.get("version"),
                    )
                elif block.id in ("import", "moved"):
                    dec = block.get_decorator(block.id + "date")
                    entry.update(
                        create=dec.parameter("create") if dec else None,
                        expire=dec.parameter("expire") if dec else None,
                        effective_expiry=None,
                        status="missing-decorator",
                    )
                    if dec:
                        try:
                            expires = expiry_date(
                                dec, config.expire_after.get(block.id + "date")
                            )
                        except (ValueError, OverflowError):
                            entry["status"] = "invalid-date"
                        else:
                            entry["effective_expiry"] = (
                                expires.isoformat() if expires else None
                            )
                            entry["status"] = (
                                "no-expiry"
                                if expires is None
                                else "expired"
                                if date.today() >= expires
                                else "active"
                            )
                else:
                    continue
                entries.append(entry)
        if options.format == "json":
            print(json.dumps({"entries": entries}, indent=2))
        else:
            for entry in entries:
                print(json.dumps(entry, ensure_ascii=False))
            print(f"{len(entries)} inventory item(s)")
