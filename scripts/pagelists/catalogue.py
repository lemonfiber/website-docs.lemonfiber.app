"""Each list a page can hold, by the name its place on the page gives it."""

from collections.abc import Callable
from dataclasses import dataclass

from . import markdown, schema
from .source import EXAMPLE, Files, Pin


class Empty(ValueError):
    """A list with nothing in it, or with something there are no words for."""


@dataclass(frozen=True)
class Asked:
    """What a place on a page asks for."""

    files: Files
    pin: Pin
    argument: str = ""


def _some(found: list, what: str) -> list:
    if not found:
        raise Empty(f"the published files hold no {what}")
    return found


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _registry(asked: Asked) -> dict:
    return asked.files.json("contract/codes.json")


def codes(asked: Asked) -> str:
    """Every code of one family, each under its own heading."""
    found = [one for one in _registry(asked)["codes"] if one["family"] == asked.argument]
    return "\n\n".join(
        "\n\n".join(
            [
                f"## {markdown.code(one['code'])}",
                f"**{_capital(one['severity'])}.** A run that raises it exits with `{one['exit']}`.",
                markdown.prose(one["meaning"], links=True),
                f"**What to do:** {markdown.prose(one['remedy'], links=True)}",
            ]
        )
        for one in _some(found, f"code of {asked.argument}")
    )


def families(asked: Asked) -> str:
    """Every family of codes, linked to its page."""
    read = _registry(asked)
    counted = [one["family"] for one in read["codes"]]
    return markdown.table(
        ["Family", "What it covers", "Codes"],
        [
            [
                f"[{markdown.code(one['prefix'])}](./codes/{one['prefix'].lower()}.mdx)",
                _capital(markdown.escaped(one["covers"])),
                str(counted.count(one["prefix"])),
            ]
            for one in _some(read["families"], "family of codes")
        ],
    )


def codes_with(asked: Asked) -> str:
    """The codes of one severity or one exit, in a sentence."""
    key, value = asked.argument.split("=", 1)
    found = [one["code"] for one in _registry(asked)["codes"] if str(one[key]) == value]
    *rest, last = [markdown.code(one) for one in _some(found, f"code with {asked.argument}")]
    return f"{', '.join(rest)} and {last}" if rest else last


def _kinds(files: Files) -> dict[str, dict]:
    """Every payload kind's schema, by its name."""
    index = files.json("contract/web-api/index.json")["kinds"]
    found = _some(sorted(index.items()), "payload kind")
    return {name: files.json(f"contract/web-api/{path}") for name, path in found}


def _definition(files: Files, name: str) -> dict:
    return files.json(f"contract/web-api/defs/{name}.json")


def _data(kind: dict) -> dict:
    return kind["properties"]["data"]


def _reached(files: Files, node: dict) -> list[str]:
    """Every definition `node` is built from, nearest first and each once."""
    queue, reached = schema.references(node), []
    for name in queue:
        if name not in reached:
            reached.append(name)
            queue.extend(schema.references(_definition(files, name)))
    return reached


def _to(prefix: str) -> Callable[[str], str]:
    return lambda name: f"[{markdown.code(name)}](#{prefix}{name})"


def _summary(files: Files, kind: dict) -> str:
    names = schema.references(_data(kind))
    source = _definition(files, names[0]) if names else _data(kind)
    return markdown.in_cell(source.get("description", "").split("\n\n", 1)[0])


def kinds(asked: Asked) -> str:
    """Every payload kind, and what its data is in a line."""
    return markdown.table(
        ["Kind", "In one line"],
        [
            [markdown.code(name), _summary(asked.files, kind)]
            for name, kind in _kinds(asked.files).items()
        ],
    )


def kind_count(asked: Asked) -> str:
    """How many payload kinds there are, less the number the argument names."""
    return str(len(_kinds(asked.files)) - int(asked.argument or 0))


def kind_fields(asked: Asked) -> str:
    """One kind's data, field by field, and every type it is built from."""
    kind = _kinds(asked.files).get(asked.argument)
    names = _reached(asked.files, _data(kind)) if kind else []
    prefix = f"{asked.argument}-"
    return "\n\n".join(
        schema.section(
            schema.definition_of(name, _definition(asked.files, name)), prefix, _to(prefix)
        )
        for name in _some(names, f"definition of {asked.argument}")
    )


TYPE_PAGES = ("a-c", "d-h", "i-o", "p", "q-r", "s", "t-z")


def _type_page(name: str) -> str:
    """The span of first letters whose page a type is set out on."""
    letter = name[0].lower()
    for span in TYPE_PAGES:
        if span[0] <= letter <= span[-1]:
            return span
    raise Empty(f"no page of types holds {name}")


def _type_link(name: str) -> str:
    return f"[{markdown.code(name)}](./types-{_type_page(name)}.mdx#type-{name})"


def payloads(asked: Asked) -> str:
    """Every kind with the type its data is."""
    return markdown.table(
        ["Kind", "What data holds"],
        [
            [markdown.code(name), schema.type_of(_data(kind), _type_link)]
            for name, kind in _kinds(asked.files).items()
        ],
    )


