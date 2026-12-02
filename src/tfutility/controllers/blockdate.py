import sys
from datetime import date, datetime, timedelta

from tfutility.core.base import Command
from tfutility.core.tffile import TfFile
from tfutility.core.tfpaths import TfPaths


class BlockDateHandler(TfPaths, Command):
    block_name = None
    command_name = None
    help = None  # "Check if a import-blocks has a date comment"

    def add_arguments(self, parser):
        parser = super().add_arguments(parser)

        parser.add_argument(
            "--expire-after",
            type=int,
            help="Returns all blocks that are older than the specified time period. The time span in days",
        )
        parser.add_argument(
            "-s", "--silent", action="store_true", help="Prevent any log output"
        )
        parser.add_argument(
            "--allow-failure",
            action="store_true",
            help="If this flag was set, the module logs only all occurences but does not exit with code 1",
        )
        return parser

    def get_block_name(self):
        if self.block_name is None:
            raise RuntimeError("Please define block_name")
        return self.block_name

    def new_block(self, options, block):
        file_path = block.tffile.path

        dec = block.get_decorator(self.get_command_name())

        if dec is None:
            self._error = True
            block_name = self.get_block_name()
            self.get_logger().error(
                "Missing {} Decorator above block '{}' in file {}:{}".format(
                    self.get_command_name(), block_name, file_path, block.start
                )
            )
        else:
            try:
                created = datetime.strptime(
                    dec.parameter("create") or "", "%d-%m-%Y"
                ).date()
                if options.expire_after is not None:
                    expires = created + timedelta(days=options.expire_after)
                elif dec.parameter("expire"):
                    expires = datetime.strptime(
                        dec.parameter("expire"), "%d-%m-%Y"
                    ).date()
                else:
                    return
            except (ValueError, OverflowError) as exc:
                self._error = True
                self.get_logger().error(
                    "Invalid %s date in %s:%s: %s",
                    self.get_command_name(),
                    file_path,
                    block.start,
                    exc,
                )
                return
            if date.today() >= expires:
                self._error = True
                self.get_logger().error(
                    "%s Block expired in file: %s:%s",
                    self.get_command_name(),
                    file_path,
                    block.start,
                )

    def handle(self, options):
        self._error = False
        if options.expire_after is not None and options.expire_after < 0:
            self.get_logger().error("--expire-after must not be negative")
            sys.exit(2)
        results = super().handle(options)

        tf_files = self.get_file_list(options.paths)

        for file in tf_files:
            file = TfFile(file)

            for block in file.blocks:
                if block.id == self.get_block_name():
                    self.new_block(options, block)

        if not options.allow_failure and self._error:
            sys.exit(1)

        return results


class ImportDateHandler(BlockDateHandler):
    block_name = "import"
    command_name = "importdate"
    help = "Check if a import-blocks has a date comment"


class MovedDateHandler(BlockDateHandler):
    block_name = "moved"
    command_name = "moveddate"
    help = "Check if a moved-blocks has a date comment"
