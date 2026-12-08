"""Tests for the skill zip and the GPT scripts archive."""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import package_skill

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skill"
DIST = ROOT / "dist"
SKILL_ZIP = DIST / "take-home-cash-skill.zip"
GPT_ZIP = DIST / "take-home-cash-gpt-scripts.zip"
GPT_MD = SKILL / "gpt-instructions.md"
LF = (".md", ".json", ".py")


def _gpt_script_names() -> list[str]:
    """The scripts the GPT instructions list in the Scripts archive paragraph."""
    text = GPT_MD.read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("Scripts archive:"))
    return re.findall(r"`(scripts/\w+\.py)`", line)


def _lf(path: Path) -> bytes:
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix in LF or path.name == "LICENSE" else data


def _read(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def test_zip_members():
    names = zipfile.ZipFile(SKILL_ZIP).namelist()
    assert names == sorted(names)
    assert all(name.startswith("take-home-cash/") for name in names)
    inner = {name.split("/", 1)[1] for name in names}
    assert {"SKILL.md", "LICENSE"} <= inner
    for folder in ("core", "data", "scripts"):
        assert any(name.startswith(f"{folder}/") for name in inner), folder
    expected = {"SKILL.md", "LICENSE"} | {
        p.relative_to(SKILL).as_posix() for folder in ("core", "data", "scripts")
        for p in (SKILL / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert inner == expected
    assert not any("tests" in name.split("/") for name in names)
    assert not any("__pycache__" in name or name.endswith((".pyc", ".pyo")) for name in names)
    assert "gpt-instructions.md" not in {Path(name).name for name in names}


def test_zip_is_current(tmp_path):
    fresh = package_skill.package(SKILL, tmp_path / "fresh.zip")
    assert fresh.read_bytes() == SKILL_ZIP.read_bytes()


def test_zip_text_matches_the_skill_files_with_lf():
    members = _read(SKILL_ZIP)
    for name, data in members.items():
        assert b"\r" not in data or not name.endswith(LF), name
        assert data == _lf(SKILL / name.split("/", 1)[1]), name


def test_zip_carries_the_license():
    text = _read(SKILL_ZIP)["take-home-cash/LICENSE"].decode("utf-8")
    assert text.startswith("MIT License") and "Copyright (c) 2026 LIVMO" in text


def test_package_is_byte_stable(tmp_path):
    first = package_skill.package(SKILL, tmp_path / "a.zip").read_bytes()
    second = package_skill.package(SKILL, tmp_path / "b.zip").read_bytes()
    assert first == second


def test_gpt_scripts_zip_members():
    names = [f"scripts/{p.name}" for p in sorted((SKILL / "scripts").glob("*.py"))]
    listed = _gpt_script_names()
    assert len(listed) == 9 and sorted(listed) == names
    members = zipfile.ZipFile(GPT_ZIP).namelist()
    assert sorted(members) == sorted(listed)
    assert not any("__pycache__" in name or name.endswith((".pyc", ".pyo")) for name in members)
    for name, data in _read(GPT_ZIP).items():
        assert data == _lf(SKILL / name), name


def test_gpt_scripts_zip_is_current(tmp_path):
    fresh = package_skill.package_gpt_scripts(SKILL, tmp_path / "gpt.zip")
    assert fresh.read_bytes() == GPT_ZIP.read_bytes()
    again = package_skill.package_gpt_scripts(SKILL, tmp_path / "gpt2.zip")
    assert again.read_bytes() == fresh.read_bytes()


def test_package_cli_writes_both_zips(tmp_path):
    out, gpt = tmp_path / "cli.zip", tmp_path / "cli-gpt.zip"
    subprocess.run([sys.executable, str(ROOT / "tools" / "package_skill.py"),
                    "--out", str(out), "--gpt-out", str(gpt)], check=True)
    assert out.read_bytes() == SKILL_ZIP.read_bytes()
    assert gpt.read_bytes() == GPT_ZIP.read_bytes()
