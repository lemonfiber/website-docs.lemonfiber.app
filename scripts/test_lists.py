"""The generator of the lists, and what its check refuses."""

import json
import re
import unittest

import lists
import propose_newest
from pagelists import catalogue, markdown, pages, schema, source

AWKWARD = "a|b <c> {d} `e|{f}<g>` [h](i) *j* _k_ \\ &amp; #1"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
PIN = source.Pin("1.2.3", COMMIT)
READER = pages.Reader("2026-01-02", frozenset({"cardgrid", "linkcard"}), 3_000)
CODE = {
    "code": "DISK-1",
    "family": "DISK",
    "severity": "error",
    "exit": 1,
    "meaning": f"It is full: {AWKWARD}",
    "remedy": "Read [the page](https://lemonfiber.app/docs/x).",
}
FAMILY = {"prefix": "DISK", "covers": "the disk"}


def files(**held: str) -> source.Files:
    registry = json.dumps({"families": [FAMILY], "codes": [CODE], "retired": []})
    texts = {
        "contract/codes.json": registry,
        "contract/web-api/index.json": json.dumps({"kinds": {"line": "kinds/line.json"}}),
        "contract/web-api/kinds/line.json": '{"properties": {"data": {"type": "string"}}}',
    } | held
    return source.Files({path: text.encode() for path, text in texts.items()})


def written(asked: str, held: source.Files | None = None) -> str:
    return lists.writer(held or files(), PIN)(asked)


def page(asked: str = "codes DISK") -> str:
    empty = f"---\ntitle: Disk\n---\n\n{{/* list: {asked} */}}\n{{/* end of list */}}\n"
    return pages.filled(empty, written)


def refused(held: dict[str, str]) -> list[str]:
    return lists.refused(held, files(), PIN, READER)


GOOD = {"fixing/codes/disk.mdx": page()}


class Escaping(unittest.TestCase):
    def test_every_sign_that_means_something_is_escaped_in_prose(self) -> None:
        self.assertEqual(
            markdown.prose(AWKWARD),
            r"a\|b \<c\> \{d\} `e|{f}<g>` h j \_k\_ \\ \&amp; \#1",
        )

    def test_a_cell_escapes_a_pipe_inside_code_too(self) -> None:
        self.assertEqual(
            markdown.in_cell(AWKWARD),
            r"a\|b \<c\> \{d\} `e\|{f}<g>` h j \_k\_ \\ \&amp; \#1",
        )

    def test_a_table_keeps_its_cells_apart(self) -> None:
        row = markdown.table(["One", "Two"], [[markdown.in_cell(AWKWARD), "last"]]).splitlines()[2]
        self.assertEqual(len(re.split(r"(?<!\\)\|", row)), 4)

    def test_a_paragraph_that_starts_as_a_block_does_is_kept_a_paragraph(self) -> None:
        for given, shown in (("- a", r"\- a"), ("1. a", r"1\. a"), (":::note", r"\:::note")):
            self.assertEqual(markdown.prose(given), shown)

    def test_a_paragraph_that_starts_as_code_does_is_refused(self) -> None:
        with self.assertRaises(markdown.Unwritable):
            markdown.prose("import it first")

    def test_code_that_holds_marks_is_fenced_by_more(self) -> None:
        self.assertEqual(markdown.code("a`b"), "``a`b``")
        self.assertEqual(markdown.code("`a`"), "`` `a` ``")
        self.assertEqual(markdown.fenced("```\n", "toml"), "````toml\n```\n````")

    def test_paragraphs_stay_apart_and_a_cell_breaks_between_them(self) -> None:
        self.assertEqual(markdown.prose("a\nb\n\nc"), "a b\n\nc")
        self.assertEqual(markdown.in_cell("a\nb\n\nc"), "a b<br>c")
        self.assertEqual(markdown.in_item("a\n\nc"), "a c")

    def test_an_address_that_is_no_link_is_code(self) -> None:
        given = "Write ssh://user@host:port, or see [it](https://lemonfiber.app/docs/x)."
        shown = "Write `ssh://user@host:port`, or see [it](https://lemonfiber.app/docs/x)."
        self.assertEqual(markdown.prose(given, links=True), shown)
        self.assertEqual(markdown.in_cell("At http://a_b:1/?c=*d*."), "At `http://a_b:1/?c=*d*`.")

    def test_a_reference_to_the_source_keeps_only_its_name(self) -> None:
        self.assertEqual(markdown.prose("See [`Self::a`] and [`b`](crate::b)."), "See `Self::a` and `b`.")

    def test_marks_around_code_are_a_pair(self) -> None:
        self.assertEqual(markdown.prose("**`0` means *a `b`*** or 2 * 3"), "`0` means a `b` or 2 \\* 3")

    def test_what_is_written_holds_nothing_the_reader_would_drop(self) -> None:
        self.assertEqual(pages.unshown("a.mdx", page(), READER), [])


