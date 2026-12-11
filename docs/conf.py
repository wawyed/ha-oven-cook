import json
from pathlib import Path

project = "Oven Cook"
author = "wawyed"
copyright = "2026, wawyed"
release = json.loads((Path(__file__).parent.parent / "package.json").read_text(encoding="utf-8"))["version"]

extensions = ["myst_parser"]
myst_heading_anchors = 3
exclude_patterns = ["_build"]
html_theme = "sphinx_rtd_theme"
