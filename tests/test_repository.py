"""Nothing personal, secret or oversized may enter the repository."""

import re
import shutil
import subprocess

import pytest

FORBIDDEN = {
    "personal path": r"[A-Za-z]:[\\/]+Users[\\/]|/home/\w+|/c/Users/",
    "e-mail address": r"[\w.+-]+@[\w-]+\.(?:com|org|net|edu|tr|eu)\b",
    "secret": r"(?i)(?:api[_-]?key|password|secret|token)\s*[=:]\s*['\"][^'\"]{8,}|BEGIN [A-Z ]*PRIVATE KEY|ghp_\w{20,}",
    "IP address": r"\b(?!127\.0\.0\.1)(?:\d{1,3}\.){3}\d{1,3}\b",
}
SUPPORT = "20231101071@ogr.msgsu.edu.tr"  # the only address allowed, given in the README
TEXT = {".py", ".md", ".txt", ".js", ".html", ".css", ".csv", ".toml", ".cff", ".geojson", ".yml"}


def test_no_personal_or_secret_content(root):
    if shutil.which("git") is None or not (root / ".git").exists():
        pytest.skip("only useful in a git checkout")
    listed = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True)
    names = listed.stdout.split("\n")[:-1]
    assert not [n for n in names if n.endswith((".geojson", ".gpkg", ".shp")) or n == "map/borders.js"], "borders"
    assert "map/records.js" not in names, "official records"
    for name in names:
        path = root / name
        assert path.stat().st_size < 50_000_000, path
        if path.suffix in TEXT and path.name != "test_repository.py":
            text = path.read_text(encoding="utf-8").replace(SUPPORT, "")
            for what, pattern in FORBIDDEN.items():
                found = re.search(pattern, text)
                assert not found, f"{what} in {name}: {found[0] if found else ''}"