class Lists(unittest.TestCase):
    def test_a_code_stands_under_its_own_heading_with_its_link(self) -> None:
        said = written("codes DISK")
        self.assertTrue(said.startswith("## `DISK-1`\n\n**Error.** A run that raises it exits with `1`."))
        self.assertTrue(said.endswith("Read [the page](https://lemonfiber.app/docs/x)."))

    def test_the_families_and_the_codes_of_a_kind(self) -> None:
        self.assertIn("| [`DISK`](./codes/disk.mdx) | The disk | 1 |", written("families"))
        self.assertEqual(written("codes-with severity=error"), "`DISK-1`")

    def test_a_list_with_nothing_in_it_is_refused(self) -> None:
        for asked in ("codes NONE", "codes-with exit=9", "types p-9", "nothing"):
            with self.assertRaises(catalogue.Empty):
                written(asked)

    def test_a_type_is_said_in_words(self) -> None:
        def link(name: str) -> str:
            return f"<{name}>"

        for node, said in (
            ({"type": ["string", "null"]}, "`string` or `null`"),
            ({"type": "array", "items": {"$ref": "../defs/One.json"}}, "array of <One>"),
            ({"type": "object", "additionalProperties": {"$ref": "#/$defs/Two"}}, "map of <Two>"),
            ({"type": "integer", "format": "uint8", "maximum": 255}, "`integer` (uint8, ≤ 255)"),
            ({"enum": ["a", "b|c"]}, '`"a"` or `"b\\|c"`'),
            ({}, "anything"),
        ):
            self.assertEqual(schema.type_of(node, link), said)

    def test_a_choice_is_told_apart_by_its_tag(self) -> None:
        tagged = {"properties": {"state": {"const": "on"}, "at": {"type": "string"}}, "required": ["at"]}
        one = schema.definition_of("Way", {"oneOf": [tagged, {"const": "off", "description": "Off."}]})
        said = schema.section(one, "type-", str)
        self.assertTrue(said.startswith("### `Way` {#type-Way}\n"))
        self.assertIn('- `state: "on"`\n  - `at`, `string`\n- `"off"`: Off.', said)

    def test_a_choice_keeps_the_fields_every_branch_has(self) -> None:
        node = {"properties": {"image": {"type": "string"}}, "oneOf": [{"const": "on"}]}
        said = schema.section(schema.definition_of("Based", node), "type-", str)
        self.assertIn("| `image` | `string` | no |  |\n\nWith it, one of these:\n\n- `\"on\"`", said)

    def test_a_choice_of_types_keeps_what_each_is(self) -> None:
        node = {"anyOf": [{"type": "integer", "description": "A number."}, {"type": "boolean"}]}
        said = schema.section(schema.definition_of("Value", node), "type-", str)
        self.assertTrue(said.endswith("One of these:\n\n- `integer`: A number.\n- `boolean`"))

    def test_a_field_that_holds_fields_shows_them(self) -> None:
        inner = {"properties": {"why": {"type": "string", "description": "Why `a|b`."}}, "type": "object"}
        branch = {"properties": {"refused": inner}, "required": ["refused"]}
        for node, shown in (
            ({"oneOf": [branch]}, "  - `refused`, `object`\n    - `why`, `string`, optional: Why `a|b`."),
            (branch, "| `refused` | `object` | yes | `why`, `string`, optional: Why `a\\|b`. |"),
        ):
            said = schema.section(schema.definition_of("One", node), "type-", str)
            self.assertTrue(said.endswith(shown), said)

    def test_a_schema_that_refers_to_itself_is_set_out_once(self) -> None:
        inner = {"properties": {"parent": {"$ref": "../defs/Node.json", "description": "Above."}}}
        node = {"properties": {"held": inner}, "oneOf": [{"properties": {"held": inner}}]}
        said = schema.section(schema.definition_of("Node", node), "type-", str)
        self.assertEqual(said.count("`parent`, Node, optional: Above."), 2)

        index = json.dumps({"kinds": {"tree": "kinds/tree.json"}})
        data = json.dumps({"properties": {"data": {"$ref": "../defs/Node.json"}}})
        held = files(
            **{
                "contract/web-api/index.json": index,
                "contract/web-api/kinds/tree.json": data,
                "contract/web-api/defs/Node.json": json.dumps(node),
            }
        )
        self.assertEqual(written("types n", held).count("### `Node`"), 1)

    def test_types_are_split_over_as_many_pages_as_their_lines_need(self) -> None:
        many = {f"T{at:03}": {"description": "One.\n\nTwo.\n\nThree."} for at in range(400)}
        root = {"properties": {name: {"$ref": f"{name}.json"} for name in many} | {"z": {"$ref": "Z.json"}}}
        held = files(
            **{
                "contract/web-api/index.json": json.dumps({"kinds": {"root": "kinds/root.json"}}),
                "contract/web-api/kinds/root.json": json.dumps({"properties": {"data": root}}),
                "contract/web-api/defs/Z.json": json.dumps({"$ref": "T399.json"}),
            }
            | {f"contract/web-api/defs/{name}.json": json.dumps(node) for name, node in many.items()}
        )
        should = lists.standing({"api/types/gone.mdx": ""}, held)
        self.assertEqual(
            list(should), [f"api/types/{page}.mdx" for page in ("t-1", "t-2", "t-3", "t-4", "t-5", "z")]
        )
        made = lists.rewritten(should, held, PIN)
        for name, page in made.items():
            self.assertLessEqual(page.count("\n"), pages.LINES, name)
        self.assertEqual(sum(page.count("\n### `T") for page in made.values()), 400)
        self.assertIn("(./t-5.mdx#type-T399)", made["api/types/z.mdx"])
        self.assertIn("- [T, part 5](./types/t-5.mdx): ", written("type-pages", held))

    def test_a_service_is_what_its_plugin_and_its_pin_say(self) -> None:
        bundle = (
            '[[profile]]\nid = "tv"\ndescription = "TV"\n'
            '[[form]]\nid = "all"\ndescription = "All"\nprofiles = ["tv"]\n'
            '[[plugin]]\nid = "sonarr"\nprofile = "tv"\n'
        )
        plugin = (
            '[plugin]\nname = "Sonarr"\ndescription = "Files | series"\nwithout_it = "None"\n'
            '[[service]]\nid = "sonarr"\nport = 8989\nbind = "loopback"\ncriticality = "core"\n'
        )
        held = files(**{"bundle/bundle.toml": bundle, "bundle/plugins/sonarr/plugin.toml": plugin})
        self.assertIn("| Sonarr | Files \\| series | None | `all` |", written("services", held))
        self.assertIn("| Sonarr | `8989` | This machine only |", written("listening", held))
        self.assertIn("| Core | The stack cannot do its job without it | Sonarr |", written("grades", held))
        self.assertIn("| `tv` | TV | Sonarr |", written("profiles", held))
        self.assertIn("| `all` | All | `tv` |", written("forms", held))


