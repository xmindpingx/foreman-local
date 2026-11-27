"""Blocks cloud use when outgoing history looks like it contains credentials. Logs labels only, never matches."""
import re

_PATTERNS = {
    "private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "openai_style": r"\bsk-(?:or-v1-|proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{16,}",
    "groq": r"\bgsk_[A-Za-z0-9]{16,}",
    "github": r"\b(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}",
    "cloudflare": r"\bcf(?:ut|k|at)_[A-Za-z0-9]{20,}",
    "huggingface": r"\bhf_[A-Za-z0-9]{20,}",
    "aws": r"\bAKIA[0-9A-Z]{16}\b",
    "google_api": r"\bAIza[0-9A-Za-z_\-]{30,}",
    "jwt": r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",
    "bearer": r"(?i)\bBearer\s+[A-Za-z0-9._\-]{16,}",
    "assignment": r"(?i)\b(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S{6,}",
}
_COMPILED = {name: re.compile(pattern) for name, pattern in _PATTERNS.items()}


def _text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p.get("text", "") for p in content if isinstance(p, dict))
    return str(content)


def scan_text(text):
    return sorted(name for name, rx in _COMPILED.items() if rx.search(text or ""))


def scan_messages(messages):
    labels = set()
    for message in messages:
        labels.update(scan_text(_text(message.get("content"))))
    return sorted(labels)
