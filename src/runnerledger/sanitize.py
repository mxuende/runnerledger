"""Helpers for rendering untrusted workflow metadata safely."""

from __future__ import annotations

import re

_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)")


def clean_text(value: object, *, multiline: bool = False) -> str:
    """Remove terminal escapes and non-printable control characters.

    Workflow names, job names and evidence come from repository files and must
    be treated as untrusted when rendered into a terminal, Markdown or HTML.
    """

    text = _ANSI_RE.sub("", str(value))
    if multiline:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        return "".join(
            ch for ch in text if ch in "\n\t" or (ord(ch) >= 32 and not 0x7F <= ord(ch) <= 0x9F)
        )
    text = " ".join(text.split())
    return "".join(ch for ch in text if ord(ch) >= 32 and not 0x7F <= ord(ch) <= 0x9F)
