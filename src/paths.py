"""Locate user files without evaluating shell commands or guessing between duplicates."""

import os
import shlex
from pathlib import Path
from urllib.parse import unquote, urlsplit


def locate(raw, root, start=None, home=None):
    start = start or Path(os.environ.get("FLYOVER_START_DIR", os.getcwd()))
    home = home or Path.home()
    raw = raw.strip()
    if not raw:
        return (root / "inputs/Flyover_3D_Master_Model.xlsx").resolve(strict=True)
    if raw.startswith(("'", '"')) or "\\" in raw:
        parts = shlex.split(raw)
        if len(parts) != 1:
            raise ValueError("Provide one file at a time. Drag it from Finder.")
        raw = parts[0]
    if raw.startswith("file://"):
        url = urlsplit(raw)
        if url.netloc not in ("", "localhost"):
            raise ValueError("Choose a local file.")
        raw = unquote(url.path)
    for prefix in ("$HOME/", "${HOME}/"):
        if raw.startswith(prefix):
            raw = str(home / raw[len(prefix) :])
    path = Path(raw).expanduser()
    dirs = [start, root]
    if raw == path.name:
        dirs.extend(
            [root / "inputs", home / "Downloads", home / "Desktop", home / "Documents"]
        )
    candidates = list(dict.fromkeys((folder / path).resolve() for folder in dirs))
    matches = [p for p in candidates if p.is_file()]
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise ValueError(
            "Multiple matches. Paste the full path of one file:\n"
            + "\n".join(map(str, matches))
        )
    raise FileNotFoundError(
        "Drag a file from Finder or paste its full path. Checked:\n"
        + "\n".join(map(str, candidates))
    )
