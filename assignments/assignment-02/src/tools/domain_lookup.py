"""
Domain registration ("WHOIS") lookup tool for the Phase 3 legitimacy agent.

This satisfies the assignment's WHOIS-lookup-tool requirement, implemented
via RDAP (Registration Data Access Protocol) rather than raw WHOIS-on-port-43.
RDAP is the IETF-standardized successor to WHOIS: same underlying registry
data (registrant org if public, registration date, expiration date,
registrar, country), served as plain HTTPS + JSON. That means no extra
binary/socket dependency and it works through normal corporate/campus
firewalls, unlike port 43 — and it degrades the same way plain WHOIS does
when a registrant uses a privacy proxy (org/country come back null/redacted,
registration date is still reliable).

We use the public bootstrap resolver at rdap.org, which looks at the TLD and
forwards to the correct authoritative RDAP server.
"""

from __future__ import annotations

import datetime as dt
import re
from urllib.parse import urlparse

import requests

from src import logging_utils as log

RDAP_BOOTSTRAP_URL = "https://rdap.org/domain/{domain}"

# LLM-callable tool schema for the legitimacy agent's tool-calling loop.
DOMAIN_LOOKUP_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "domain_lookup",
        "description": (
            "WHOIS-equivalent domain registration lookup (via RDAP) for a company's website "
            "domain: registrar, registrant organization (if not privacy-redacted), country, "
            "creation date, expiration date, and age in days. Use this on the company's "
            "primary domain (e.g. 'stripe.com', not a subpage URL) after finding it via "
            "web_search. A very recently registered domain for a company claiming to be "
            "established is a red flag; an old, stable registration is a good sign. "
            "Registrant org/country are frequently redacted by privacy services — that alone "
            "is not suspicious, but the registration date is usually still visible and is the "
            "most reliable signal here."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "domain": {
                    "type": "string",
                    "description": "Bare domain, e.g. 'stripe.com' (no scheme, no path).",
                },
            },
            "required": ["domain"],
            "additionalProperties": False,
        },
    },
}


class DomainLookupError(RuntimeError):
    pass


def extract_domain(url_or_domain: str) -> str:
    """Pull a bare registrable-ish domain out of a URL or already-bare domain string."""
    text = url_or_domain.strip()
    if "//" not in text:
        text = f"//{text}"
    netloc = urlparse(text).netloc or text.strip("/")
    netloc = netloc.split("@")[-1].split(":")[0]  # strip userinfo/port if present
    return netloc.lower().removeprefix("www.")


def _parse_rdap_date(events: list[dict], action: str) -> dt.datetime | None:
    for event in events or []:
        if event.get("eventAction") == action:
            raw = event.get("eventDate")
            if raw:
                try:
                    return dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
                except ValueError:
                    return None
    return None


def make_domain_lookup():
    """Returns a `domain_lookup(domain)` function. No API key required (RDAP is public)."""

    def domain_lookup(domain: str) -> dict:
        domain = extract_domain(domain)
        log.debug(f"Tool call: domain_lookup({domain!r})")

        try:
            resp = requests.get(RDAP_BOOTSTRAP_URL.format(domain=domain), timeout=10)
        except requests.RequestException as exc:
            log.warn(f"domain_lookup network error for {domain!r}: {exc}")
            return {"domain": domain, "error": f"network error: {exc}"}

        if resp.status_code == 404:
            return {"domain": domain, "error": "domain not found (may not be registered)"}
        if resp.status_code != 200:
            log.warn(f"domain_lookup got HTTP {resp.status_code} for {domain!r}")
            return {"domain": domain, "error": f"RDAP lookup failed (HTTP {resp.status_code})"}

        try:
            data = resp.json()
        except ValueError:
            return {"domain": domain, "error": "RDAP response was not valid JSON"}

        events = data.get("events", [])
        created = _parse_rdap_date(events, "registration")
        updated = _parse_rdap_date(events, "last changed")
        expires = _parse_rdap_date(events, "expiration")

        def _vcard_field(vcard: list | None, name: str) -> str | None:
            if not vcard or len(vcard) < 2:
                return None
            for field in vcard[1]:
                if field[0] == name:
                    return field[3]
            return None

        registrar = None
        registrant_org = None
        country = None
        for entity in data.get("entities", []):
            roles = entity.get("roles") or []
            vcard = entity.get("vcardArray")
            if "registrar" in roles and registrar is None:
                registrar = _vcard_field(vcard, "fn") or entity.get("handle")
            if "registrant" in roles:
                # Org/country are commonly redacted by WHOIS privacy proxies — that's
                # expected and not itself a red flag; the fields just come back null.
                registrant_org = registrant_org or _vcard_field(vcard, "org") or _vcard_field(vcard, "fn")
                adr = _vcard_field(vcard, "adr")
                if adr and isinstance(adr, list) and len(adr) >= 1:
                    country = country or (adr[-1] if adr[-1] else None)

        now = dt.datetime.now(dt.timezone.utc)
        age_days = (now - created).days if created else None

        result = {
            "domain": domain,
            "registrar": registrar,
            "registrant_org": registrant_org,
            "country": country,
            "created": created.date().isoformat() if created else None,
            "updated": updated.date().isoformat() if updated else None,
            "expires": expires.date().isoformat() if expires else None,
            "age_days": age_days,
        }
        log.debug(
            f"domain_lookup({domain!r}) -> age_days={age_days}, registrar={registrar}, "
            f"registrant_org={registrant_org}, country={country}"
        )
        return result

    return domain_lookup
