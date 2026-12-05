"""Pinned constants for the click 8.5.1 task set."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPECS_DIR = Path(__file__).resolve().parent / "specs"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


@dataclass(frozen=True)
class RepoTarget:
    url: str = "https://github.com/pallets/click.git"
    tag: str = "8.5.1"
    base_commit: str = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
    package: str = "click"
    src_subdir: str = "src/click"
    tests_subdir: str = "tests"


# Docker base image, pinned by digest for reproducible builds.
BASE_IMAGE = (
    "python:3.13-slim-bookworm@sha256:"
    "f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3"
)
PYTEST_VERSION = "9.2.0"
FLIT_CORE_VERSION = "3.12.0"
TASK_ORG = "dinotitans"
TEAM = "DinoTitans"
TEAM_LEAD = "Indresh"