def types(asked: Asked) -> str:
    """Every type the payloads are built from whose name starts in the span asked for."""
    if asked.argument not in TYPE_PAGES:
        raise Empty(f"no page of types is called {asked.argument}")
    kinds_read = _kinds(asked.files).values()
    names = {name for kind in kinds_read for name in _reached(asked.files, _data(kind))}
    found = [name for name in names if _type_page(name) == asked.argument]
    return "\n\n".join(
        schema.section(
            schema.definition_of(name, _definition(asked.files, name)), "type-", _type_link
        )
        for name in sorted(
            _some(found, f"type from {asked.argument}"), key=lambda name: (name.lower(), name)
        )
    )


def envelope(asked: Asked) -> str:
    """The wrapper every payload arrives in, as every kind declares it."""
    each = [schema.fields_of(kind) for kind in _kinds(asked.files).values()]
    said = [{(one.name, one.required, one.description) for one in fields} for fields in each]
    shared = [
        one
        for one in each[0]
        if all((one.name, one.required, one.description) in fields for fields in said)
    ]
    return markdown.table(
        ["Field", "Type", "Required", "What it is"],
        [
            [
                markdown.code(one.name),
                "the payload `kind` names" if one.name == "data" else schema.type_of(one.type, _type_link),
                "yes" if one.required else "no",
                markdown.in_cell(one.description),
            ]
            for one in _some(shared, "field every kind shares")
        ],
    )


def manifest(asked: Asked) -> str:
    """Every field of a manifest, out of the schemas named, each root first."""
    names, prefix = asked.argument.split(" ", 1)
    read = [asked.files.json(f"contract/{name}") for name in names.split("+")]
    shared: dict[str, dict] = {}
    for one in read:
        for name, node in one.get("$defs", {}).items():
            if shared.setdefault(name, node) != node:
                raise Empty(f"{names} define {name} differently")
    found = [(one["title"], one) for one in read]
    found += [(name, shared[name]) for name in sorted(shared)]
    return "\n\n".join(
        schema.section(schema.definition_of(name, one), prefix, _to(prefix)) for name, one in found
    )


def capabilities(asked: Asked) -> str:
    """Every core capability, and what a claim of it is held to."""
    read = asked.files.json("contract/capability-vocabulary.json")
    parts = [f"Vocabulary generation {read['vocabulary_version']}."]
    for one in _some(read["capabilities"], "capability"):
        declared = _codes_in_a_row(one["declared_by"])
        parts += [
            f"### {markdown.code(one['name'])}",
            f"**{markdown.prose(one['summary'])}**",
            markdown.prose(one["contract"]),
            f"Declared by: {declared}" if declared else "Nothing bundled declares it.",
            "What a claim is held to:",
            "\n".join(
                f"- {markdown.code(probe['id'])}: {markdown.in_item(probe['title'])}, "
                f"{_presenting(probe)}. {markdown.in_item(probe['why'])}"
                for probe in one["probes"]
            ),
        ]
    return "\n\n".join(parts)


def _presenting(probe: dict) -> str:
    if probe["credential"] == "operator":
        return "with the operator's credential"
    return "presenting nothing"


def capability_count(asked: Asked) -> str:
    """How many core capabilities the vocabulary holds."""
    return str(len(asked.files.json("contract/capability-vocabulary.json")["capabilities"]))


def _codes_in_a_row(names: list[str]) -> str:
    return ", ".join(markdown.code(name) for name in names)


def points(asked: Asked) -> str:
    """Every extension point, and the row it takes."""
    parts = []
    for one in _some(asked.files.json("contract/extension-points.json")["points"], "point"):
        row = one["row"]
        facts = [
            f"**A plugin declares:** {markdown.code(one['requires'])}",
            f"**It lands in:** {markdown.in_item(one['register'])}",
            f"**It is run by:** {markdown.in_item(one['engine'])}",
            f"**Every row carries:** {_codes_in_a_row(row['required'])}",
        ]
        if row.get("optional"):
            facts.append(f"**A row may carry:** {_codes_in_a_row(row['optional'])}")
        for name, bound in row.get("bounds", {}).items():
            facts.append(
                f"{markdown.code(name)} runs from {bound['min']} to {bound['max']}, and is "
                f"{bound['default']} when a row leaves it out"
            )
        for name, values in row.get("enums", {}).items():
            facts.append(f"{markdown.code(name)} is one of {_codes_in_a_row(values)}")
        held = _codes_in_a_row(one["occupied"])
        parts += [
            f"### {markdown.code(one['name'])}",
            markdown.prose(one["summary"]),
            "\n".join(f"- {fact}" for fact in facts),
            f"Ids the bundled rows already hold: {held}. One that ends in a point holds "
            "every id under it."
            if held
            else "No bundled row holds an id here.",
        ]
    return "\n\n".join(parts)


GRADES = {
    "critical": ("Critical", "Failure has consequences outside the machine"),
    "core": ("Core", "The stack cannot do its job without it"),
    "important": ("Important", "The household notices immediately"),
    "enhancing": ("Enhancing", "Something works less well"),
    "optional": ("Optional", "Convenience only"),
}
REACH = {
    "loopback": "This machine only",
    "lan": "The household's network",
    "proxied": "The household's network, by name through the stack's proxy",
}


