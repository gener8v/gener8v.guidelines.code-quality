"""Read the last commit of a repository: its id, its files, and a cache of its cross-file findings.

The cross-file findings of a commit do not change, so the hook measures each
check once and keeps its findings in `<git directory>/cq-measure/head-findings.json`,
keyed by the commit, the version of cq-measure, the configuration, and the
TypeScript package. Only the newest key is kept.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path

from cq_measure import __version__
from cq_measure.reporting import Finding

CACHE_NAME = "head-findings.json"


def head_commit(root: Path) -> str | None:
    """Return the id of `HEAD`, or None when there is no commit or git fails."""
    return _git(root, "rev-parse", "--verify", "--quiet", "HEAD")


def write_committed(root: Path, paths: list[str], destination: Path) -> list[str]:
    """Write the `HEAD` version of each path under `destination`, and return the paths that `HEAD` has.

    An OSError (git cannot run) propagates; the hook then lets the agent stop.
    """
    written = []
    for path in paths:
        result = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{path}"], capture_output=True, check=False)
        if result.returncode == 0:
            target = destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result.stdout)
            written.append(path)
    return written


def extract_head(root: Path, destination: Path) -> bool:
    """Write all the files of `HEAD` under `destination`. Return False when git or tar fails."""
    try:
        archive = subprocess.Popen(["git", "-C", str(root), "archive", "--format=tar", "HEAD"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        extract = subprocess.run(["tar", "-x", "-C", str(destination)], stdin=archive.stdout, capture_output=True, check=False)
        archive.stdout.close()
        return archive.wait() == 0 and extract.returncode == 0
    except OSError:
        return False


def cache_key(commit: str, config: dict) -> str:
    """Return the key of the cached findings for this commit, cq-measure version, configuration, and TypeScript package."""
    configuration = json.dumps(config, sort_keys=True).encode("utf-8")
    typescript = os.environ.get("CQ_TYPESCRIPT", "")
    return f"{commit}:{__version__}:{hashlib.sha256(configuration).hexdigest()[:16]}:{typescript}"


def read_cache(root: Path, key: str) -> dict[str, list[Finding]]:
    """Return the cached findings for `key`, by check id. A check that is not cached has no entry."""
    path = _cache_path(root)
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path else None
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("key") != key or not isinstance(data.get("checks"), dict):
        return {}
    return {check: [Finding(**item) for item in items] for check, items in data["checks"].items()}


def write_cache(root: Path, key: str, by_check: dict[str, list[Finding]]) -> None:
    """Replace the cache with the findings for `key`, by check id. A failure to write is not an error: the cache is optional."""
    path = _cache_path(root)
    if path is None:
        return
    checks = {check: [finding.to_dict() for finding in findings] for check, findings in by_check.items()}
    try:
        path.parent.mkdir(exist_ok=True)
        partial = path.with_suffix(".partial")
        partial.write_text(json.dumps({"key": key, "checks": checks}), encoding="utf-8")
        partial.replace(path)
    except OSError:
        return


@contextmanager
def typescript_of(root: Path, edited: list[str]):
    """Measure copies with the TypeScript package of the repository, because a copy has no node_modules."""
    package = None if os.environ.get("CQ_TYPESCRIPT") else typescript_package(root, edited)
    if package is None:
        yield
        return
    os.environ["CQ_TYPESCRIPT"] = str(package)
    try:
        yield
    finally:
        del os.environ["CQ_TYPESCRIPT"]


def typescript_package(root: Path, edited: list[str]) -> Path | None:
    """Return the `node_modules/typescript` nearest to an edited file, up to the root, or None."""
    for path in [*edited, "."]:
        directory = (root / path).parent if path != "." else root
        while directory == root or root in directory.parents:
            package = directory / "node_modules" / "typescript"
            if (package / "package.json").is_file():
                return package
            if directory == root:
                break
            directory = directory.parent
    return None


def _cache_path(root: Path) -> Path | None:
    git_directory = _git(root, "rev-parse", "--absolute-git-dir")
    return Path(git_directory) / "cq-measure" / CACHE_NAME if git_directory else None


def _git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else None
