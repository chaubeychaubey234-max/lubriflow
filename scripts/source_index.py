"""Build the review index from source directories, excluding local runtime data."""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "handbook/FILES.md"
SECTIONS = {
    "Setup and project files": [
        "*.md",
        "*.toml",
        "*.ini",
        "*.yaml",
        "uv.lock",
        ".env.example",
        ".editorconfig",
        ".gitignore",
        ".dockerignore",
        ".github/workflows/*.yml",
        "deploy/*.yaml",
        "deploy/Caddyfile",
    ],
    "Developer handbook": ["handbook/*.md", "handbook/evidence/*.png"],
    "Application services": ["backend/Dockerfile", "backend/lubriflow/*.py"],
    "Database schema": [
        "backend/migrations/*.py",
        "backend/migrations/versions/*.py",
        "backend/migrations/versions/*.sql",
    ],
    "Web application": [
        "frontend/Dockerfile",
        "frontend/.dockerignore",
        "frontend/*.json",
        "frontend/*.ts",
        "frontend/app/*.ts",
        "frontend/app/*.tsx",
        "frontend/app/*.mjs",
        "frontend/app/*.mts",
        "frontend/app/*.css",
    ],
    "Backend verification": ["backend/tests/*.py"],
    "Browser and UI verification": ["frontend/tests/*.mjs", "frontend/tests/*.cjs"],
    "Maintenance and development tools": ["scripts/*.py", "scripts/*.sh"],
    "Legacy synthetic fixture": [
        "sample_data/erp_sample_pack/README.md",
        "sample_data/erp_sample_pack/config/*.json",
        "sample_data/erp_sample_pack/data/*.csv",
        "sample_data/erp_sample_pack/validation/*.xlsx",
        "sample_data/erp_sample_pack/validation/*.json",
    ],
}


def sections():
    for title, patterns in SECTIONS.items():
        paths = {
            path.relative_to(ROOT).as_posix()
            for pattern in patterns
            for path in ROOT.glob(pattern)
            if path.is_file() and not path.is_symlink() and path != INDEX
        }
        yield title, sorted(paths)


def render():
    lines = [
        "# Source index",
        "",
        "[Home](../README.md) · [Code map](ARCHITECTURE.md) · [Walkthrough](REVIEW.md)",
        "",
        "Generated with `python3 scripts/source_index.py`. Build output, installed packages, "
        "private configuration and operational data are excluded.",
        "",
    ]
    for title, paths in sections():
        lines.extend([f"## {title}", ""])
        lines.extend(f"- [`{path}`](../{path})" for path in paths)
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        if not INDEX.exists() or INDEX.read_text(encoding="utf-8") != render():
            raise SystemExit("Regenerate the source index with python3 scripts/source_index.py")
    else:
        INDEX.write_text(render(), encoding="utf-8")
