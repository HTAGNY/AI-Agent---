"""Trusted source catalogue and domain-aware source filtering."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from nextstep.models import Source

CATALOG = Path(__file__).with_name("catalog.json")

# Keep retrieval within the subject area. A source may appear in more than one domain
# when its documented purpose genuinely overlaps.
DOMAIN_SOURCE_IDS = {
    "administrative": {"service_public_moving", "france_services_support", "france_services", "service_public", "young_admin", "service_public_dse"},
    "employment": {"francetravail_first_job", "francetravail_first_job_method", "ft_first_job", "ft_premier_job", "ft_letter", "service_job", "ft_api", "francetravail_first_job_guidance", "etudiant_gouv_alternance", "service_public_apprentice_aids", "service_public_mobili_jeune"},
    "social_support": {"cej_youth_support", "france_services_support", "france_services", "caf", "action_logement", "service_public_bourse", "service_public_dse", "service_public_student_aids", "caf_student_housing", "service_public_apprentice_aids", "service_public_mobili_jeune", "1jeune1solution_cej"},
    "planning": {
        "service_public_moving", "cej_youth_support", "france_services_support",
        "francetravail_first_job", "francetravail_first_job_method",
        "ft_first_job", "ft_premier_job", "ft_letter", "ft_registration", "service_job",
        "france_services", "service_public", "young_admin", "caf", "action_logement",
        "service_public_bourse", "service_public_dse", "service_public_student_aids",
        "caf_student_housing", "service_public_apprentice_aids", "service_public_mobili_jeune",
        "etudiant_gouv_alternance", "francetravail_first_job_guidance", "1jeune1solution_cej",
    },
    "general": None,
}


def load_catalog() -> list[dict]:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def _tokens(value: str) -> set[str]:
    normalized = unicodedata.normalize("NFKD", value.lower())
    normalized = "".join(c for c in normalized if not unicodedata.combining(c))
    return {t for t in re.findall(r"[a-z0-9]+", normalized) if len(t) > 2}


def canonical_domain(domain: str | None) -> str | None:
    if not domain:
        return None
    value = domain.lower()
    if domain in DOMAIN_SOURCE_IDS:
        return domain
    if any(term in value for term in ("emploi", "professionnelle", "alternance", "candidature")):
        return "employment"
    if any(term in value for term in ("administratif", "démarche", "demarche", "déménagement", "adresse")):
        return "administrative"
    if any(term in value for term in ("social", "aide", "allocation", "logement", "cej")):
        return "social_support"
    if any(term in value for term in ("plan", "organisation", "priorité", "priorite")):
        return "planning"
    return "general"


def allowed_source_ids(domain: str | None) -> set[str] | None:
    canonical = canonical_domain(domain)
    if not canonical:
        return None
    return DOMAIN_SOURCE_IDS.get(canonical)


def search_sources(query: str, limit: int = 5, domain: str | None = None) -> list[Source]:
    terms = _tokens(query)
    allowed = allowed_source_ids(domain)
    scored = []
    for item in load_catalog():
        if allowed is not None and item["id"] not in allowed:
            continue
        haystack = " ".join([
            item["title"], item["organisation"], item["purpose"], *item["topics"]
        ])
        overlap = len(terms & _tokens(haystack))
        if overlap:
            scored.append((overlap, item))
    scored.sort(key=lambda x: (-x[0], x[1]["title"]))
    return [
        Source(title=item["title"], organisation=item["organisation"],
               url=item["url"], purpose=item["purpose"])
        for _, item in scored[:max(0, limit)]
    ]
