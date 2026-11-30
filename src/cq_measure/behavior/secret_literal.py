"""Rule 16.1: no secrets in the repository. Output shows only the first four characters."""

from __future__ import annotations

import re

from cq_measure.codebase import is_testish

TOKEN_PATTERNS = (
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("API key", re.compile(r"\bsk-(?:[A-Za-z0-9]+-)*[A-Za-z0-9_]{20,}")),
)
_ASSIGNMENT = re.compile(
    r"""(?i)\b([\w-]*(?:password|passwd|secret|token|api[_-]?key)[\w-]*)["']?\s*(?::=|=|:)\s*(["'])([^"'\s]{8,})\2"""
)
_NOT_SECRET_NAME = re.compile(
    r"(?i)(url|uri|endpoint|path|field|name|type|label|_id$|-id$|header|param|length|min|max|pattern|regex|hint|"
    r"prompt|placeholder|env|file|prefix|suffix|count|expir|ttl|limit|kind|arn|tokeniz|tokens|policy|key_id|keyid|encoding|tiktoken)"
)
_PLACEHOLDER = re.compile(r"(?i)(example|sample|dummy|placeholder|changeme|your|xxxx|\*\*\*|\.\.\.|redacted|fake|test)")
_NOT_A_VALUE = re.compile(r"^(?:[a-z_.\-]+|[A-Z_.\-]+|[$<{%].*|https?:.*|\.?/.*|(?i:env\(.*))$")
_IDENTIFIER = re.compile(r"^[A-Za-z_]+$")
_PASSWORD_NAME = re.compile(r"pass(?:word|wd|phrase)?|pwd", re.I)
_PEM_BODY = re.compile(r"[A-Za-z0-9+/=]")
MIN_PEM_BODY = 100
ASSIGNMENT_SUFFIXES = (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rb", ".java", ".kt", ".cs",
                       ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".env", ".properties", ".tf", ".sh")
LOCK_FILES = re.compile(r"(?:^|/)(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|Cargo\.lock|go\.sum)$")


def mask(value: str) -> str:
    """Show the first four characters only."""
    return value[:4] + "****"


def token_findings(text: str) -> list[tuple[int, str]]:
    """Return (line, message) for well-known token formats."""
    found = []
    for label, pattern in TOKEN_PATTERNS:
        for match in pattern.finditer(text):
            value = match.group()
            if looks_fake(value) or (label == "API key" and not _mixed(value.rsplit("-", 1)[-1])):
                continue
            if label == "private key" and not _has_pem_body(text, match.end()):
                continue
            found.append((text.count("\n", 0, match.start()) + 1, f"Possible {label} `{mask(value)}`."))
    return found


def _has_pem_body(text: str, start: int) -> bool:
    """Return True when at least 100 base64 characters follow the BEGIN line, before the END line."""
    end = text.find("-----END", start)
    body = text[start : end if end != -1 else start + 4000]
    return len(_PEM_BODY.findall(body)) >= MIN_PEM_BODY


def looks_fake(value: str) -> bool:
    """Return True for placeholders and test values: `EXAMPLE`, `xxxx`, or runs like `abcde` or `12345`."""
    if _PLACEHOLDER.search(value):
        return True
    lowered = value.lower()
    run = 1
    for previous, current in zip(lowered, lowered[1:]):
        run = run + 1 if ord(current) - ord(previous) in (0, 1) and current.isalnum() else 1
        if run >= 5:
            return True
    return False


def _mixed(value: str) -> bool:
    has_digit = any(char.isdigit() for char in value)
    return has_digit and any(char.isalpha() for char in value)


def assignment_findings(text: str) -> list[tuple[int, str]]:
    """Return (line, message) for `password = "..."` style literals that look like real values."""
    found = []
    for match in _ASSIGNMENT.finditer(text):
        name, value = match.group(1), match.group(3)
        if looks_secret(name, value):
            found.append((text.count("\n", 0, match.start()) + 1, f"`{name}` is set to the literal `{mask(value)}`."))
    return found


def looks_secret(name: str, value: str) -> bool:
    """Return True for a secret-like name with a value that is not a placeholder, a word, or a path.

    A value made only of letters and underscores is an identifier (`appRoleAssignmentRequired`),
    except when the name is a password: a password can be letters only.
    """
    if _NOT_SECRET_NAME.search(name) or looks_fake(value) or _NOT_A_VALUE.match(value):
        return False
    if _IDENTIFIER.match(value) and not _PASSWORD_NAME.search(name):
        return False
    return _mixed_case(value) and len(set(value)) >= 4 and _varied(value)


def _mixed_case(value: str) -> bool:
    return _mixed(value) or (any(c.isupper() for c in value) and any(c.islower() for c in value))


def _varied(value: str) -> bool:
    """Return True for a value with a digit, or with at least 10 different characters."""
    return any(c.isdigit() for c in value) or len(set(value)) >= 10


def check_secret_literal(workspace, emit) -> None:
    advice = "Load it from the environment or a secret store, and rotate it if it is real."
    for source in workspace.files:
        if LOCK_FILES.search(source.path):
            continue
        found = token_findings(source.text)
        if source.path.endswith(ASSIGNMENT_SUFFIXES) and not is_testish(source.path):
            found += assignment_findings(source.text)
        for line, message in found:
            emit.flag((source.path, line), f"{message} {advice}")