class Refusing(unittest.TestCase):
    def test_a_sound_page_passes(self) -> None:
        self.assertEqual(refused(GOOD), [])

    def test_a_component_the_site_does_not_show_is_refused_and_named(self) -> None:
        found = refused(GOOD | {"a.mdx": "One.\n\n<CardGrid>\n<Services />\n</CardGrid>\n"})
        self.assertEqual(len(found), 1)
        self.assertIn("a.mdx:4: lemonfiber.app/docs shows no <Services>", found[0])
        self.assertIn("if it is out of date", found[0])
        self.assertIn("on 2026-01-02", found[0])

    def test_a_name_in_code_or_escaped_is_no_component(self) -> None:
        held = "`<NAME>` \\<b\\>\n\n```sh\nrun <PATH> {x}\n```\n\n    {/* <Gone /> */}\n"
        self.assertEqual(refused(GOOD | {"a.mdx": held}), [])

    def test_code_on_a_page_is_refused(self) -> None:
        self.assertIn("runs no code", refused(GOOD | {"a.mdx": "It holds {count} codes.\n"})[0])
        self.assertEqual(refused(GOOD | {"a.mdx": "## One {#one}\n"}), [])

    def test_a_list_changed_by_hand_is_refused(self) -> None:
        held = {"fixing/codes/disk.mdx": page().replace("**Error.**", "**Warning.**")}
        self.assertIn("a list differs from lemonfiber 1.2.3", refused(held)[0])

    def test_an_empty_list_is_refused(self) -> None:
        empty = page().split("*/}", 1)[0] + "*/}\n{/* end of list */}\n"
        self.assertIn("a list differs", refused({"fixing/codes/disk.mdx": empty})[0])
        gone = "{/* list: codes GONE */}\n{/* end of list */}\n"
        self.assertIn("a.mdx: the published files hold no code of GONE", refused(GOOD | {"a.mdx": gone})[0])

    def test_a_family_without_a_page_is_refused(self) -> None:
        for held in ({}, {"fixing/codes/disk.mdx": "It is full.\n"}):
            self.assertIn("raises codes of the family DISK", refused(held)[0])

    def test_a_place_that_is_not_closed_is_refused(self) -> None:
        for held in ("{/* list: families */}\n", "{/* end of list */}\n"):
            self.assertIn("without the other", refused(GOOD | {"a.mdx": held})[0])

    def test_a_page_the_site_would_leave_out_for_its_length_is_refused(self) -> None:
        self.assertIn("leaves out a page", refused(GOOD | {"a.md": "a" * 3_001})[0])

    def test_a_page_the_shared_gates_would_refuse_for_its_lines_is_refused(self) -> None:
        self.assertEqual(refused(GOOD | {"a.md": "a\n" * 1_000}), [])
        self.assertIn("a.md: 1001 lines", refused(GOOD | {"a.md": "a\n" * 1_001})[0])

    def test_a_page_the_generator_no_longer_writes_is_refused(self) -> None:
        self.assertIn("set of pages is another now", refused(GOOD | {"api/types/x.mdx": "One.\n"})[0])

    def test_writing_twice_changes_nothing(self) -> None:
        self.assertEqual(pages.filled(page(), written), page())
        self.assertEqual(
            pages.filled("Of {/* list: codes-with exit=1 */}{/* end of list */}.", written),
            "Of {/* list: codes-with exit=1 */}`DISK-1`{/* end of list */}.",
        )


