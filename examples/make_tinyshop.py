"""Build `tinyshop`, a small demo shopping-cart library with a real, reproducible git history.

It mirrors the hackathon brief's example ("ask a shopping app to add discount
codes"). Each commit lands a feature *with* its tests, so RepoMint's
commit-replay strategy can turn the history into tasks. Dates and author are
fixed so the repository (and therefore the minted tasks) are byte-reproducible.

Usage: python examples/make_tinyshop.py /path/to/tinyshop
"""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

STEPS = []


def step(msg, files):
    STEPS.append((msg, {k: (textwrap.dedent(v).lstrip("\n") if v is not None else None) for k, v in files.items()}))


step("Initial cart with line items and subtotal", {
    "pyproject.toml": """
        [project]
        name = "tinyshop"
        version = "0.1.0"
        requires-python = ">=3.10"
        [build-system]
        requires = ["setuptools>=61"]
        build-backend = "setuptools.build_meta"
        [tool.setuptools]
        packages = ["tinyshop"]
    """,
    "README.md": "# tinyshop\n\nA tiny shopping-cart library used as a RepoMint demo target.\n",
    "tinyshop/__init__.py": """
        from .cart import Cart, LineItem
        __all__ = ["Cart", "LineItem"]
    """,
    "tinyshop/cart.py": """
        from dataclasses import dataclass, field
        from decimal import Decimal


        @dataclass
        class LineItem:
            sku: str
            unit_price: Decimal
            qty: int = 1

            @property
            def total(self) -> Decimal:
                return self.unit_price * self.qty


        @dataclass
        class Cart:
            items: dict = field(default_factory=dict)

            def add(self, sku: str, unit_price, qty: int = 1) -> None:
                \"\"\"Add `qty` units of `sku`. Adding an existing sku increases its quantity.\"\"\"
                if qty <= 0:
                    raise ValueError("qty must be positive")
                price = Decimal(str(unit_price))
                if sku in self.items:
                    self.items[sku].qty += qty
                else:
                    self.items[sku] = LineItem(sku, price, qty)

            def remove(self, sku: str, qty: int | None = None) -> None:
                \"\"\"Remove `qty` units of `sku` (all units when qty is None).\"\"\"
                if sku not in self.items:
                    raise KeyError(sku)
                if qty is None or qty >= self.items[sku].qty:
                    del self.items[sku]
                else:
                    self.items[sku].qty -= qty

            def subtotal(self) -> Decimal:
                return sum((i.total for i in self.items.values()), Decimal("0"))
    """,
    "tests/test_cart.py": """
        from decimal import Decimal
        import pytest
        from tinyshop import Cart


        def test_add_and_subtotal():
            c = Cart()
            c.add("tea", "4.50", 2)
            c.add("mug", 12)
            assert c.subtotal() == Decimal("21.00")


        def test_add_existing_increases_qty():
            c = Cart()
            c.add("tea", "4.50")
            c.add("tea", "4.50", 3)
            assert c.items["tea"].qty == 4


        def test_remove_partial_and_all():
            c = Cart()
            c.add("tea", "1.00", 5)
            c.remove("tea", 2)
            assert c.items["tea"].qty == 3
            c.remove("tea")
            assert "tea" not in c.items


        def test_invalid_qty():
            with pytest.raises(ValueError):
                Cart().add("tea", 1, 0)
    """,
})

step("Add regional sales tax", {
    "tinyshop/tax.py": """
        from decimal import Decimal

        RATES = {"KA": Decimal("0.18"), "DE": Decimal("0.19"), "US-CA": Decimal("0.0725"), "NONE": Decimal("0")}


        def tax_for(amount: Decimal, region: str) -> Decimal:
            \"\"\"Tax owed on `amount` in `region`. Unknown regions raise KeyError.\"\"\"
            return amount * RATES[region]
    """,
    "tests/test_tax.py": """
        from decimal import Decimal
        import pytest
        from tinyshop.tax import tax_for


        def test_known_regions():
            assert tax_for(Decimal("100"), "KA") == Decimal("18.00")
            assert tax_for(Decimal("100"), "NONE") == 0


        def test_unknown_region():
            with pytest.raises(KeyError):
                tax_for(Decimal("1"), "XX")
    """,
})

