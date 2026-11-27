"""Deterministic history pruning. No LLM, so it cannot fail and sends nothing off the machine."""
import re

PATH_RE = re.compile(r"(?<![\w/])(?:[\w.\-]+/)+[\w.\-]+\.[A-Za-z0-9]{1,6}")
NOTE_RE = re.compile(r"(?i)\b(decid\w*|decision|constraint|must|never|error|fail\w*|traceback|todo)\b")


def text_of(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p.get("text", "") for p in content if isinstance(p, dict))
    return str(content)


def prune(messages, keep_turns=6, max_chars=6000, note_cap=40):
    """Summary text built from older messages plus the last keep_turns messages (truncated).
    Older tool output is dropped entirely. Output is capped at max_chars."""
    rest = [m for m in messages if m.get("role") != "system"]
    recent = rest[-keep_turns:] if keep_turns > 0 else []
    older = rest[: len(rest) - len(recent)]
    paths, notes = [], []
    for message in older:
        if message.get("role") == "tool":
            continue
        for line in text_of(message.get("content")).splitlines():
            for path in PATH_RE.findall(line):
                if path not in paths:
                    paths.append(path)
            if line.strip() and NOTE_RE.search(line):
                notes.append(line.strip()[:300])
    parts = ["Deterministic summary (LLM not used). Older tool output was dropped."]
    if paths:
        parts.append("Files mentioned:\n" + "\n".join(f"- {p}" for p in paths[:60]))
    if notes:
        parts.append("Decisions, constraints and errors:\n" + "\n".join(f"- {n}" for n in notes[-note_cap:]))
    if recent:
        parts.append("Most recent messages (truncated):")
        for message in recent:
            parts.append(f"[{message.get('role')}] " + text_of(message.get("content"))[:800])
    return "\n\n".join(parts)[:max_chars]
