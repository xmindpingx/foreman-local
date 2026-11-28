"""Build service rotation: pick the next service in a fixed order, and move on only on a quota failure."""

ORDER = {
    "ios": ["expo-eas", "codemagic", "github-macos"],
    "android": ["expo-eas", "github-linux"],
}

# Verbatim out-of-quota messages go here once they are verified (see
# docs/superpowers/specs/2026-11-27-build-rotation-findings.md). Empty means nothing is
# classified as quota, so the runner stops on every failure.
QUOTA_PATTERNS: list[str] = []


def classify_failure(output: str, exit_code: int, patterns: list[str] | None = None) -> str:
    """Return "quota" only when the output contains a known out-of-quota message; otherwise "other"."""
    if not output:
        return "other"
    pats = QUOTA_PATTERNS if patterns is None else patterns
    for pat in pats:
        if pat and pat in output:
            return "quota"
    return "other"


def next_service(platform: str, exhausted: set[str]) -> str | None:
    """First service for the platform that is not exhausted, or None when all are."""
    if platform not in ORDER:
        raise ValueError(f"unknown platform: {platform}")
    for service in ORDER[platform]:
        if service not in exhausted:
            return service
    return None
