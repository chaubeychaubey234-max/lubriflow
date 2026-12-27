"""Generate the shared editor's permission table from the server registry."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from lubriflow.field_edits import RULES  # noqa: E402


def matrix():
    groups = {rule.group for rule in RULES.values()}
    manual = sum(rule.manual for rule in RULES.values())
    lines = [
        "# Field editing permissions",
        "",
        f"The shared editor offers {len(RULES)} operations across {len(groups)} record types. {len(RULES) - manual} support confirmation workflows and {manual} require manual entry.",
        "",
        "Administrators are included in every row. Ownership, company permissions, document state, date locks and downstream activity still apply. Workflow eligibility requires the underlying grant and an enabled workflow. Specialist forms, personal notes and corrections are outside these counts.",
        "",
        "| Collection | Grant | Field label | Additional roles | Visibility | State | Mode |",
        "|---|---|---|---|---|---|---|",
    ]
    for action, r in sorted(RULES.items(), key=lambda x: (x[1].group, x[1].label)):
        fields = [r.visibility]
        if r.kind.startswith("line"):
            fields.append("amounts")
        if r.kind == "lineText":
            fields.append("lineDescriptions")
        columns = [
            r.group,
            action,
            r.label,
            r.roles or "—",
            " + ".join(fields),
            (r.status or "Check record").replace("|", " or ") + (" · author only" if r.owner else ""),
            "Manual only" if r.manual else "Manual or confirmed",
        ]
        lines.append("| " + " | ".join(columns) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    path = ROOT / "EDIT_MATRIX.md"
    if "--check" in sys.argv:
        if matrix() != path.read_text():
            raise SystemExit("Update the permission table with scripts/edit_matrix.py")
    else:
        path.write_text(matrix())
