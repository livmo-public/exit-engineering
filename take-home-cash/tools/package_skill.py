"""Package the skill folder into the two zip files in dist/.

dist/take-home-cash-skill.zip has the root folder take-home-cash/. It holds SKILL.md, LICENSE
(when present), core/, data/, and scripts/. It leaves out gpt-instructions.md, caches, and tests.
dist/take-home-cash-gpt-scripts.zip holds scripts/<name>.py for the 9 scripts that the custom GPT
runs. A custom GPT takes at most 20 knowledge files, so the scripts ship as one archive.
Text files use LF line endings, and the zip members carry a fixed time, so the bytes are stable.
"""
import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SKILL_DIR = ROOT / "skill"
DEFAULT_OUT = ROOT / "dist" / "take-home-cash-skill.zip"
DEFAULT_GPT_OUT = ROOT / "dist" / "take-home-cash-gpt-scripts.zip"
ARCHIVE_ROOT = "take-home-cash"
TOP_FILES = ("SKILL.md", "LICENSE")
FOLDERS = ("core", "data", "scripts")
# The scripts in skill/gpt-instructions.md, in the order that file lists them.
GPT_SCRIPTS = ("progress.py", "deal.py", "estimates.py", "tax.py", "engine.py", "build_workbook.py",
               "workbook_layout.py", "workbook_model.py", "workbook_tabs.py")
SKIPPED_PARTS = {"__pycache__"}
SKIPPED_SUFFIXES = {".pyc", ".pyo"}
TEXT_SUFFIXES = {".md", ".json", ".py"}
FIXED_TIME = (2026, 12, 8, 0, 0, 0)  # a fixed time keeps the zip bytes stable between runs


def members(skill_dir: Path) -> list[Path]:
    """Return the files to package, sorted by relative path."""
    found = [skill_dir / name for name in TOP_FILES if (skill_dir / name).is_file()]
    for folder in FOLDERS:
        found.extend(p for p in (skill_dir / folder).rglob("*")
                     if p.is_file() and not SKIPPED_PARTS & set(p.parts) and p.suffix not in SKIPPED_SUFFIXES)
    return sorted(found, key=lambda p: p.relative_to(skill_dir).as_posix())


def archive_bytes(path: Path) -> bytes:
    """Read a file for the zip. Text files use LF endings, so the zip does not depend on git's checkout."""
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix in TEXT_SUFFIXES or path.name == "LICENSE" else data


def _write(out_zip: Path, entries: list[tuple[str, Path]]) -> Path:
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in entries:
            info = zipfile.ZipInfo(name, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, archive_bytes(path))
    return out_zip


def package(skill_dir: Path, out_zip: Path) -> Path:
    """Write the skill zip to out_zip and return its path."""
    skill_dir, out_zip = Path(skill_dir), Path(out_zip)
    if not (skill_dir / "SKILL.md").is_file():
        raise FileNotFoundError(f"SKILL.md not found in {skill_dir}")
    entries = [(f"{ARCHIVE_ROOT}/{p.relative_to(skill_dir).as_posix()}", p) for p in members(skill_dir)]
    return _write(out_zip, entries)


def package_gpt_scripts(skill_dir: Path, out_zip: Path) -> Path:
    """Write the GPT scripts archive to out_zip and return its path. Members are scripts/<name>.py."""
    skill_dir, out_zip = Path(skill_dir), Path(out_zip)
    missing = [name for name in GPT_SCRIPTS if not (skill_dir / "scripts" / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Scripts not found in {skill_dir / 'scripts'}: {', '.join(missing)}")
    entries = [(f"scripts/{name}", skill_dir / "scripts" / name) for name in sorted(GPT_SCRIPTS)]
    return _write(out_zip, entries)


def main() -> None:
    parser = argparse.ArgumentParser(description="Package the take-home cash skill as zip files.")
    parser.add_argument("--skill", type=Path, default=DEFAULT_SKILL_DIR, help="skill folder")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="skill zip file to write")
    parser.add_argument("--gpt-out", type=Path, default=DEFAULT_GPT_OUT, help="GPT scripts zip to write")
    args = parser.parse_args()
    print(package(args.skill, args.out))
    print(package_gpt_scripts(args.skill, args.gpt_out))


if __name__ == "__main__":
    main()