class Pinning(unittest.TestCase):
    def test_a_pin_is_a_version_and_a_full_commit(self) -> None:
        self.assertEqual(source.pinned(source.written(PIN)), PIN)
        for text in ("", 'version = "1.2.3"\ncommit = "v1.2.3"\n', f'version = "main"\ncommit = "{COMMIT}"\n'):
            with self.assertRaises(source.Unreadable):
                source.pinned(text)

    def test_a_tag_is_read_as_the_commit_it_names(self) -> None:
        other = "f" * 40
        annotated = f"{other}\trefs/tags/v1.2.3\n{COMMIT}\trefs/tags/v1.2.3^{{}}\n"
        self.assertEqual(source.named("1.2.3", annotated), COMMIT)
        self.assertEqual(source.named("1.2.3", f"{COMMIT}\trefs/tags/v1.2.3\n"), COMMIT)
        for said in ("", f"{COMMIT}\trefs/tags/v1.2.30\n"):
            with self.assertRaises(source.Unreadable):
                source.named("1.2.3", said)

    def test_a_version_is_never_read_as_an_option(self) -> None:
        with self.assertRaises(source.Unreadable):
            source.released("--upload-pack=x")

    def test_only_a_newer_release_moves_the_pin(self) -> None:
        self.assertEqual(propose_newest.ahead("v1.10.0\n", "1.9.9"), "1.10.0")
        self.assertEqual(propose_newest.ahead("v1.9.9", "1.9.9"), "")
        self.assertEqual(propose_newest.ahead("v1.9.8", "1.9.9"), "")
        with self.assertRaises(propose_newest.Refused):
            propose_newest.ahead("v1.10.0-rc.1", "1.9.9")

    def test_a_proposal_moves_only_the_pin_and_the_pages(self) -> None:
        moved = " M scripts/lemonfiber.toml\n M src/content/docs/a.mdx\n"
        self.assertEqual(
            propose_newest.changed(moved), ["scripts/lemonfiber.toml", "src/content/docs/a.mdx"]
        )
        for how in ("??", " D", " M"):
            split = f"{how} src/content/docs/api/types/p-1.mdx\n"
            self.assertEqual(propose_newest.changed(split), ["src/content/docs/api/types/p-1.mdx"])
        for line in (" M scripts/lists.py\n", "?? src/content/docs/b.mdx\n", " D src/content/docs/b.mdx\n"):
            with self.assertRaises(propose_newest.Refused):
                propose_newest.changed(line)

    def test_a_proposal_merges_itself_only_behind_the_check_on_its_lists(self) -> None:
        held = {"protection": {"required_status_checks": {"contexts": ["gates / gates", "lists"]}}}
        self.assertTrue(propose_newest.guarded(held))
        held["protection"]["required_status_checks"]["contexts"].remove("lists")
        for branch in (held, {"protection": {}}, {}):
            self.assertFalse(propose_newest.guarded(branch))

    def test_a_proposal_cites_its_rule_and_is_signed_off(self) -> None:
        title, body = propose_newest.message("1.2.3")
        self.assertEqual(title, "docs(lists): take the lists of lemonfiber 1.2.3")
        self.assertIn("Spec: REPO-R123\nSigned-off-by: lemonfiber release", body)


if __name__ == "__main__":
    unittest.main()
