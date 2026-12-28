"""A JSON Schema, read as definitions a page can set out."""

from collections.abc import Callable
from dataclasses import dataclass, field
import json
import re

from . import markdown

REF = "#/$defs/"
Link = Callable[[str], str]


@dataclass(frozen=True)
class Field:
    name: str
    required: bool
    description: str
    type: dict


@dataclass(frozen=True)
class Variant:
    tag: str
    value: str | None
    description: str
    fields: list[Field]
    type: dict | None


@dataclass(frozen=True)
class Definition:
    name: str
    description: str
    fields: list[Field] = field(default_factory=list)
    variants: list[Variant] = field(default_factory=list)
    type: dict | None = None


def _reference(node: dict) -> str | None:
    ref = node.get("$ref", "")
    if ref.startswith(REF):
        return ref[len(REF) :]
    if ref.endswith(".json"):
        return ref.rsplit("/", 1)[-1].removesuffix(".json")
    return None


def references(node: object) -> list[str]:
    """Every definition a node names, in the order it names them."""
    if isinstance(node, list):
        return [name for one in node for name in references(one)]
    if not isinstance(node, dict):
        return []
    own = _reference(node)
    rest = [name for key, value in node.items() if key != "$ref" for name in references(value)]
    return ([own] if own else []) + rest


def _bounds(node: dict) -> str:
    said = [node["format"]] if isinstance(node.get("format"), str) else []
    said += [f"≥ {node['minimum']}"] if "minimum" in node else []
    said += [f"≤ {node['maximum']}"] if "maximum" in node else []
    return f" ({markdown.escaped(', '.join(said))})" if said else ""


def _primitive(node: dict, name: str, link: Link) -> str:
    if name == "array":
        return f"array of {type_of(node.get('items') or {}, link)}"
    if name == "object" and isinstance(node.get("additionalProperties"), dict):
        return f"map of {type_of(node['additionalProperties'], link)}"
    return markdown.code(name)


def type_of(node: dict, link: Link) -> str:
    """What a node accepts, in words; `link` writes a definition's name."""
    ref = _reference(node)
    if ref:
        return link(ref)
    if "const" in node:
        return markdown.code(json.dumps(node["const"], ensure_ascii=False), cell=True)
    if isinstance(node.get("enum"), list):
        return " or ".join(
            markdown.code(json.dumps(one, ensure_ascii=False), cell=True) for one in node["enum"]
        )
    for key in ("anyOf", "oneOf"):
        if isinstance(node.get(key), list):
            return " or ".join(type_of(one, link) for one in node[key])
    if isinstance(node.get("allOf"), list) and len(node["allOf"]) == 1:
        return type_of(node["allOf"][0], link)
    declared = node.get("type")
    names = [declared] if isinstance(declared, str) else declared or []
    if not names:
        return "anything"
    return " or ".join(_primitive(node, name, link) for name in names) + _bounds(node)


def fields_of(node: dict) -> list[Field]:
    required = set(node.get("required", []))
    return [
        Field(name, name in required, one.get("description", ""), one)
        for name, one in node.get("properties", {}).items()
        if isinstance(one, dict)
    ]


def _variant(branch: dict) -> Variant:
    description = branch.get("description", "")
    if isinstance(branch.get("const"), str):
        return Variant("", branch["const"], description, [], None)
    if isinstance(branch.get("properties"), dict):
        tag, value = next(
            (
                (name, one["const"])
                for name, one in branch["properties"].items()
                if isinstance(one, dict) and isinstance(one.get("const"), str)
            ),
            ("", None),
        )
        kept = [one for one in fields_of(branch) if one.name != tag or value is None]
        return Variant(tag, value, description, kept, None)
    bare = {key: value for key, value in branch.items() if key != "description"}
    return Variant("", None, description, [], bare)


def definition_of(name: str, node: dict) -> Definition:
    """A definition: the fields it always has, and the branches it is one of."""
    description = node.get("description", "")
    branches = node.get("oneOf") or [
        one for one in node.get("anyOf", []) if any("description" in each for each in node["anyOf"])
    ]
    if branches or isinstance(node.get("properties"), dict):
        return Definition(name, description, fields_of(node), [_variant(one) for one in branches])
    bare = {key: value for key, value in node.items() if key != "description"}
    return Definition(name, description, type=bare)


def _field_lines(one: Field, link: Link, depth: int) -> list[str]:
    """A field as an item of a list, with the fields it holds itself beneath it."""
    what = markdown.in_item(one.description)
    shown = f"{'  ' * depth}- {markdown.code(one.name)}, {type_of(one.type, link)}"
    shown += "" if one.required else ", optional"
    lines = [f"{shown}: {what}" if what else shown]
    held = fields_of(one.type)
    if not held:
        return lines
    return lines + [line for each in held for line in _field_lines(each, link, depth + 1)]


def _in_cell(one: Field, link: Link) -> str:
    beneath = [
        re.sub(r"(?<!\\)\|", r"\\|", line.strip().removeprefix("- "))
        for each in fields_of(one.type)
        for line in _field_lines(each, link, 0)
    ]
    return "<br>".join(part for part in (markdown.in_cell(one.description), *beneath) if part)


def field_table(fields: list[Field], link: Link) -> str:
    """Fields as a table."""
    return markdown.table(
        ["Field", "Type", "Required", "What it is"],
        [
            [
                markdown.code(one.name, cell=True),
                type_of(one.type, link),
                "yes" if one.required else "no",
                _in_cell(one, link),
            ]
            for one in fields
        ],
    )


def _variant_lines(one: Variant, link: Link) -> list[str]:
    head = ""
    if one.type is not None:
        head = type_of(one.type, link)
    elif one.value is not None:
        named = json.dumps(one.value, ensure_ascii=False)
        head = markdown.code(f"{one.tag}: {named}" if one.tag else named)
    said = markdown.in_item(one.description)
    lines = [f"- {': '.join(part for part in (head, said) if part)}"]
    return lines + [line for each in one.fields for line in _field_lines(each, link, 1)]


def section(one: Definition, prefix: str, link: Link) -> str:
    """One definition under a heading other entries can link to."""
    parts = [f"### {markdown.code(one.name)} {{#{prefix}{one.name}}}"]
    parts.append(
        markdown.prose(one.description) or "The published file says nothing more about it."
    )
    if one.type is not None:
        parts.append(f"It is {type_of(one.type, link)}.")
    if one.fields:
        parts.append(field_table(one.fields, link))
    if one.variants:
        parts.append("With it, one of these:" if one.fields else "One of these:")
        parts.append("\n".join(line for each in one.variants for line in _variant_lines(each, link)))
    return "\n\n".join(parts)
