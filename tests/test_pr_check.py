from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from conftest import SERVICE, write_entry
from pr_check import check_pr, main

NEW = {
    **SERVICE,
    "name": "New API",
    "url": "https://new.example",
    "endpoint": "https://api.new.example/v1",
}


@pytest.mark.parametrize(
    "path", ["README.md", "entries.json", "data/health.json", "docs/x402-or-mpp.md"]
)
def test_pr_touching_generated_file_fails(repo: Path, path: str) -> None:
    write_entry(repo, "new-api", NEW)
    problems = check_pr([("A", "entries/new-api.toml"), ("M", path)], repo)
    assert len(problems) == 1 and problems[0].startswith(f"{path} is generated after merge")


def test_one_entry_per_pr_and_nothing_else(repo: Path) -> None:
    write_entry(repo, "new-api", NEW)
    two = [("A", "entries/new-api.toml"), ("M", "entries/example-sdk.toml")]
    assert check_pr(two, repo)[0].startswith("one entry per PR; this PR changes 2")
    mixed = [("A", "entries/new-api.toml"), ("M", "data/spec.toml")]
    assert "also changed: data/spec.toml" in check_pr(mixed, repo)[0]


def _git(repo: Path, *args: str) -> None:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)


def test_one_valid_entry_file_passes(repo: Path) -> None:
    _git(repo, "init", "-b", "develop")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "base")
    _git(repo, "checkout", "-b", "pr")
    write_entry(repo, "new-api", NEW)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "add")
    assert main(["--base", "develop"], repo) == 0
    out = repo / "outputs"
    assert main(["--base", "develop", "--outputs", str(out)], repo) == 0
    assert out.read_text() == "code=false\nentries=entries/new-api.toml\n"
