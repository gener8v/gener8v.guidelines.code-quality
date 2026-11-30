"""Rule 7.2: delete files that nothing uses."""

from __future__ import annotations

import posixpath
import re
from collections import Counter
from functools import lru_cache

from cq_measure.codebase import (
    JAVASCRIPT_LANGUAGES,
    is_declaration,
    is_entry_point,
    is_testish,
)

GRAPH_LANGUAGES = JAVASCRIPT_LANGUAGES | {"python"}


def reference_tokens(path: str) -> list[str]:
    """Return the ways another file may name this file: its file name, short path, or dotted module."""
    stem_path = posixpath.splitext(path)[0]
    parts = stem_path.split("/")
    tokens = [posixpath.basename(path)]
    if len(parts) >= 2:
        tokens.append("/".join(parts[-2:]))
        if path.endswith(".py"):
            tokens.append(".".join(parts[-2:]))
    return tokens


_RUN = re.compile(r"[\w./-]+")
_PLAIN = re.compile(r"[\w./-]+\Z")


def count_tokens(text: str, tokens: set[str], longest: int) -> Counter:
    """Count each token where `(?<![\\w.-])token(?![\\w-])` matches, in one pass over `text`.

    A match lies inside a run of `[\\w./-]` characters. It starts at the start of
    the run or after a `/`, and it ends at the end of the run or before a `.` or
    a `/`. Only the tokens made of run characters are counted this way.
    """
    counts: Counter = Counter()
    for run in _RUN.finditer(text):
        counts.update(word for word in _spans(run.group(), longest) if word in tokens)
    return counts


def _spans(word: str, longest: int):
    """Yield each substring of `word` that can be a token match, up to `longest` characters."""
    starts = [0] + [index + 1 for index, char in enumerate(word) if char == "/"]
    ends = sorted({len(word)} | {index for index, char in enumerate(word) if char in "./"})
    for begin in starts:
        yield from (word[begin:finish] for finish in ends if begin < finish <= begin + longest)


class _Corpus:
    """How often each reference token of the candidate files occurs in the repository."""

    def __init__(self, workspace, tokens: set[str]):
        self.plain = {token for token in tokens if _PLAIN.match(token)}
        self.longest = max((len(token) for token in self.plain), default=0)
        self.texts = [source.text for source in workspace.files]
        self.counts: Counter = Counter()
        for text in self.texts:
            self.counts.update(count_tokens(text, self.plain, self.longest))

    def mentioned_outside(self, token: str, own_text: str) -> bool:
        if token in self.plain:
            return self.counts[token] > count_tokens(own_text, {token}, len(token))[token]
        pattern = _token_pattern(token)
        return sum(len(pattern.findall(text)) for text in self.texts) > len(pattern.findall(own_text))


@lru_cache(maxsize=4096)
def _token_pattern(token: str) -> re.Pattern:
    return re.compile(r"(?<![\w.-])" + re.escape(token) + r"(?![\w-])")


def _candidate(workspace, source) -> bool:
    if source.language not in GRAPH_LANGUAGES or is_testish(source.path) or is_declaration(source.path):
        return False
    if workspace.graph.importers.get(source.path) or workspace.generated(source):
        return False
    return not is_entry_point(source, workspace.config["entry_points"])


def check_orphan_file(workspace, emit) -> None:
    candidates = [source for source in workspace.sources if _candidate(workspace, source)]
    if not candidates:
        return
    corpus = _Corpus(workspace, {token for source in candidates for token in reference_tokens(source.path)})
    for source in candidates:
        if any(corpus.mentioned_outside(token, source.text) for token in reference_tokens(source.path)):
            continue
        emit.flag((source.path, None), "No file imports or names this file, and it is not an entry point. Delete it, or add it to `entry_points`.")
