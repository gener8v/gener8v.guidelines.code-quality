"""Find the dependencies that a turn added to a manifest that the last commit has (rule 15.2).

The supported manifests are package.json, requirements*.txt and *.in,
pyproject.toml, Cargo.toml, and go.mod. TOML needs Python 3.11 or later
(`tomllib`); on Python 3.10, pyproject.toml and Cargo.toml are not read. A new
manifest is not compared, because a new project usually comes from a request.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path, PurePosixPath

from cq_measure.reporting import Finding

try:
    import tomllib
except ImportError:  # Python 3.10: TOML manifests are not read.
    tomllib = None

CHECK = "new-dependency"
RULE = "15.2"
_REQUIREMENTS = re.compile(r"^requirements.*\.(txt|in)$")
_PEP508_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_NODE_SECTIONS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
_CARGO_SECTIONS = ("dependencies", "dev-dependencies", "build-dependencies")
_GO_DIRECTIVES = ("require", "replace", "exclude", "retract", "module", "go", "toolchain", "godebug")


def added_dependencies(root: Path, edited: list[str]) -> list[Finding]:
    """Return one warn finding for each dependency that an edited manifest has and its last commit does not."""
    findings = []
    for path in edited:
        reader = _reader_for(PurePosixPath(path).name)
        before = _committed_text(root, path) if reader else None
        if before is None or not (root / path).is_file():
            continue
        text = (root / path).read_text(encoding="utf-8", errors="replace")
        for name in sorted(_names(reader, text) - _names(reader, before)):
            findings.append(Finding(path, _line_of(text, name), RULE, CHECK, "warn", _message(name)))
    return findings


def _message(name: str) -> str:
    return (
        f"Adds the dependency `{name}`. Get the approval of the user before you add a dependency, "
        "and prefer the standard library or a dependency that the project already has (rules 15.1 and 15.2). "
        "If the user asked for this package, say so in your answer."
    )


def _reader_for(name: str):
    if name == "package.json":
        return _package_json
    if _REQUIREMENTS.match(name):
        return _requirements
    if name == "go.mod":
        return _go_mod
    if name in ("pyproject.toml", "Cargo.toml") and tomllib is not None:
        return _pyproject if name == "pyproject.toml" else _cargo
    return None


def _names(reader, text: str) -> set[str]:
    try:
        return reader(text)
    except (ValueError, TypeError, AttributeError):
        return set()


def _package_json(text: str) -> set[str]:
    data = json.loads(text)
    return {name for section in _NODE_SECTIONS for name in (data.get(section) or {})}


def _requirements(text: str) -> set[str]:
    names = set()
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        match = _PEP508_NAME.match(line) if line and not line.startswith("-") else None
        if match:
            names.add(_python_name(match.group(1)))
    return names


def _pyproject(text: str) -> set[str]:
    data = tomllib.loads(text)
    project = data.get("project", {})
    specs = list(project.get("dependencies", []))
    for group in [*project.get("optional-dependencies", {}).values(), *data.get("dependency-groups", {}).values()]:
        specs += [spec for spec in group if isinstance(spec, str)]
    names = {_python_name(match.group(1)) for match in map(_PEP508_NAME.match, specs) if match}
    poetry = data.get("tool", {}).get("poetry", {})
    tables = [poetry.get("dependencies", {}), poetry.get("dev-dependencies", {})]
    tables += [group.get("dependencies", {}) for group in poetry.get("group", {}).values()]
    names |= {_python_name(name) for table in tables for name in table if name != "python"}
    return names


def _cargo(text: str) -> set[str]:
    data = tomllib.loads(text)
    tables = [data.get(section, {}) for section in _CARGO_SECTIONS]
    tables += [target.get(section, {}) for target in data.get("target", {}).values() for section in _CARGO_SECTIONS]
    return {name for table in tables for name in table}


def _go_mod(text: str) -> set[str]:
    return {words[0] for words in _go_requirements(text) if len(words) >= 2 and words[1].startswith("v")}


def _go_requirements(text: str):
    """Yield the words of each direct requirement, in a `require` block or on a `require` line."""
    block = None
    for raw in text.splitlines():
        words = raw.split("//", 1)[0].replace("(", " ( ").split()
        if not words or "// indirect" in raw:
            continue
        if words == [")"]:
            block = None
        elif words[0] in _GO_DIRECTIVES:
            block = words[0] if "(" in words else None
            if words[0] == "require" and block is None:
                yield words[1:]
        elif block == "require":
            yield words


def _python_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _line_of(text: str, name: str) -> int | None:
    pattern = re.compile(r"(?<![\w.-])" + "[-_.]".join(map(re.escape, re.split(r"[-_.]", name))) + r"(?![\w.-])", re.IGNORECASE)
    for number, line in enumerate(text.splitlines(), start=1):
        if pattern.search(line):
            return number
    return None


def _committed_text(root: Path, path: str) -> str | None:
    try:
        result = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{path}"], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None
