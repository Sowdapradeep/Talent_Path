"""Architecture document <-> code consistency check (run in CI).

Fails when:
  1. a code or test path in traceability.yaml does not exist;
  2. an implemented/partial component has no test;
  3. a backend core/agent module is not mapped to any component;
  4. a component/agent id appears in ARCHITECTURE.md but not in the matrix, or vice versa;
  5. a figure referenced by the document is missing (.png and .svg);
  6. the generated status table in Section 6 is out of date.

Usage:  python scripts/check_sync.py            # check
        python scripts/check_sync.py --write    # regenerate the status table, then check
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "architecture" / "ARCHITECTURE.md"
MATRIX = ROOT / "docs" / "architecture" / "traceability.yaml"
BEGIN, END = "<!-- BEGIN:STATUS -->", "<!-- END:STATUS -->"


def render_status(matrix: dict) -> str:
    rows = ["| ID | Component | Status | Limitation / note |", "|---|---|---|---|"]
    for c in matrix["components"] + matrix["agents"]:
        note = c.get("limitation", "—")
        rows.append(f"| {c['id']} | {c['name']} | {c['status']} | {note} |")
    total = len(matrix["components"]) + len(matrix["agents"])
    done = sum(c["status"] == "implemented" for c in matrix["components"] + matrix["agents"])
    rows.append("")
    rows.append(f"*{done} of {total} elements fully implemented; the rest are built and tested for the development "
                f"configuration with the noted limitation. Generated from `traceability.yaml`.*")
    return "\n".join(rows)


def main() -> int:
    matrix = yaml.safe_load(MATRIX.read_text(encoding="utf-8"))
    doc = DOC.read_text(encoding="utf-8")
    errors: list[str] = []
    items = matrix["components"] + matrix["agents"]

    # 6 (write mode first)
    block = f"{BEGIN}\n{render_status(matrix)}\n{END}"
    current = re.search(re.escape(BEGIN) + r".*?" + re.escape(END), doc, re.S)
    if current is None:
        errors.append("ARCHITECTURE.md is missing the STATUS markers")
    elif current.group(0) != block:
        if "--write" in sys.argv:
            doc = doc.replace(current.group(0), block)
            DOC.write_text(doc, encoding="utf-8")
            print("status table regenerated")
        else:
            errors.append("Section 6 status table is stale: run python scripts/check_sync.py --write")

    # 1 + 2
    for c in items:
        for p in c.get("code", []) + c.get("tests", []):
            if not (ROOT / p).exists():
                errors.append(f"{c['id']}: path does not exist: {p}")
        if c["status"] in ("implemented", "partial") and not c.get("tests"):
            errors.append(f"{c['id']}: status {c['status']} but no tests listed")
        if c["status"] == "partial" and not c.get("limitation"):
            errors.append(f"{c['id']}: partial components must state their limitation")

    # 3
    mapped = {p for c in items for p in c.get("code", [])}
    for folder in ("backend/app/core", "backend/app/agents", "backend/app/ai"):
        for f in sorted((ROOT / folder).glob("*.py")):
            rel = f.relative_to(ROOT).as_posix()
            if f.name != "__init__.py" and rel not in mapped:
                errors.append(f"module not mapped to any component in traceability.yaml: {rel}")

    # 4
    ids_matrix = {c["id"] for c in items}
    ids_doc = set(re.findall(r"\b([CA]\d{1,2})\b", doc.split(BEGIN)[0]))
    ids_doc = {i for i in ids_doc if re.fullmatch(r"C\d{2}|A[1-9]", i)}
    for i in sorted(ids_doc - ids_matrix):
        errors.append(f"{i} is named in ARCHITECTURE.md but missing from traceability.yaml")
    for i in sorted(ids_matrix - ids_doc):
        errors.append(f"{i} is in traceability.yaml but never named in ARCHITECTURE.md")

    # 5
    for fig in re.findall(r"\]\((diagrams/[\w\-]+)\.png\)", doc):
        for ext in (".png", ".svg"):
            if not (DOC.parent / f"{fig}{ext}").exists():
                errors.append(f"missing figure {fig}{ext}")

    if errors:
        print("DOC/CODE OUT OF SYNC:")
        for e in errors:
            print("  -", e)
        return 1
    print(f"OK: {len(items)} architecture elements traced to code and tests; document and code are in sync.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
