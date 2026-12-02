"""Keep parser-specific serialization and source positions in one place."""

from collections import Counter

import hcl2
from lark import Tree


def syntax_tree(text: str) -> Tree:
    return hcl2.parses_to_tree(text.replace("\r\n", "\n"))


def body_blocks(body: Tree) -> list[Tree]:
    return [
        node
        for node in body.children
        if isinstance(node, Tree) and node.data == "block"
    ]


def _add_block_locations(body: Tree, data: dict) -> None:
    # HCL 8 serializes blocks by type but does not emit the legacy line
    # metadata. Match each occurrence to its syntax node in source order.
    seen = Counter()
    for block in body_blocks(body):
        kind = str(block.children[0].children[0])
        content = data[kind][seen[kind]]
        seen[kind] += 1
        label_count = 0
        for child in block.children[1:]:
            if not isinstance(child, Tree) or child.data == "body":
                break
            label_count += 1
        for _ in range(label_count):
            if len(content) != 1:
                raise ValueError(
                    f"Unexpected HCL block labels at line {block.meta.line}"
                )
            content = next(iter(content.values()))
        if not isinstance(content, dict):
            raise ValueError(f"Unexpected HCL block body at line {block.meta.line}")
        nested = next(
            child
            for child in block.children
            if isinstance(child, Tree) and child.data == "body"
        )
        _add_block_locations(nested, content)
        content["__start_line__"] = block.meta.line
        content["__end_line__"] = block.meta.end_line


def parse_hcl(text: str) -> dict:
    """Parse HCL into the project's existing block dictionary representation."""
    tree = syntax_tree(text)
    data = hcl2.serialize(
        hcl2.transform(tree, discard_comments=True),
        serialization_options=hcl2.SerializationOptions(
            with_comments=False,
            explicit_blocks=False,
            strip_string_quotes=True,
        ),
    )
    _add_block_locations(tree.children[0], data)
    return data
