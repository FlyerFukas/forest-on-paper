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


# Names of places, and the titles of the two Turkish tables that records.py looks for (also in its test).
NAMES = r"Çağlar|Şırnak|Hakkari|Muğla|İstanbul|Türkiye|Ormancılık İstatistikleri"
TABLE_TITLES = r"Orman alanının il düzeyinde dağılımı|İllere göre orman yangınlarının dağılımı"
TURKISH = r"[ğĞıİşŞ]|\b(?:ile|icin|bolge|yil|orman|yangin|dosya|hata|deger|sutun|veri|kod|alan|toplam|nufus|harita)\b"


def test_text_is_in_english(root):
    names = [
        *root.glob("*.md"), *root.glob("docs/*.md"), *root.glob("data/*.md"), *root.glob("*.toml"), *root.glob("*.cff"),
        *root.glob("src/**/*.py"), *root.glob("tests/*.py"), *root.glob("examples/*.py"),
        *(root / "map" / name for name in ("index.html", "app.js", "score.js", "style.css")),
        root / "data/map/layer_catalog.csv", *root.glob("data/literature/*.csv"),
    ]
    for path in names:
        if path.name == "test_repository.py":
            continue
        text = re.sub(NAMES, "", path.read_text(encoding="utf-8"))
        if path.name in ("records.py", "test_records.py"):
            text = re.sub(TABLE_TITLES, "", text)
        found = re.search(TURKISH, text)
        assert not found, f"{path.relative_to(root)}: {found[0]}"
