import re

_SECRET_PATTERNS = (
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub access token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    (
        "credential-like value",
        re.compile(
            r"""(?i)\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|password)\b"""
            r"""\s*[:=]\s*['"]?([A-Za-z0-9_.~+/=-]{16,})"""
        ),
    ),
    (
        "private key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ),
)
_PRIVATE_KEY_BLOCK_PATTERN = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?"
    r"-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
)


def redact_source_secrets(content: str) -> str:
    """Redact recognized credentials before source context is stored or displayed."""
    redacted = _PRIVATE_KEY_BLOCK_PATTERN.sub("[REDACTED PRIVATE KEY]", content)

    def replace_match(match: re.Match[str]) -> str:
        if not match.lastindex:
            return "[REDACTED]"
        start, end = match.span(1)
        relative_start = start - match.start()
        relative_end = end - match.start()
        matched_text = match.group(0)
        return (
            matched_text[:relative_start]
            + "[REDACTED]"
            + matched_text[relative_end:]
        )

    for _, pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(replace_match, redacted)
    return redacted
