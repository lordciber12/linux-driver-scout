"""Redaction helpers shared by the CLI, the plan and the HTML report."""
import re
from typing import Optional

REDACTED = "[redacted]"
_MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")


def redact_text(text: str, hostname: Optional[str]) -> str:
    text = _MAC_RE.sub("xx:xx:xx:xx:xx:xx", text)
    if hostname:
        text = re.sub(re.escape(hostname), "<hostname>", text, flags=re.IGNORECASE)
    return text
