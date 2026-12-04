# Copyright (c) 2026 Robin Mordasiewicz. MIT License.

"""Exercise current reconciler identities against a real protected-file diff."""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

import pytest

from scripts.verify_governance import main

if TYPE_CHECKING:
    from pathlib import Path

SOURCE = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture
def guarded_diff(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Create an actual governed edit with no inherited GitHub authorization."""
    for name in ("GITHUB_EVENT_PATH", "GITHUB_HEAD_REF", "GITHUB_REPOSITORY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    for args in (
        ["init", "-q"],
        ["config", "user.name", "Synthetic governance fixture"],
        ["config", "user.email", "fixture@example.com"],
    ):
        subprocess.run(["git", *args], check=True, capture_output=True)
    (tmp_path / "README.md").write_text("original\n")
    manifest = tmp_path / "governance.json"
    manifest.write_text(json.dumps({"protected_files": ["README.md"]}))
    subprocess.run(["git", "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "original"], check=True, capture_output=True)
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    (tmp_path / "README.md").write_text("governed update\n")
    subprocess.run(["git", "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "update"], check=True, capture_output=True)
    return ["--base", base, "--head", "HEAD", "--governance-json", str(manifest)]


def _context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    prefix: str = "governance/reconcile",
) -> tuple[Path, dict]:
    branch = f"{prefix}-{SOURCE[:12]}-managed"
    repository = {"full_name": "example/managed"}
    event = {
        "repository": repository,
        "pull_request": {
            "base": {"repo": repository},
            "head": {"ref": branch, "repo": repository},
            "body": f"<!-- governance-reconciler source={SOURCE} desired-tree={'0' * 64} -->\n",
        },
    }
    path = tmp_path / "event.json"
    path.write_text(json.dumps(event))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))
    monkeypatch.setenv("GITHUB_HEAD_REF", branch)
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/managed")
    return path, event


@pytest.mark.parametrize("prefix", ["governance/reconcile", "governance/sync-managed-files"])
def test_matching_reconciler_event_authorizes_governed_diff(
    guarded_diff: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    prefix: str,
) -> None:
    """Current producer names pass with matching repository, ref and source evidence."""
    _context(tmp_path, monkeypatch, prefix)
    assert main(guarded_diff) == 0


@pytest.mark.parametrize(
    "case",
    [
        "fork",
        "base",
        "repository",
        "head-ref",
        "suffix",
        "source",
        "tree",
        "receipt",
        "missing-event",
        "prefix",
    ],
)
def test_mismatched_reconciler_context_preserves_governed_file_rejection(
    guarded_diff: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    """A branch name alone never authorizes an unrelated or incomplete PR event."""
    path, event = _context(tmp_path, monkeypatch)
    pull = event["pull_request"]
    if case == "fork":
        pull["head"]["repo"] = {"full_name": "example/fork"}
    elif case == "base":
        pull["base"]["repo"] = {"full_name": "example/other"}
    elif case == "repository":
        event["repository"] = {"full_name": "example/other"}
    elif case == "head-ref":
        pull["head"]["ref"] += "-other"
    elif case == "suffix":
        branch = f"governance/reconcile-{SOURCE[:12]}-other"
        monkeypatch.setenv("GITHUB_HEAD_REF", branch)
        pull["head"]["ref"] = branch
    elif case == "source":
        pull["body"] = pull["body"].replace(SOURCE, "a" * 40)
    elif case == "tree":
        pull["body"] = pull["body"].replace("0" * 64, "g" * 64)
    elif case == "receipt":
        pull.pop("body")
    elif case == "missing-event":
        monkeypatch.delenv("GITHUB_EVENT_PATH")
    else:
        branch = f"governance/reconcile-lookalike-{SOURCE[:12]}-managed"
        monkeypatch.setenv("GITHUB_HEAD_REF", branch)
        pull["head"]["ref"] = branch
    path.write_text(json.dumps(event))
    assert main(guarded_diff) == 1
