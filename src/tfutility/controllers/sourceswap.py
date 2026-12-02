import difflib
import enum
import json
import sys

from tfutility.core.base import Command
from tfutility.core.hcl import parse_hcl
from tfutility.core.tffile import TfFile
from tfutility.core.tfpaths import TfPaths


class SWITCH_DIRECTION(enum.Enum):
    TO_LOCAL = 1
    TO_REMOTE = 2


VERSION_COMMENT = "# tfutility:version-comment "


class SourceSwapHandler(TfPaths, Command):
    command_name = "sourceswap"
    help = "Switch decorated module sources between local and remote paths"

    def add_arguments(self, parser):
        parser = super().add_arguments(parser)
        parser.add_argument(
            "-s",
            "--switch-to",
            choices=["l", "r", "local", "remote"],
            required=True,
            help="Target module source",
        )
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument(
            "--dry-run", action="store_true", help="Show changes without writing"
        )
        mode.add_argument(
            "--check",
            action="store_true",
            help="Exit 1 if changes are needed; never write",
        )
        mode.add_argument(
            "--diff", action="store_true", help="Show a unified diff without writing"
        )
        return parser

    @staticmethod
    def _attribute_edits(text, syntax, dec, direction):
        body = next(
            child for child in syntax.children if getattr(child, "data", None) == "body"
        )
        attrs = {}
        for node in body.children:
            if getattr(node, "data", None) == "attribute":
                key = str(node.children[0].children[0])
                if key in attrs and key in ("source", "version"):
                    raise ValueError(f"Duplicate module attribute: {key}")
                attrs[key] = node
        source = attrs.get("source")
        if source is None:
            raise ValueError("Module has no source attribute")
        version = attrs.get("version")
        remote = direction is SWITCH_DIRECTION.TO_REMOTE
        target = dec.parameter("remote_source" if remote else "local_source")
        edits = []

        def replace_value(node, value):
            expression = node.children[-1]
            edits.append(
                (
                    expression.meta.start_pos,
                    expression.meta.end_pos,
                    json.dumps(value, ensure_ascii=False),
                )
            )

        replace_value(source, target)
        if remote:
            target_version = dec.parameter("remote_version")
            if version is not None:
                replace_value(version, target_version)
            else:
                markers = [
                    token
                    for node in body.children
                    if getattr(node, "data", None) == "new_line_or_comment"
                    for token in node.children
                    if str(token).startswith(VERSION_COMMENT)
                ]
                if len(markers) > 1:
                    raise ValueError("Multiple saved version comments")
                if markers:
                    marker = markers[0]
                    saved = str(marker).rstrip("\n")[len(VERSION_COMMENT) :]
                    if not saved.lstrip().startswith(("#", "//")):
                        raise ValueError("Invalid saved version comment")
                    value = (
                        f"version = {json.dumps(target_version, ensure_ascii=False)}"
                    )
                    edits.append(
                        (marker.start_pos, marker.end_pos, value + saved + "\n")
                    )
                    return edits
                pos = source.meta.start_pos
                line_start = text.rfind("\n", 0, pos) + 1
                prefix = text[line_start:pos]
                newline = "\r\n" if "\r\n" in text else "\n"
                indent = prefix if not prefix.strip() else "  "
                value = f"version = {json.dumps(target_version, ensure_ascii=False)}"
                insertion = value + newline + indent
                if prefix.strip():
                    insertion = newline + indent + insertion
                edits.append((pos, pos, insertion))
        elif version is not None:
            start, end = version.meta.start_pos, version.meta.end_pos
            line_start = text.rfind("\n", 0, start) + 1
            line_end = text.find("\n", end)
            tail = text[end : line_end if line_end != -1 else len(text)]
            if (
                tail.lstrip().startswith(("#", "//"))
                and not text[line_start:start].strip()
            ):
                edits.append((start, end, VERSION_COMMENT))
                return edits
            if (
                line_end != -1
                and not text[line_start:start].strip()
                and not text[end:line_end].strip()
            ):
                start, end = line_start, line_end + 1
            edits.append((start, end, ""))
        return edits

    def plan(self, file, direction):
        edits = []
        normalized = file.original_text.replace("\r\n", "\n")
        syntax_by_line = {node.meta.line: node for node in file.syntax_blocks()}
        for block in file.get_blocks_with_decorator(self.get_command_name()):
            dec = block.get_decorator(self.get_command_name())
            if not all(
                dec.parameter(key)
                for key in ("remote_source", "remote_version", "local_source")
            ):
                raise ValueError(
                    f"{file.path}:{block.start}: Decorator requires the parameters remote_source, remote_version, local_source"
                )
            if not block.id.startswith("module."):
                raise ValueError(
                    f"{file.path}:{block.start}: sourceswap is only allowed on module blocks"
                )
            try:
                edits.extend(
                    self._attribute_edits(
                        normalized, syntax_by_line[block.start], dec, direction
                    )
                )
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{file.path}:{block.start}: {exc}") from exc
        text = file.original_text
        # Map normalized parser positions back to the original newline sequences.
        offsets = [0]
        raw_pos = 0
        while raw_pos < len(text):
            raw_pos += 2 if text.startswith("\r\n", raw_pos) else 1
            offsets.append(raw_pos)
        for start, end, replacement in sorted(edits, reverse=True):
            if "\r\n" in file.original_text:
                replacement = replacement.replace("\n", "\r\n")
            text = text[: offsets[start]] + replacement + text[offsets[end] :]
        parse_hcl(text)
        return text

    def handle(self, options):
        direction = (
            SWITCH_DIRECTION.TO_LOCAL
            if options.switch_to in ("l", "local")
            else SWITCH_DIRECTION.TO_REMOTE
        )
        plans = []
        try:
            for path in self.get_file_list(options.paths):
                file = TfFile(path)
                text = self.plan(file, direction)
                if text != file.original_text:
                    if path.is_symlink() and not (
                        options.dry_run or options.diff or options.check
                    ):
                        raise ValueError(f"Refusing to rewrite symbolic link: {path}")
                    plans.append((file, text))
        except ValueError as exc:
            self.get_logger().error("%s", exc)
            sys.exit(1)

        for file, text in plans:
            if options.diff or options.dry_run:
                sys.stdout.writelines(
                    difflib.unified_diff(
                        file.original_text.splitlines(keepends=True),
                        text.splitlines(keepends=True),
                        fromfile=str(file.path),
                        tofile=str(file.path),
                    )
                )
            elif options.check:
                self.get_logger().warning("Source change needed: %s", file.path)
            else:
                file.write_text(text)
        if options.check and plans:
            sys.exit(1)
