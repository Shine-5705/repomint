"""Blueprint: declarative relations between options (`conflicts_with=` / `requires=`)."""
from __future__ import annotations

import random

from .base import TEST_HEADER, Blueprint, Edit, Variant

PRESETS = [
    dict(slug="conflicts-cli-and-env", conflicts=True, requires=False, sources=("COMMANDLINE", "ENVIRONMENT")),
    dict(slug="requires-cli-only", conflicts=False, requires=True, sources=("COMMANDLINE",)),
    dict(slug="both-cli-env-prompt", conflicts=True, requires=True, sources=("COMMANDLINE", "ENVIRONMENT", "PROMPT")),
]
SRC_WORDS = {"COMMANDLINE": "given on the command line", "ENVIRONMENT": "read from an environment variable",
             "PROMPT": "entered at an interactive prompt"}


class OptionRelationsBlueprint(Blueprint):
    name = "option-relations"
    family = "parser interaction: cross-option constraints"
    extension_point = "click.core.Option.__init__ + Command.parse_args"

    def variants(self, rng: random.Random) -> list[Variant]:
        out = []
        for p in PRESETS:
            kw = " and ".join(k for k, on in (("conflicts_with", p["conflicts"]), ("requires", p["requires"])) if on)
            out.append(Variant(self.name, self.family, p["slug"], f"Add `{kw}` to `click.Option`", dict(p),
                               axes={"conflicts_with": p["conflicts"], "requires": p["requires"],
                                     "explicit_sources": "+".join(s.lower() for s in p["sources"])},
                               difficulty="hard" if p["conflicts"] and p["requires"] else "medium"))
        return out

    def edits(self, v: Variant) -> list[Edit]:
        p = v.params
        pops = []
        if p["conflicts"]:
            pops.append('        self.conflicts_with: tuple[str, ...] = tuple(attrs.pop("conflicts_with", None) or ())')
        if p["requires"]:
            pops.append('        self.requires: tuple[str, ...] = tuple(attrs.pop("requires", None) or ())')
        sources = ", ".join(f"ParameterSource.{s}" for s in p["sources"])
        checks = []
        if p["conflicts"]:
            checks.append('''        for other_name in self.conflicts_with:
            other = lookup(other_name)
            if explicit(other):
                raise UsageError(
                    _("Option {name!r} cannot be used together with {other!r}.").format(
                        name=self.opts[0], other=other.opts[0]
                    ),
                    ctx=ctx,
                )''')
        if p["requires"]:
            checks.append('''        for other_name in self.requires:
            other = lookup(other_name)
            if not explicit(other):
                raise UsageError(
                    _("Option {name!r} requires {other!r}.").format(
                        name=self.opts[0], other=other.opts[0]
                    ),
                    ctx=ctx,
                )''')
        method = f'''
    def check_relations(self, ctx: Context) -> None:
        """Enforce ``conflicts_with`` / ``requires`` after all values are parsed.

        Only options whose value was explicitly provided ({", ".join(s.lower() for s in p["sources"])})
        take part; defaults never trigger or satisfy a relation.
        """
        explicit_sources = ({sources},)

        def explicit(param: Parameter) -> bool:
            return (
                param.name is not None
                and ctx.get_parameter_source(param.name) in explicit_sources
            )

        def lookup(name: str) -> Parameter:
            for param in ctx.command.get_params(ctx):
                if param.name == name:
                    return param
            raise ValueError(f"Option {{self.opts[0]!r}} refers to unknown parameter {{name!r}}.")

        if not explicit(self):
            return
{chr(10).join(checks)}
'''
        return [
            Edit("src/click/core.py",
                 "    ) -> None:\n        super().__init__(\n            param_decls,\n            type=type,\n            multiple=multiple,",
                 "replace",
                 "    ) -> None:\n" + "\n".join(pops) + "\n        super().__init__(\n            param_decls,\n            type=type,\n            multiple=multiple,"),
            Edit("src/click/core.py",
                 "        for param in iter_params_for_processing(param_order, self.get_params(ctx)):\n            _, args = param.handle_parse_result(ctx, opts, args)\n",
                 "after",
                 "\n        if not ctx.resilient_parsing:\n            for param in self.get_params(ctx):\n"
                 "                if isinstance(param, Option):\n                    param.check_relations(ctx)\n"),
            Edit("src/click/core.py", "\nclass Argument(Parameter):", "before", method),
        ]

    def instruction(self, v: Variant) -> str:
        p = v.params
        explicit = ", ".join(SRC_WORDS[s] for s in p["sources"])
        parts = []
        if p["conflicts"]:
            parts.append("""- `conflicts_with`: a list of parameter names (the Python names, e.g. `"csv"` for `--csv`).
  If this option and any listed parameter are both *explicitly provided*, the command fails with a
  usage error (exit code 2): `Option '<this>' cannot be used together with '<other>'.`
  The relation only needs to be declared on one side.""")
        if p["requires"]:
            parts.append("""- `requires`: a list of parameter names. If this option is explicitly provided but a listed
  parameter is not, the command fails with a usage error: `Option '<this>' requires '<other>'.`
  A default value does **not** satisfy the requirement.""")
        return f"""# Declarative relations between options

Many CLIs need rules like "`--json` and `--csv` are mutually exclusive" or "`--password` needs
`--user`". Today every command has to check this by hand in its callback. Add declarative support
to `click.Option`.

## Requirements

1. `click.Option` (and therefore `@click.option(...)`) accepts the new keyword argument(s) below.
   Both default to an empty tuple and are stored on the option as tuples under the same attribute
   name.
{chr(10).join(parts)}
2. An option counts as *explicitly provided* only if its value was {explicit}
   (see `click.core.ParameterSource`). Values coming from defaults (or any other source) never
   trigger or satisfy a relation.
3. In messages, `<this>` and `<other>` are the first declared option string of each parameter
   (e.g. `--json`), and the checks run after all parameters were parsed, before the command
   callback is invoked. During shell completion (`ctx.resilient_parsing`) no check is performed.
4. A name that does not match any parameter of the command raises `ValueError` when the relation is
   checked.

Existing behaviour must not change; all existing tests must keep passing. Only changes under `src/`
are evaluated.
"""

    def tests(self, v: Variant) -> str:
        p = v.params
        env_ok = "ENVIRONMENT" in p["sources"]
        prompt_ok = "PROMPT" in p["sources"]
        src = TEST_HEADER
        if p["conflicts"]:
            src += f'''

def conflict_cli():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, conflicts_with=["csv"], envvar="OUT_JSON")
    @click.option("--csv", is_flag=True, envvar="OUT_CSV")
    @click.option("--out", default="-")
    def cli(as_json, csv, out):
        click.echo(f"json={{as_json}} csv={{csv}} out={{out}}")

    return cli


def test_conflict_attribute_stored():
    opt = click.Option(["--a"], conflicts_with=["b"])
    assert opt.conflicts_with == ("b",)
    assert click.Option(["--c"]).conflicts_with == ()


def test_each_alone_is_fine():
    assert run(conflict_cli(), ["--json"]).output.strip() == "json=True csv=False out=-"
    assert run(conflict_cli(), ["--csv"]).output.strip() == "json=False csv=True out=-"


def test_both_on_command_line_conflict():
    result = run(conflict_cli(), ["--json", "--csv"])
    assert result.exit_code == 2
    assert "Option '--json' cannot be used together with '--csv'." in result.output


def test_conflict_declared_on_one_side_applies_in_any_order():
    result = run(conflict_cli(), ["--csv", "--json"])
    assert result.exit_code == 2


def test_callback_not_invoked_on_conflict():
    calls = []

    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["b"])
    @click.option("--b", is_flag=True)
    def cli(a, b):
        calls.append(1)

    run(cli, ["--a", "--b"])
    assert calls == []


def test_defaults_do_not_conflict():
    @click.command()
    @click.option("--level", default=3, conflicts_with=["quiet"])
    @click.option("--quiet", is_flag=True)
    def cli(level, quiet):
        click.echo(f"{{level}} {{quiet}}")

    assert run(cli, ["--quiet"]).output.strip() == "3 True"


def test_environment_source_conflict():
    result = run(conflict_cli(), ["--json"], env={{"OUT_CSV": "1"}})
    assert result.exit_code == {2 if env_ok else 0}, result.output
'''
        if p["requires"]:
            src += f'''

def requires_cli():
    @click.command()
    @click.option("--password", requires=["user"], envvar="APP_PASSWORD")
    @click.option("--user", default="guest", envvar="APP_USER")
    def cli(password, user):
        click.echo(f"{{user}}:{{password}}")

    return cli


def test_requires_attribute_stored():
    assert click.Option(["--a"], requires=["b", "c"]).requires == ("b", "c")
    assert click.Option(["--d"]).requires == ()


def test_requirement_met():
    assert run(requires_cli(), ["--password", "x", "--user", "ann"]).output.strip() == "ann:x"


def test_requirement_missing():
    result = run(requires_cli(), ["--password", "x"])
    assert result.exit_code == 2
    assert "Option '--password' requires '--user'." in result.output


def test_default_does_not_satisfy_requirement():
    result = run(requires_cli(), ["--password", "x"])
    assert "guest" not in result.output


def test_requirement_irrelevant_when_option_absent():
    assert run(requires_cli(), []).output.strip() == "guest:None"


def test_requirement_from_environment():
    result = run(requires_cli(), ["--user", "bob"], env={{"APP_PASSWORD": "pw"}})
    assert result.exit_code == 0
    result = run(requires_cli(), [], env={{"APP_PASSWORD": "pw"}})
    assert result.exit_code == {2 if env_ok else 0}, result.output
    result = run(requires_cli(), ["--password", "x"], env={{"APP_USER": "eve"}})
    assert result.exit_code == {0 if env_ok else 2}, result.output
'''
        if prompt_ok:
            src += '''

def test_prompted_value_counts_as_explicit():
    @click.command()
    @click.option("--token", prompt=True, conflicts_with=["anonymous"])
    @click.option("--anonymous", is_flag=True)
    def cli(token, anonymous):
        click.echo(token)

    result = CliRunner().invoke(cli, ["--anonymous"], input="abc\\n")
    assert result.exit_code == 2
    assert "Option '--token' cannot be used together with '--anonymous'." in result.output
'''
        src += '''

def test_unknown_name_raises_value_error():
    @click.command()
    @click.option("--a", is_flag=True, ''' + ("conflicts_with" if p["conflicts"] else "requires") + '''=["nope"])
    def cli(a):
        pass

    with pytest.raises(ValueError):
        cli.main(["--a"], standalone_mode=False)


def test_no_check_during_resilient_parsing():
    @click.command()
    @click.option("--a", is_flag=True, ''' + ("conflicts_with=[\"b\"]" if p["conflicts"] else "requires=[\"b\"]") + ''')
    @click.option("--b", is_flag=True)
    def cli(a, b):
        pass

    ctx = cli.make_context("cli", ["--a"''' + (', "--b"' if p["conflicts"] else "") + '''], resilient_parsing=True)
    assert ctx.params["a"] is True
'''
        return src
