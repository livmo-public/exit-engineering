"""Package the skill folder into dist/saas-valuation-metrics-skill.zip.

The zip root folder is saas-valuation-metrics/. It holds SKILL.md, LICENSE, core/, data/, scripts/, and
templates/saas-valuation-metrics-template.xlsx. The skill text names the template at that path, so the zip
holds a copy of it. The template lives outside skill/ in the repo. The zip leaves out gpt-instructions.md,
any-ai-prompt.md, caches, and tests. Text files use LF line endings.
"""
import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SKILL_DIR = ROOT / "skill"
DEFAULT_TEMPLATE = ROOT / "templates" / "saas-valuation-metrics-template.xlsx"
DEFAULT_OUT = ROOT / "dist" / "saas-valuation-metrics-skill.zip"
ARCHIVE_ROOT = "saas-valuation-metrics"
TEMPLATE_ARCHIVE_PATH = "templates/saas-valuation-metrics-template.xlsx"
TOP_FILES = ("SKILL.md", "LICENSE")
FOLDERS = ("core", "data", "scripts")
SKIPPED_PARTS = {"__pycache__"}
SKIPPED_SUFFIXES = {".pyc", ".pyo"}
TEXT_SUFFIXES = {".md", ".json", ".py"}
FIXED_TIME = (2026, 11, 14, 0, 0, 0)  # a fixed time keeps the zip bytes stable between runs


def members(skill_dir: Path) -> list[Path]:
    """Return the skill files to package, sorted by relative path."""
    found = [skill_dir / name for name in TOP_FILES if (skill_dir / name).is_file()]
    for folder in FOLDERS:
        found.extend(p for p in (skill_dir / folder).rglob("*")
                     if p.is_file() and not SKIPPED_PARTS & set(p.parts) and p.suffix not in SKIPPED_SUFFIXES)
    return sorted(found, key=lambda p: p.relative_to(skill_dir).as_posix())


def archive_bytes(path: Path) -> bytes:
    """Read a file for the zip. Text files use LF endings, so the zip does not depend on git's checkout."""
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix in TEXT_SUFFIXES or path.name == "LICENSE" else data


def _entry(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(f"{ARCHIVE_ROOT}/{name}", date_time=FIXED_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    return info


def package(skill_dir: Path, out_zip: Path, template: Path = DEFAULT_TEMPLATE) -> Path:
    """Write the skill zip to out_zip and return its path."""
    skill_dir, out_zip, template = Path(skill_dir), Path(out_zip), Path(template)
    if not (skill_dir / "SKILL.md").is_file():
        raise FileNotFoundError(f"SKILL.md not found in {skill_dir}")
    if not template.is_file():
        raise FileNotFoundError(f"template not found: {template}")
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    entries = [(path.relative_to(skill_dir).as_posix(), archive_bytes(path)) for path in members(skill_dir)]
    entries.append((TEMPLATE_ARCHIVE_PATH, template.read_bytes()))
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(entries):
            archive.writestr(_entry(name), data)
    return out_zip


def main() -> None:
    parser = argparse.ArgumentParser(description="Package the SaaS valuation metrics skill as a zip.")
    parser.add_argument("--skill", type=Path, default=DEFAULT_SKILL_DIR, help="skill folder")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE, help="empty sheet template")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="zip file to write")
    args = parser.parse_args()
    print(package(args.skill, args.out, args.template))


if __name__ == "__main__":
    main()
