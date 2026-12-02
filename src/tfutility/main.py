# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import logging
import sys
from collections import namedtuple

import argcomplete
from lark.exceptions import LarkError

import tfutility
from tfutility.controllers.blockdate import ImportDateHandler, MovedDateHandler
from tfutility.controllers.check import CheckHandler
from tfutility.controllers.forcedremotesource import ForcedRemoteSourceHandler
from tfutility.controllers.inventory import InventoryHandler
from tfutility.controllers.sourceswap import SourceSwapHandler

HandlerInfo = namedtuple("HandlerInfo", ("handler_cls", "handler_obj", "init_parser"))

log = logging.getLogger("tfutility")


class TfUtility:
    """TfUtility Initial class. This class initializes all CLI arguments"""

    # List of all Available CLI Handlers
    handlers = [
        ForcedRemoteSourceHandler,
        ImportDateHandler,
        MovedDateHandler,
        SourceSwapHandler,
        CheckHandler,
        InventoryHandler,
    ]

    def __init__(self):
        self.commands = {}

    def _init_handlers(self, parser: argparse.ArgumentParser):
        """Initialize all cli argparse commands

        :type parser: argparse.ArgumentParser
        :param parser: the main argparser
        """
        subparser = parser.add_subparsers(dest="command")

        for handler_cls in self.__class__.handlers:
            handler = handler_cls(self, parser)
            cmd_parser = handler._init(parser, subparser)
            handler.add_arguments(cmd_parser)
            self.commands[handler.command_name] = HandlerInfo(
                handler_cls, handler, cmd_parser
            )

    def get_logger(self) -> logging.Logger:
        """Get logger instance

        :return: the logger instance
        :rtype: logging.Logger
        """
        return log

    def add_arguments(self, parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        """Add global arguments to the parser

        :param parser: the main argparser
        :type parser: argparse.ArgumentParser
        :return: the main argparser with attached global arguments
        """
        parser.add_argument("--verbose", "-v", action="count", default=1)
        parser.add_argument("-V", "--version", action="store_true")
        return parser

    def _handle(self, options: argparse.Namespace):
        """Handle the cli arguments

        :param options: the parsed cli arguments
        :type options: argparse.Namespace
        """

        options.verbose = max(logging.DEBUG, 30 - 10 * options.verbose)
        logging.basicConfig(
            level=options.verbose,
            format="%(asctime)s %(levelname)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        if options.version:
            print(tfutility.__version__)
            sys.exit(0)
            return

        handler = self.commands.get(options.command)
        if handler is None:
            log.error("tfutility: missing command")
            sys.exit(2)
            return
        previous_level = log.level
        try:
            if getattr(options, "silent", False):
                log.setLevel(logging.CRITICAL + 1)
            handler.handler_obj.handle(options)
        except (OSError, ValueError, LarkError) as exc:
            log.error("%s", exc)
            sys.exit(2)
        finally:
            log.setLevel(previous_level)

    def _init_parser(self) -> argparse.ArgumentParser:
        """Create the main Parser with all subparsers arguments"""
        parser = argparse.ArgumentParser()
        parser = self.add_arguments(parser)
        self._init_handlers(parser)
        return parser

    def do(self):
        """Execute command execution"""
        parser = self._init_parser()
        argcomplete.autocomplete(parser)
        options = parser.parse_args()
        self._handle(options)


def _get_parser_only() -> argparse.ArgumentParser:
    """
    returns only the initialized parser
    """
    app = TfUtility()
    return app._init_parser()


def main():
    app = TfUtility()
    app.do()


if __name__ == "__main__":
    main()
