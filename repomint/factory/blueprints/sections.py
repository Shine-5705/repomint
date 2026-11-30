"""Blueprint: group subcommands under headed help sections (`@group.command(section=...)`)."""
from __future__ import annotations

import random

from .base import TEST_HEADER, Blueprint, Edit, Variant

PRESETS = [
    dict(slug="appearance-default-first", order="appearance", default_title="Commands", default_pos="first"),
    dict(slug="alphabetical-other-last", order="alphabetical", default_title="Other Commands", default_pos="last"),
    dict(slug="explicit-order-default-last", order="explicit", default_title="Commands", default_pos="last"),
]

INIT_ANCHOR = "        deprecated: bool | str = False,\n    ) -> None:\n        #: the name the command thinks it has."
ATTR_ANCHOR = "        self.hidden = hidden\n        self.deprecated = deprecated\n"
GROUP_ANCHOR = ("        result_callback: t.Callable[..., t.Any] | None = None,\n        **kwargs: t.Any,\n"
                "    ) -> None:\n        super().__init__(name, **kwargs)\n")
FMT_ANCHOR = ("            if rows:\n                with formatter.section(_(\"Commands\")):\n"
              "                    formatter.write_dl(rows)\n")


class SectionsBlueprint(Blueprint):
    name = "command-sections"
    family = "help rendering: command sections"
    extension_point = "click.core.Command.__init__ + Group.format_commands"

    def variants(self, rng: random.Random) -> list[Variant]:
        return [Variant(self.name, self.family, p["slug"], "Group subcommands into help sections", dict(p),
                        axes={"section_order": p["order"], "unsectioned_title": p["default_title"],
                              "unsectioned_position": p["default_pos"]},
                        difficulty="hard" if p["order"] == "explicit" else "medium") for p in PRESETS]

    def anchors(self):
        return [("src/click/core.py", INIT_ANCHOR), ("src/click/core.py", ATTR_ANCHOR),
                ("src/click/core.py", GROUP_ANCHOR), ("src/click/core.py", FMT_ANCHOR)]

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        if p["order"] == "appearance":
            order = "names = [n for n in groups if n is not None]"
        elif p["order"] == "alphabetical":
            order = "names = sorted(n for n in groups if n is not None)"
        else:
            order = ("names = [n for n in self.section_order if n in groups]\n"
                     "                names += sorted(n for n in groups if n is not None and n not in names)")
        if p["default_pos"] == "first":
            place = "                if None in groups:\n                    names.insert(0, None)\n"
        else:
            place = "                if None in groups:\n                    names.append(None)\n"
        if p["default_title"] == "Commands":
            title = '_("Commands")'
        else:
            title = '_("Commands") if len(groups) == 1 else _("Other Commands")'
        e = [
            Edit("src/click/core.py", INIT_ANCHOR, "replace",
                 "        deprecated: bool | str = False,\n        section: str | None = None,\n"
                 "    ) -> None:\n        #: the name the command thinks it has."),
            Edit("src/click/core.py", ATTR_ANCHOR, "after",
                 "        #: Heading under which a parent group lists this command in its help.\n"
                 "        self.section = section\n"),
            Edit("src/click/core.py", FMT_ANCHOR, "replace", f'''            if rows:
                groups: dict[str | None, list[tuple[str, str]]] = {{}}
                for (_name, cmd), row in zip(commands, rows):
                    groups.setdefault(getattr(cmd, "section", None) or None, []).append(row)
                {order}
{place}                for section in names:
                    title = {title} if section is None else section
                    with formatter.section(title):
                        formatter.write_dl(groups[section])
'''),
        ]
        if p["order"] == "explicit":
            e.append(Edit("src/click/core.py", GROUP_ANCHOR, "replace",
                          "        result_callback: t.Callable[..., t.Any] | None = None,\n"
                          "        section_order: cabc.Sequence[str] | None = None,\n        **kwargs: t.Any,\n"
                          "    ) -> None:\n        super().__init__(name, **kwargs)\n"
                          "        #: Section headings to list first in the help page, in this order.\n"
                          "        self.section_order: tuple[str, ...] = tuple(section_order or ())\n"))
        return e

    def instruction(self, v: Variant) -> str:
        p = v.params
        order = {
            "appearance": "Named sections appear in the order in which their first command appears in "
                          "`list_commands` (alphabetical by command name for a plain `Group`).",
            "alphabetical": "Named sections appear in alphabetical order of their heading.",
            "explicit": "`click.Group` accepts a new keyword argument `section_order` (a sequence of headings, "
                        "default empty), stored as a tuple in `Group.section_order` and passed through by "
                        "`@click.group(...)`. Headings listed there come first, in that order (headings with no "
                        "visible command are skipped); the remaining named sections follow in alphabetical order.",
        }[p["order"]]
        default = (f"Commands without a section are listed under `{p['default_title']}:`, placed "
                   f"**{p['default_pos']}** (before / after all named sections).")
        if p["default_title"] != "Commands":
            default += (" When no visible command has a section, the single heading stays `Commands:` so "
                        "existing help output is unchanged.")
        return f"""# Help sections for subcommands

Large CLIs group their subcommands in the help page (for example *Development*, *Operations*).
Let commands declare a help section.

## Requirements

1. `click.Command` (and therefore `@group.command(...)` / `@click.command(...)`) accepts a new keyword
   argument `section` (default `None`), stored as `Command.section`.
2. `Group.format_commands` lists visible commands grouped by section. Each section is written with
   `formatter.section(<heading>)` (rendered as `<heading>:` followed by the indented command rows),
   and commands keep their `list_commands` order inside a section. Hidden commands are never
   listed, and a section that only contains hidden commands is not shown.
3. {order}
4. {default}
5. When no command has a section the help output is exactly as before.
6. The short-help text of every row is computed as before (same width limit for all rows).

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        explicit = p["order"] == "explicit"
        grp = '@click.group(section_order=["Operations", "Missing"])' if explicit else "@click.group()"
        # expected heading order for the fixture below
        named_first_seen = ["Development", "Operations", "Distribution"]  # by command names: build, deploy, publish
        if p["order"] == "appearance":
            named = ["Development", "Operations", "Distribution"]
        elif p["order"] == "alphabetical":
            named = sorted(named_first_seen)
        else:
            named = ["Operations", "Development", "Distribution"]
        dt = p["default_title"]
        headings = ([dt] + named) if p["default_pos"] == "first" else (named + [dt])
        src = TEST_HEADER + f'''

def make_cli(with_sections=True):
    {grp}
    def cli():
        """Tool."""

    def sec(name):
        return {{"section": name if with_sections else None}}

    @cli.command(**sec("Distribution"))
    def publish():
        """Publish a release."""

    @cli.command(**sec("Development"))
    def build():
        """Build it."""

    @cli.command(**sec("Operations"))
    def deploy():
        """Deploy it."""

    @cli.command(**sec("Development"))
    def test():
        """Run tests."""

    @cli.command()
    def status():
        """Show status."""

    @cli.command(hidden=True, **sec("Secret"))
    def debug():
        """Debug."""

    return cli


def headings(out):
    return [line[:-1] for line in out.splitlines() if line and not line.startswith(" ") and line.endswith(":")]


def help_text(cli):
    return run(cli, ["--help"]).output


def test_section_attribute():
    assert click.Command("x", section="Tools").section == "Tools"
    assert click.Command("x").section is None


def test_heading_order():
    assert headings(help_text(make_cli())) == ["Options"] + {headings!r}


def test_commands_listed_under_their_section():
    out = help_text(make_cli())
    lines = out.splitlines()
    dev = lines.index("Development:")
    block = []
    for line in lines[dev + 1:]:
        if not line.startswith(" "):
            break
        block.append(line.split()[0])
    assert block == ["build", "test"]


def test_unsectioned_heading():
    out = help_text(make_cli())
    lines = out.splitlines()
    i = lines.index("{dt}:")
    assert lines[i + 1].split()[0] == "status"


def test_hidden_section_not_shown():
    out = help_text(make_cli())
    assert "Secret" not in out and "debug" not in out


def test_short_help_kept():
    out = help_text(make_cli())
    assert "Deploy it." in out and "Publish a release." in out


def test_no_sections_unchanged():
    out = help_text(make_cli(with_sections=False))
    assert headings(out) == ["Options", "Commands"]
    lines = out.splitlines()
    i = lines.index("Commands:")
    assert [l.split()[0] for l in lines[i + 1:] if l.startswith("  ")] == ["build", "deploy", "publish", "status", "test"]


def test_only_one_section_and_default():
    @click.group({'section_order=[]' if explicit else ''})
    def cli():
        pass

    @cli.command(section="Zeta")
    def a():
        pass

    @cli.command()
    def b():
        pass

    assert headings(help_text(cli)) == ["Options"] + {(["Commands" if dt == "Commands" else dt, "Zeta"] if p["default_pos"] == "first" else ["Zeta", dt])!r}
'''
        if explicit:
            src += '''

def test_section_order_attribute():
    assert click.Group(section_order=["A", "B"]).section_order == ("A", "B")
    assert click.Group().section_order == ()


def test_unlisted_sections_alphabetical_after_listed():
    @click.group(section_order=["Zulu"])
    def cli():
        pass

    for name, section in [("one", "Mike"), ("two", "Alpha"), ("three", "Zulu")]:
        cli.command(name=name, section=section)(lambda: None)

    assert headings(help_text(cli)) == ["Options", "Zulu", "Alpha", "Mike"]
'''
        return src