step("Add discount codes: percent and fixed, minimum spend and expiry", {
    "tinyshop/discounts.py": """
        from dataclasses import dataclass
        from datetime import date
        from decimal import Decimal


        class DiscountError(ValueError):
            pass


        @dataclass(frozen=True)
        class DiscountCode:
            code: str
            kind: str  # "percent" | "fixed"
            value: Decimal
            min_spend: Decimal = Decimal("0")
            expires: date | None = None

            def amount_off(self, subtotal: Decimal, today: date) -> Decimal:
                \"\"\"Discount for `subtotal` on `today`. Never more than the subtotal.\"\"\"
                if self.expires is not None and today > self.expires:
                    raise DiscountError(f"{self.code} expired on {self.expires}")
                if subtotal < self.min_spend:
                    raise DiscountError(f"{self.code} needs a minimum spend of {self.min_spend}")
                if self.kind == "percent":
                    off = subtotal * self.value / Decimal(100)
                elif self.kind == "fixed":
                    off = self.value
                else:
                    raise DiscountError(f"unknown discount kind {self.kind!r}")
                return min(off, subtotal)
    """,
    "tinyshop/cart.py": None,  # patched below
    "tests/test_discounts.py": """
        from datetime import date
        from decimal import Decimal
        import pytest
        from tinyshop import Cart
        from tinyshop.discounts import DiscountCode, DiscountError

        TODAY = date(2026, 12, 1)


        def test_percent_code():
            c = Cart(); c.add("tea", "50.00", 2)
            c.apply_code(DiscountCode("SAVE10", "percent", Decimal(10)), TODAY)
            assert c.total(TODAY) == Decimal("90.00")


        def test_fixed_code_capped_at_subtotal():
            c = Cart(); c.add("tea", "5.00")
            c.apply_code(DiscountCode("FLAT20", "fixed", Decimal(20)), TODAY)
            assert c.total(TODAY) == Decimal("0.00")


        def test_min_spend_enforced():
            c = Cart(); c.add("tea", "5.00")
            with pytest.raises(DiscountError):
                c.apply_code(DiscountCode("BIG", "percent", Decimal(5), min_spend=Decimal(100)), TODAY)


        def test_expired_code_rejected():
            c = Cart(); c.add("tea", "5.00")
            with pytest.raises(DiscountError):
                c.apply_code(DiscountCode("OLD", "fixed", Decimal(1), expires=date(2026, 1, 1)), TODAY)


        def test_one_code_per_cart():
            c = Cart(); c.add("tea", "50.00")
            c.apply_code(DiscountCode("A", "fixed", Decimal(1)), TODAY)
            with pytest.raises(DiscountError):
                c.apply_code(DiscountCode("B", "fixed", Decimal(1)), TODAY)
    """,
})

CART_DISCOUNT_METHODS = '''
    code: object = None

    def apply_code(self, code, today) -> None:
        """Attach a discount code after validating it against the current subtotal."""
        from .discounts import DiscountError
        if self.code is not None:
            raise DiscountError("only one discount code per cart")
        code.amount_off(self.subtotal(), today)  # raises if not applicable
        self.code = code

    def total(self, today) -> Decimal:
        """Subtotal minus any discount, rounded to cents."""
        off = self.code.amount_off(self.subtotal(), today) if self.code else Decimal("0")
        return (self.subtotal() - off).quantize(Decimal("0.01"))
'''

