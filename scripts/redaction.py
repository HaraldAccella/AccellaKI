"""Redaction helpers for support-case exports.

The goal is practical risk reduction before human review, not perfect identity
resolution. Validators intentionally flag common leaks so approved knowledge
stays conservative.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Callable, Dict, Iterable, List, Pattern, Tuple


@dataclass
class RedactionResult:
    text: str
    counts: Dict[str, int] = field(default_factory=dict)
    flags: List[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return any(self.counts.values())


def _counted_sub(
    label: str,
    pattern: Pattern[str],
    replacement: str | Callable[[re.Match[str]], str],
    text: str,
    counts: Dict[str, int],
) -> str:
    text, count = pattern.subn(replacement, text)
    if count:
        counts[label] = counts.get(label, 0) + count
    return text


EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
NORWEGIAN_NATIONAL_ID_RE = re.compile(r"\b\d{11}\b")
PHONE_RE = re.compile(
    r"(?<!\w)(?:\+|00)?(?:47)?[\s.-]?(?:\d[\s.-]?){8,12}(?!\w)"
)
SECRET_RE = re.compile(
    r"\b(?P<label>api[_ -]?key|token|secret|password|passord|pwd|license|licence|lisens|serial|serienummer)"
    r"\s*[:=]\s*[\"']?(?P<value>[^\s,\"';]+)",
    re.IGNORECASE,
)
KEY_LIKE_RE = re.compile(
    r"\b(?:[A-Z0-9]{4,6}[-_]){2,5}[A-Z0-9]{4,8}\b",
    re.IGNORECASE,
)
CUSTOMER_LABEL_RE = re.compile(
    r"\b(?P<label>customer|kunde|kund[e]?nr|customer id|client|contact|kontaktperson|navn|name|orgnr|organisation|organization)"
    r"\s*[:=]\s*(?P<value>[^\n,;]{2,80}?)"
    r"(?=\s+(?:email|e-mail|phone|telefon|mobile|mobil|password|passord|token|api|ip|key)\b|$|[,;])",
    re.IGNORECASE,
)
URL_SECRET_QUERY_RE = re.compile(
    r"(?P<prefix>https?://[^\s?]+)\?(?P<query>[^\s]+)",
    re.IGNORECASE,
)


def redact_text(text: object) -> RedactionResult:
    """Return redacted text plus counts and review flags."""

    source = "" if text is None else str(text)
    counts: Dict[str, int] = {}

    def secret_replacement(match: re.Match[str]) -> str:
        return f"{match.group('label')}=[REDACTED_SECRET]"

    def customer_replacement(match: re.Match[str]) -> str:
        return f"{match.group('label')}: [REDACTED_CUSTOMER]"

    def url_replacement(match: re.Match[str]) -> str:
        return f"{match.group('prefix')}?[REDACTED_QUERY]"

    redacted = source
    redacted = _counted_sub("email", EMAIL_RE, "[REDACTED_EMAIL]", redacted, counts)
    redacted = _counted_sub("secret", SECRET_RE, secret_replacement, redacted, counts)
    redacted = _counted_sub("url_query", URL_SECRET_QUERY_RE, url_replacement, redacted, counts)
    redacted = _counted_sub("ipv4", IPV4_RE, "[REDACTED_IP]", redacted, counts)
    redacted = _counted_sub("national_id", NORWEGIAN_NATIONAL_ID_RE, "[REDACTED_NATIONAL_ID]", redacted, counts)
    redacted = _counted_sub("customer_label", CUSTOMER_LABEL_RE, customer_replacement, redacted, counts)
    redacted = _counted_sub("key_like", KEY_LIKE_RE, "[REDACTED_SECRET]", redacted, counts)
    redacted = _counted_sub("phone", PHONE_RE, "[REDACTED_PHONE]", redacted, counts)

    flags = find_pii_findings(redacted)
    return RedactionResult(text=redacted, counts=counts, flags=flags)


def find_pii_findings(text: object) -> List[str]:
    """Find obvious unredacted sensitive data in candidate knowledge files."""

    source = "" if text is None else str(text)
    findings: List[str] = []

    checks: Iterable[Tuple[str, Pattern[str]]] = (
        ("email", EMAIL_RE),
        ("ip_address", IPV4_RE),
        ("national_id", NORWEGIAN_NATIONAL_ID_RE),
        ("license_or_serial_key", KEY_LIKE_RE),
    )
    for label, pattern in checks:
        if pattern.search(source):
            findings.append(label)

    for match in SECRET_RE.finditer(source):
        if not match.group("value").startswith("[REDACTED_"):
            findings.append("secret_assignment")
            break

    # Phones are noisy because dates and case numbers can look phone-like. Only
    # flag explicit labels with a non-redacted value, or standalone +47/0047.
    explicit_phone = re.compile(
        r"\b(phone|telefon|mobile|mobil)\s*[:=]\s*(?!\[REDACTED_PHONE\])(?:\+|00)?(?:47)?[\s.-]?(?:\d[\s.-]?){8,12}",
        re.IGNORECASE,
    )
    standalone_norwegian_phone = re.compile(r"(?<!\w)(?:\+|00)47[\s.-]?(?:\d[\s.-]?){8}(?!\w)")
    if explicit_phone.search(source) or standalone_norwegian_phone.search(source):
        findings.append("phone")

    return sorted(set(findings))


def merge_counts(results: Iterable[RedactionResult]) -> Dict[str, int]:
    totals: Dict[str, int] = {}
    for result in results:
        for key, value in result.counts.items():
            totals[key] = totals.get(key, 0) + value
    return totals
