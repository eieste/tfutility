# -*- coding: utf-8 -*-
import re
import sys

from tfutility.core.base import Command
from tfutility.core.tffile import TfFile
from tfutility.core.tfpaths import TfPaths


class ForcedRemoteSourceHandler(TfPaths, Command):
    command_name = "forcedremotesource"
    help = "Check if a RemoteSource was set"

    def add_arguments(self, parser):
        parser = super().add_arguments(parser)
        parser.add_argument(
            "-s", "--silent", action="store_true", help="Prevent any log output"
        )
        parser.add_argument(
            "--allow-failure",
            action="store_true",
            help="If this flag was set, the module logs only all occurences but does not exit with code 1",
        )
        return parser

    def new_decorator(self, options, block):
        file_path = block.tffile.path
        if not block.id.startswith("module."):
            self._error = True
            self.get_logger().error(
                "The decorator @forcedremotesource can only be applied to modules: %s:%s",
                file_path,
                block.start,
            )
            return

        source = block.content.get("source")
        if not isinstance(source, str) or not source.strip():
            self._error = True
            self.get_logger().error(
                "Module Block has no Remote Source in %s:%s", file_path, block.start
            )
            return
        source = source.strip()
        # A getter prefix (e.g. git::) does not make a local path remote.
        address = source.split("::", 1)[-1]
        if address.startswith((".", "/", "\\", "~", "file:", "${")) or re.match(
            r"^[A-Za-z]:[\\/]", address
        ):
            self._error = True
            self.get_logger().error(
                "Module Block has no Remote Source in %s:%s", file_path, block.start
            )
            return
        # Registry addresses consist of namespace/name/provider, optionally with a hostname.
        registry_address = source.split("//", 1)[0]
        parts = registry_address.split("/")
        is_registry = (
            "::" not in source
            and len(parts) in (3, 4)
            and all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts)
            and (
                len(parts) == 3
                and "." not in parts[0]
                or len(parts) == 4
                and "." in parts[0]
            )
        )
        if is_registry and not block.content.get("version"):
            self._error = True
            self.get_logger().error(
                "Module Block had no Version Defined in %s:%s", file_path, block.start
            )

    def handle(self, options):
        self._error = False

        tf_files = self.get_file_list(options.paths)

        for file in tf_files:
            file = TfFile(file)

            for block in file.get_blocks_with_decorator(self.get_command_name()):
                self.new_decorator(options, block)

        if not options.allow_failure and self._error:
            sys.exit(1)
