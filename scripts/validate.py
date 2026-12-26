"""Validate entries/*.toml without network access. Exit 1 and print each problem if any fail.

Usage: python scripts/validate.py                    (every entry)
       python scripts/validate.py entries/a.toml     (only these files, duplicates against all)
"""

from __future__ import annotations

import ipaddress
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from common import (
    KINDS,
    METHODS,
    OPTIONAL,
    PROTOCOLS,
    REQUIRED,
    ROOT,
    SLUG,
    Json,
    github_repo,
    host_of,
    load_words,
    normalize_url,
    read_entry,
    slugify,
)
from probe import CAIP2

MAX_BLURB = 140
LINKS = ("url", "docs_url", "endpoint", "facilitator")
PRICE = re.compile(r"\d+(\.\d+)? [A-Za-z][A-Za-z0-9.]{1,9}")
SALES_WORDS = re.compile(
    r"#\s?1\b|\b(best|ultimate|leading|world[- ]class|revolutionary|game[- ]chang\w+|"
    r"cutting[- ]edge|blazing\w*|must[- ]have|unrivall?ed)\b",
    re.IGNORECASE,
)


def _check_types(label: str, fields: Json) -> list[str]:
    problems = []
    for key, value in fields.items():
        if key == "maintainer" and not isinstance(value, bool):
            problems.append(f"{label}: '{key}' must be true or false")
        elif key != "maintainer" and not (isinstance(value, str) and value.strip()):
            problems.append(f"{label}: '{key}' must be a non-empty string")
    return problems


def _is_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _check_link(label: str, key: str, url: str, blocked: list[str]) -> list[str]:
    host = host_of(url)
    if urlsplit(url).scheme != "https" or "." not in host or _is_address(host) or " " in url:
        return [f"{label}: '{key}' must be an https URL on a public host name"]
    if any(host == domain or host.endswith(f".{domain}") for domain in blocked):
        return [f"{label}: '{host}' in '{key}' is a shortener, tunnel, preview host or launchpad"]
    if key != "endpoint" and "?" in url:
        return [f"{label}: '{key}' must have no query string"]
    return []


def _check_service(label: str, fields: Json) -> list[str]:
    problems = []
    if fields["method"] not in METHODS:
        problems.append(f"{label}: method must be one of {', '.join(METHODS)}")
    if not CAIP2.fullmatch(fields["network"]):
        problems.append(
            f"{label}: network '{fields['network']}' is not a CAIP-2 id such as eip155:8453; "
            "copy it from your own 402"
        )
    if not PRICE.fullmatch(fields["price"]):
        problems.append(f"{label}: price must look like '0.01 USDC'")
    return problems


def _check_text(label: str, fields: Json, token_words: list[str]) -> list[str]:
    name, blurb = fields["name"], fields["blurb"]
    problems = []
    pattern = "|".join(re.escape(word) for word in token_words)
    pitch = re.search(rf"(?<!\w)({pattern})(?!\w)", f"{name} {blurb}", re.IGNORECASE)
    if pitch:
        problems.append(
            f"{label}: '{pitch.group(0)}' reads as a token, investment or gambling pitch; "
            "those are not listed"
        )
    if re.match(rf"{re.escape(name)}(?=[\s.,!?:-])", blurb, re.IGNORECASE):
        problems.append(f"{label}: blurb must not start with the name '{name}'")
    if not re.match(r"^[A-Z0-9]", blurb) or not blurb.endswith("."):
        problems.append(f"{label}: blurb must start with a capital letter and end with a period")
    if len(blurb) > MAX_BLURB:
        problems.append(f"{label}: blurb is {len(blurb)} characters; the limit is {MAX_BLURB}")
    if "://" in blurb or "](" in blurb or "`" in blurb:
        problems.append(f"{label}: blurb must be plain text without links or code")
    sales = SALES_WORDS.search(blurb)
    if sales:
        problems.append(f"{label}: blurb must say what it does; remove '{sales.group(0)}'")
    return problems


def check_entry(entry: Json, blocked: list[str], token_words: list[str]) -> list[str]:
    label = f"entries/{entry['slug']}.toml"
    fields = {k: v for k, v in entry.items() if k != "slug"}
    kind = fields.get("kind")
    if kind not in KINDS:
        return [f"{label}: kind must be one of {', '.join(KINDS)}"]
    problems = [
        f"{label}: missing required field '{key}' for a {kind}"
        for key in REQUIRED[kind]
        if key not in fields
    ]
    unknown = set(fields) - set(REQUIRED[kind]) - set(OPTIONAL[kind])
    if unknown:
        problems.append(f"{label}: a {kind} has no field(s) {', '.join(sorted(unknown))}")
    problems = problems or _check_types(label, fields)
    if problems:
        return problems
    if not SLUG.fullmatch(entry["slug"]) or entry["slug"] != slugify(fields["name"]):
        problems.append(
            f"{label}: file name must match the name; rename it to "
            f"entries/{slugify(fields['name'])}.toml"
        )
    if fields["protocol"] not in PROTOCOLS:
        problems.append(f"{label}: protocol must be one of {', '.join(PROTOCOLS)}")
    for key in LINKS:
        if key in fields:
            problems += _check_link(label, key, fields[key], blocked)
    if kind == "service":
        problems += _check_service(label, fields)
    if kind in ("sdk", "tool") and github_repo(fields["url"]) is None:
        problems.append(f"{label}: the url of an {kind} must be its GitHub repository or folder")
    return problems + _check_text(label, fields, token_words)


def validate(root: Path = ROOT, only: set[str] | None = None) -> list[str]:
    """Check every entry, or only the slugs in `only` (duplicates are checked against all)."""
    blocked = load_words("blocked_domains.txt", root)
    token_words = load_words("token_words.txt", root)
    problems: list[str] = []
    seen: dict[str, str] = {}
    for path in sorted((root / "entries").glob("*.toml")):
        selected = only is None or path.stem in only
        entry, error = read_entry(path)
        if entry is None:
            problems += [str(error)] if selected else []
            continue
        if selected:
            problems += check_entry(entry, blocked, token_words)
        links = {normalize_url(str(entry[key])) for key in ("url", "endpoint") if key in entry}
        for key in sorted(links):
            other = seen.setdefault(key, path.stem)
            if other != path.stem and (selected or other in (only or ())):
                new, old = (path.stem, other) if selected else (other, path.stem)
                problems.append(
                    f"entries/{new}.toml: {key} is already in entries/{old}.toml; edit that file "
                    "instead"
                )
    return problems


def main(argv: list[str], root: Path = ROOT) -> int:
    missing = [arg for arg in argv if not (root / "entries" / f"{Path(arg).stem}.toml").exists()]
    if missing:
        print("\n".join(f"{arg}: file not found" for arg in missing))
        return 1
    only = {Path(arg).stem for arg in argv} if argv else None
    problems = validate(root, only)
    for problem in problems:
        print(problem)
    checked = len(only) if only is not None else len(list((root / "entries").glob("*.toml")))
    print(f"{checked} entries checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
