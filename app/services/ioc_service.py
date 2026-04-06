from __future__ import annotations

import json
import re

URL_RE = re.compile(r"\bhttps?://[\w\-._~:/?#\[\]@!$&'()*+,;=%]+", re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
DOMAIN_RE = re.compile(r"\b(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}\b")
CMD_RE = re.compile(
    r"\b(?:powershell(?:\.exe)?|cmd(?:\.exe)?|wscript(?:\.exe)?|cscript(?:\.exe)?|mshta(?:\.exe)?|rundll32(?:\.exe)?)\b",
    re.IGNORECASE,
)


def extract_iocs(*blobs: str) -> dict:
    text = "\n".join([b for b in blobs if b])
    urls = sorted(set(URL_RE.findall(text)))
    emails = sorted(set(EMAIL_RE.findall(text)))
    ips = sorted(set([ip for ip in IP_RE.findall(text) if _valid_ipv4(ip)]))

    domains = sorted(
        set(
            d
            for d in DOMAIN_RE.findall(text)
            if not _looks_like_ip(d)
            and not any(d in url for url in urls)
            and not any(d in e for e in emails)
        )
    )
    commands = sorted(set(m.group(0).lower() for m in CMD_RE.finditer(text)))

    return {
        "urls": urls,
        "emails": emails,
        "ips": ips,
        "domains": domains,
        "suspicious_commands": commands,
        "total_count": len(urls) + len(emails) + len(ips) + len(domains) + len(commands),
    }


def stringify_for_ioc(value: object) -> str:
    try:
        return json.dumps(value, ensure_ascii=False)
    except Exception:
        return str(value)


def _looks_like_ip(value: str) -> bool:
    return bool(IP_RE.fullmatch(value))


def _valid_ipv4(value: str) -> bool:
    parts = value.split(".")
    if len(parts) != 4:
        return False
    try:
        return all(0 <= int(p) <= 255 for p in parts)
    except ValueError:
        return False
