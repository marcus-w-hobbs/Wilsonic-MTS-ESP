"""Bridge to the real-C++ research CLI (tests/research_cli).

Builds the CLI on demand (make -C tests research_cli) and exposes typed
wrappers. The CLI compiles the plugin's actual tuning sources; every scale
degree comes back with its raw IEEE-754 bits so Python-side comparisons
can be exact.

The counts it reports are whatever the checked-out Source/ computes. Since
PR #61 that is the cents tolerance, and since PR #150 (issue #117) the
analyzer keeps triads that wrap past the octave; before PR #150 the counts
were post wrap-drop. cli_source() records which source tree a result was
made from, so a receipt says whether Source/ matched a commit.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TESTS_DIR = REPO_ROOT / "tests"
CLI = TESTS_DIR / "research_cli"


def cli_source() -> dict:
    """The commit the CLI's sources come from, and whether Source/ or
    tests/ differ from it in the working tree (a provisional run against an
    unmerged plugin branch shows up here as modified files)."""
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True,
            check=True).stdout.strip()
    try:
        head = git("rev-parse", "HEAD")
        modified = [line for line in git(
            "diff", "--name-only", "HEAD", "--", "Source", "tests").splitlines()
            if line]
    except (subprocess.CalledProcessError, OSError):
        return {"commit": "unknown", "modified_vs_commit": []}
    return {"commit": head, "modified_vs_commit": modified}


def build_cli() -> None:
    result = subprocess.run(
        ["make", "-C", str(TESTS_DIR), "research_cli"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"research_cli build failed:\n{result.stderr}")


def _run(args: list[str]) -> dict:
    if not CLI.exists():
        build_cli()
    result = subprocess.run(
        [str(CLI), *args], capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"research_cli {args} failed:\n{result.stderr}")
    return json.loads(result.stdout)


def hexany(seeds: list[float]) -> dict:
    """Real plugin hexany: {'scale': [{'float', 'bits'}...],
    'proportional': N, 'subcontrary': N, 'geometric': N} as the analyzer
    reports them (wrapped triads included since PR #150)."""
    if len(seeds) != 4:
        raise ValueError("hexany needs 4 seeds")
    return _run(["hexany", *[repr(float(s)) for s in seeds]])


def mos(generator: float, level: int) -> dict:
    """Real Brun MOS at murchana 0 (plugin default)."""
    return _run(["mos", repr(float(generator)), str(int(level))])