step("Round tax half-up to cents", {
    "tinyshop/tax.py": """
        from decimal import ROUND_HALF_UP, Decimal

        RATES = {"KA": Decimal("0.18"), "DE": Decimal("0.19"), "US-CA": Decimal("0.0725"), "NONE": Decimal("0")}


        def tax_for(amount: Decimal, region: str) -> Decimal:
            \"\"\"Tax owed on `amount` in `region`, rounded half-up to cents. Unknown regions raise KeyError.\"\"\"
            return (amount * RATES[region]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    """,
    "tests/test_tax.py": """
        from decimal import Decimal
        import pytest
        from tinyshop.tax import tax_for


        def test_known_regions():
            assert tax_for(Decimal("100"), "KA") == Decimal("18.00")
            assert tax_for(Decimal("100"), "NONE") == 0


        def test_unknown_region():
            with pytest.raises(KeyError):
                tax_for(Decimal("1"), "XX")


        def test_rounds_half_up_to_cents():
            assert tax_for(Decimal("10.10"), "US-CA") == Decimal("0.73")
            assert str(tax_for(Decimal("3.33"), "KA")) == "0.60"
    """,
})

step("Reserve stock at checkout and release it on failure", {
    "tinyshop/inventory.py": """
        class OutOfStock(Exception):
            pass


        class Inventory:
            def __init__(self, stock: dict[str, int]):
                self.stock = dict(stock)

            def reserve(self, wanted: dict[str, int]) -> None:
                \"\"\"Atomically reserve every sku in `wanted`; on any shortage reserve nothing.\"\"\"
                short = {s: q for s, q in wanted.items() if self.stock.get(s, 0) < q}
                if short:
                    raise OutOfStock(short)
                for s, q in wanted.items():
                    self.stock[s] -= q

            def release(self, held: dict[str, int]) -> None:
                for s, q in held.items():
                    self.stock[s] = self.stock.get(s, 0) + q
    """,
    "tests/test_inventory.py": """
        import pytest
        from tinyshop.inventory import Inventory, OutOfStock


        def test_reserve_is_atomic():
            inv = Inventory({"tea": 2, "mug": 0})
            with pytest.raises(OutOfStock):
                inv.reserve({"tea": 1, "mug": 1})
            assert inv.stock == {"tea": 2, "mug": 0}


        def test_reserve_and_release():
            inv = Inventory({"tea": 3})
            inv.reserve({"tea": 2})
            assert inv.stock["tea"] == 1
            inv.release({"tea": 2})
            assert inv.stock["tea"] == 3
    """,
})


def main(dest):
    dest = Path(dest)
    if dest.exists():
        sys.exit(f"{dest} exists")
    dest.mkdir(parents=True)
    env = dict(os.environ, GIT_AUTHOR_NAME="RepoMint Demo", GIT_AUTHOR_EMAIL="demo@repomint.invalid",
               GIT_COMMITTER_NAME="RepoMint Demo", GIT_COMMITTER_EMAIL="demo@repomint.invalid")
    run = lambda *a, **k: subprocess.run(a, cwd=dest, check=True, env={**env, **k}, capture_output=True)
    run("git", "init", "-q", "-b", "main")
    for i, (msg, files) in enumerate(STEPS):
        for rel, content in files.items():
            fp = dest / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            if content is None and rel == "tinyshop/cart.py":
                src = fp.read_text()
                src = src.replace("    items: dict = field(default_factory=dict)\n",
                                  "    items: dict = field(default_factory=dict)\n" + CART_DISCOUNT_METHODS)
                fp.write_text(src)
            else:
                fp.write_text(content)
        run("git", "add", "-A")
        d = f"2026-11-{20 + i:02d}T10:00:00+05:30"
        run("git", "commit", "-q", "-m", msg, GIT_AUTHOR_DATE=d, GIT_COMMITTER_DATE=d)
    print(f"tinyshop with {len(STEPS)} commits at {dest}")


if __name__ == "__main__":
    main(sys.argv[1])
