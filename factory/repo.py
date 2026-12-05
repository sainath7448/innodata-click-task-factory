"""Clone and pin the target repository, and check that the commit matches the tag."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from .config import RepoTarget


def git(repo: Path, *args: str, check: bool = True) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )
    return out.stdout.strip()


@dataclass
class CommitCheck:
    base_commit: str
    tag: str
    tag_commit: str
    describe: str
    matches: bool
    subject: str
    commit_date: str


def ensure_clone(target: RepoTarget, dest: Path) -> Path:
    if not (dest / ".git").exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", target.url, str(dest)], check=True)
    else:
        git(dest, "fetch", "-q", "--tags", "origin", check=False)
    git(dest, "checkout", "-q", "--detach", target.base_commit)
    return dest


def verify_commit(target: RepoTarget, repo: Path) -> CommitCheck:
    tag_commit = git(repo, "rev-parse", f"{target.tag}^{{commit}}", check=False)
    describe = git(repo, "describe", "--tags", "--exact-match", target.base_commit,
                   check=False)
    subject = git(repo, "log", "-1", "--format=%s", target.base_commit)
    date = git(repo, "log", "-1", "--format=%cI", target.base_commit)
    return CommitCheck(
        base_commit=target.base_commit,
        tag=target.tag,
        tag_commit=tag_commit,
        describe=describe,
        matches=tag_commit == target.base_commit,
        subject=subject,
        commit_date=date,
    )


def add_worktree(repo: Path, path: Path, commit: str) -> Path:
    if path.exists():
        remove_worktree(repo, path)
    git(repo, "worktree", "add", "-q", "--detach", str(path), commit)
    return path


def remove_worktree(repo: Path, path: Path) -> None:
    git(repo, "worktree", "remove", "--force", str(path), check=False)
    git(repo, "worktree", "prune", check=False)
