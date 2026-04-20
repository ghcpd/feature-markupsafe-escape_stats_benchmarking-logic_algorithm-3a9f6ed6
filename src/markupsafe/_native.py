def _escape_inner(s: str, /) -> str:
    return (
        s.replace("&", "&amp;")
        .replace(">", "&gt;")
        .replace("<", "&lt;")
        .replace("'", "&#39;")
        .replace('"', "&#34;")
    )


#: Characters that are replaced by :func:`_escape_inner` and their
#: HTML entity replacements.  Useful for inspection and statistics.
ESCAPE_CHARS: dict[str, str] = {
    "&": "&amp;",
    ">": "&gt;",
    "<": "&lt;",
    "'": "&#39;",
    '"': "&#34;",
}


def _escape_inner_with_stats(s: str, /) -> tuple[str, dict[str, int]]:
    """Escape *s* and return ``(escaped, counts)`` where *counts* maps
    each special character to the number of times it was replaced.

    This is used by :func:`~markupsafe.escape_with_stats` to provide
    detailed escape metrics for profiling and benchmarking.
    """
    counts: dict[str, int] = {}
    for char in ESCAPE_CHARS:
        n = s.count(char)
        if n:
            counts[char] = n
    escaped = _escape_inner(s)
    return escaped, counts
