"""Publication hygiene: no machine-specific paths in committed text files."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = {".py", ".md", ".csv", ".txt", ".html", ".cfg", ".toml", ".gitignore"}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "processed"}


def text_files():
    for p in ROOT.rglob("*"):
        if p.is_file() and not SKIP_DIRS.intersection(p.parts) and (p.suffix in TEXT or p.name in TEXT):
            yield p


def test_no_absolute_machine_paths():
    needles = ("/Users/", "/private/tmp", "scratch-workspaces", "Application Support")
    bad = [str(p.relative_to(ROOT)) for p in text_files() if p.name != Path(__file__).name
           and any(n in p.read_text(encoding="utf-8", errors="ignore") for n in needles)]
    assert bad == []