@dataclass(frozen=True)
class Service:
    """One service of the stack, as its plugin's manifest and its pin describe it."""

    name: str
    does: str
    without: str
    profile: str
    port: int | None
    bind: str | None
    criticality: str


def _bundle(files: Files) -> dict:
    return files.toml("bundle/bundle.toml")


def _service(files: Files, pin: dict) -> Service:
    read = files.toml(f"bundle/plugins/{pin['id']}/plugin.toml")
    own = next((one for one in read.get("service", []) if one["id"] == pin["id"]), None)
    if own is None:
        raise Empty(f"the plugin {pin['id']} declares no service of its own name")
    plugin = read["plugin"]
    return Service(
        name=plugin["name"],
        does=plugin["description"],
        without=plugin["without_it"],
        profile=pin["profile"],
        port=own.get("port"),
        bind=own.get("bind"),
        criticality=own["criticality"],
    )


def _services(files: Files) -> list[Service]:
    """The stack's services, one for each plugin the bundle pins."""
    return _some([_service(files, pin) for pin in _bundle(files).get("plugin", [])], "service")


def _named(found: list[Service]) -> str:
    return ", ".join(markdown.escaped(one.name) for one in found)


def services(asked: Asked) -> str:
    """Every service: what it does, what its absence costs, and the form that starts the
    fewest services with it among them."""
    every = _services(asked.files)
    sizes = [
        (sum(one.profile in form["profiles"] for one in every), at, form)
        for at, form in enumerate(_bundle(asked.files).get("form", []))
    ]

    def smallest(profile: str) -> str:
        fits = [(size, at, form["id"]) for size, at, form in sizes if profile in form["profiles"]]
        return markdown.code(min(fits)[2]) if fits else ""

    return markdown.table(
        ["Service", "What it does", "Without it", "Smallest form"],
        [
            [
                markdown.escaped(one.name),
                markdown.in_cell(one.does),
                markdown.in_cell(one.without),
                smallest(one.profile),
            ]
            for one in every
        ],
    )


def _reach(service: Service) -> str:
    if service.port is None or service.bind is None:
        return "Publishes no port"
    if service.bind not in REACH:
        raise Empty(f"no words for where {service.name} is reached from: {service.bind}")
    return REACH[service.bind]


def listening(asked: Asked) -> str:
    """Where each service answers, and who can reach it there."""
    return markdown.table(
        ["Service", "Port", "Reached from"],
        [
            [markdown.escaped(one.name), f"`{one.port}`" if one.port else "", _reach(one)]
            for one in _services(asked.files)
        ],
    )


def grades(asked: Asked) -> str:
    """How much each service failing matters."""
    every = _services(asked.files)
    for one in every:
        if one.criticality not in GRADES:
            raise Empty(f"no words for how much {one.name} matters: {one.criticality}")
    return markdown.table(
        ["Grade", "Meaning", "Services"],
        [
            [name, meaning, _named([one for one in every if one.criticality == grade])]
            for grade, (name, meaning) in GRADES.items()
        ],
    )


def profiles(asked: Asked) -> str:
    """Every profile, with the services that carry it."""
    every = _services(asked.files)
    return markdown.table(
        ["Profile", "What it covers", "Services"],
        [
            [
                markdown.code(one["id"]),
                markdown.escaped(one["description"]),
                _named([each for each in every if each.profile == one["id"]]),
            ]
            for one in _some(_bundle(asked.files).get("profile", []), "profile")
        ],
    )


def forms(asked: Asked) -> str:
    """Every form, with the profiles it is made of."""
    return markdown.table(
        ["Form", "What it is for", "Profiles it expands to"],
        [
            [
                markdown.code(one["id"]),
                markdown.escaped(one["description"]),
                _codes_in_a_row(one["profiles"]),
            ]
            for one in _some(_bundle(asked.files).get("form", []), "form")
        ],
    )


def example(asked: Asked) -> str:
    """A service's file, from the stack directory lemonfiber's own tests read."""
    return markdown.fenced(asked.files.text(EXAMPLE), "toml")


def release(asked: Asked) -> str:
    """The release the lists are read from."""
    at = f"https://github.com/lemonfiber/lemonfiber/tree/{asked.pin.commit}"
    return f"lemonfiber {asked.pin.version}, at [`{asked.pin.commit[:7]}`]({at})"


LISTS: dict[str, Callable[[Asked], str]] = {
    "codes": codes,
    "families": families,
    "codes-with": codes_with,
    "kinds": kinds,
    "kind-count": kind_count,
    "kind-fields": kind_fields,
    "payloads": payloads,
    "types": types,
    "envelope": envelope,
    "manifest": manifest,
    "capabilities": capabilities,
    "capability-count": capability_count,
    "extension-points": points,
    "services": services,
    "listening": listening,
    "grades": grades,
    "profiles": profiles,
    "forms": forms,
    "example": example,
    "release": release,
}
