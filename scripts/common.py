"""Shared loading helpers for validate.py, probe.py, pr_check.py, render.py and health.py."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
KINDS = ("service", "facilitator", "sdk", "tool")
PROTOCOLS = ("x402", "mpp")
METHODS = ("GET", "POST")
BASE = ("name", "kind", "protocol", "url", "docs_url", "blurb")
REQUIRED = {
    "service": (*BASE, "endpoint", "method", "network", "asset", "price"),
    "facilitator": (*BASE, "endpoint"),
    "sdk": BASE,
    "tool": BASE,
}
OPTIONAL = {
    "service": ("facilitator", "maintainer"),
    "facilitator": ("maintainer",),
    "sdk": ("maintainer",),
    "tool": ("maintainer",),
}
GENERATED = ("README.md", "entries.json", "data/health.json")
GENERATED_DIRS = ("docs/",)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
GITHUB = re.compile(r"https://github\.com/([A-Za-z0-9-]+/[A-Za-z0-9_.-]+)(?:/tree/[^?#]+)?")
Json = dict[str, Any]


def is_generated(path: str) -> bool:
    return path in GENERATED or path.startswith(GENERATED_DIRS)


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().rstrip(".")


def normalize_url(url: str) -> str:
    """Key used to spot duplicates: no scheme, www, query, fragment or trailing slash."""
    parts = urlsplit(url.strip())
    return f"{host_of(url).removeprefix('www.')}{parts.path.rstrip('/')}"


def github_repo(url: str) -> str | None:
    match = GITHUB.fullmatch(url)
    return match.group(1) if match else None


def load_toml(name: str, root: Path = ROOT) -> Json:
    return tomllib.loads((root / "data" / name).read_text(encoding="utf-8"))


def load_words(name: str, root: Path = ROOT) -> list[str]:
    """Lines of a text file in data/, without comments."""
    lines = (root / "data" / name).read_text(encoding="utf-8").splitlines()
    return [line.strip().lower() for line in lines if line.strip() and not line.startswith("#")]


def read_entry(path: Path) -> tuple[Json | None, str | None]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return None, f"entries/{path.name}: not valid TOML ({exc})"
    except UnicodeDecodeError:
        return None, f"entries/{path.name}: not UTF-8 text"
    return {**data, "slug": path.stem}, None


def load_entries(root: Path = ROOT) -> list[Json]:
    entries = []
    for path in sorted((root / "entries").glob("*.toml")):
        entry, error = read_entry(path)
        if entry is None:
            raise ValueError(error)
        entries.append(entry)
    return entries


def load_health(root: Path = ROOT) -> Json:
    path = root / "data" / "health.json"
    if not path.exists():
        return {"checked": None, "entries": {}}
    data: Json = json.loads(path.read_text(encoding="utf-8"))
    return data
