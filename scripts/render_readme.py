"""Insert the generated result tables into README.md verbatim, so no number is transcribed by hand.

Usage: python scripts/render_readme.py

Replaces everything between the README's
    <!-- BEGIN GENERATED TABLES --> ... <!-- END GENERATED TABLES -->
markers with the contents of results/results.md. Human-written prose lives outside the markers.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BEGIN = "<!-- BEGIN GENERATED TABLES -->"
END = "<!-- END GENERATED TABLES -->"


def _demote(text: str) -> str:
    """Push every Markdown heading one level deeper, so generated tables nest under "## Results"."""
    return re.sub(r"^(#{1,5}) ", r"#\1 ", text, flags=re.M)


def main() -> int:
    readme_path = ROOT / "README.md"
    readme = readme_path.read_text()
    if BEGIN not in readme or END not in readme:
        print(f"README is missing the {BEGIN} / {END} markers")
        return 1
    results = ROOT / "results/results.md"
    if not results.exists():
        print("results/results.md not found: run `make evaluate` first")
        return 1
    body = results.read_text()
    body = body.split("\n", 1)[1].lstrip("\n") if body.startswith("#") else body
    rendered = _demote(body)
    new = (readme[:readme.index(BEGIN) + len(BEGIN)] + "\n\n"
           + "The tables below are inserted verbatim from `results/` by `scripts/render_readme.py`; "
             "none of these numbers is typed by hand.\n\n"
           + rendered + "\n\n" + readme[readme.index(END):])
    readme_path.write_text(new)
    print(f"README updated: {len(rendered)} characters inserted, "
          f"{rendered.count(chr(10) + '###')} table sections")
    return 0


if __name__ == "__main__":
    sys.exit(main())
