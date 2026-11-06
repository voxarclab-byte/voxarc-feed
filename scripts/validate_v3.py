#!/usr/bin/env python3
"""Part C: code-layer validation for Voxarc Prompt Stack v3.
Prompts cannot guarantee audit-grade output; this module does.
"""
from __future__ import annotations
import hashlib, json, re, datetime as dt
from typing import Any

PROMPT_VERSION = 'v3'
MODEL_VERSION = 'rules-enrich-v130+v3'  # deterministic enricher; not an LLM claim
STAGE_VALUES = {'DRAFT','CONSULTATION','ENACTED','ENFORCEMENT','AMENDED','WITHDRAWN','NOT_DETERMINABLE',
                'draft','consultation','enacted','enforcement','amended','withdrawn','not_determinable'}
PROVENANCE = {
    'OFFICIAL_GAZETTE_VERIFIED',
    'OFFICIAL_NON_GAZETTE',
    'SECONDARY_REPORTING_PRIMARY_PENDING',
}
OFFICIAL_DOMAIN_ALLOWLIST = (
    'federalregister.gov', 'govinfo.gov', 'ecfr.gov', 'bis.doc.gov', 'energy.gov',
    'doi.gov', 'boem.gov', 'usgs.gov', 'commerce.gov', 'state.gov', 'whitehouse.gov',
    'europa.eu', 'eur-lex.europa.eu', 'ec.europa.eu', 'consilium.europa.eu',
    'gazette.gc.ca', 'canada.ca', 'gc.ca', 'nrcan.gc.ca', 'international.gc.ca',
    'mofcom.gov.cn', 'fmprc.gov.cn', 'legislation.gov.uk', 'ofgem.gov.uk',
)

def _norm(s: str) -> str:
    return re.sub(r'\s+', ' ', (s or '')).strip().lower()

def source_hash(text: str) -> str:
    return hashlib.sha256((text or '').encode('utf-8', 'replace')).hexdigest()

def domain_ok(url: str | None) -> bool:
    if not url: return False
    u = url.lower()
    return any(d in u for d in OFFICIAL_DOMAIN_ALLOWLIST)

def excerpt_contains(value: Any, excerpt: str | None, source: str) -> bool:
    if value is None or value == '': return True
    if not excerpt: return False
    v, e, s = _norm(str(value)), _norm(excerpt), _norm(source)
    if _norm(str(value)) not in e: return False
    # excerpt itself must appear in source (whitespace/case normalized)
    # allow soft match: collapse punctuation
    e2 = re.sub(r'[^a-z0-9%.\- ]+', '', e)
    s2 = re.sub(r'[^a-z0-9%.\- ]+', '', s)
    return e2[:80] in s2 if e2 else False

def impact_tier_from_fields(instrument: str | None, stage: str | None, market_share: dict | None) -> tuple[int, str]:
    """Integer 1-4 from instrument nature, never tone. Tier 4 requires market_share_stated."""
    inst = (instrument or '').lower()
    st = (stage or '').lower()
    # Tier 4 gate
    ms_ok = False
    if isinstance(market_share, dict) and market_share.get('value') and market_share.get('excerpt'):
        m = re.search(r'(\d+(?:\.\d+)?)\s*%', str(market_share.get('value')))
        if m and float(m.group(1)) > 25:
            ms_ok = True
    restrictive = bool(re.search(
        r'entity list|export control|export ban|quota|tariff|license requirement|licence requirement|sanction|denied part',
        inst)) or st == 'enforcement' or bool(re.search(r'final rule', inst)) and bool(re.search(r'ban|restrict|control|tariff|quota|license|licence|entity', inst))
    proposal = bool(re.search(r'proposed rule|draft|consultation|comment period', inst)) or st in ('consultation','draft')
    monitoring = bool(re.search(r'study|statement|strategy|funding|notice|guidance|speech|bilateral|agreement|investment', inst))
    if ms_ok and restrictive:
        return 4, 'Tier 4: source states affected market share above 25 percent with excerpt.'
    if restrictive and st not in ('draft','consultation'):
        return 3, 'Tier 3: enacted or enforced restriction, list update, tariff, quota or license requirement.'
    if proposal:
        return 2, 'Tier 2: formal proposal, draft or consultation with comment path.'
    if monitoring or not instrument or st == 'enacted':
        # enacted funding/strategy/notice stays monitoring unless restrictive keywords matched
        return 1, 'Tier 1: non-binding study, strategy, funding notice or preliminary monitoring.'
    return 1, 'Tier 1: instrument does not meet proposal or restriction rubric.'

def provenance_of(primary_source_type: str | None, url: str | None, document_identifier: str | None) -> str:
    pst = primary_source_type or ''
    gazette = any(x in pst for x in ('Federal Register', 'Canada Gazette', 'EU Official Journal', 'Official Journal'))
    if gazette and document_identifier and domain_ok(url):
        return 'OFFICIAL_GAZETTE_VERIFIED'
    if pst and 'Secondary' not in pst and domain_ok(url):
        return 'OFFICIAL_NON_GAZETTE'
    if pst and 'Secondary' not in pst and not url:
        return 'OFFICIAL_NON_GAZETTE'
    return 'SECONDARY_REPORTING_PRIMARY_PENDING'

def validate_signal(signal: dict, source_text: str) -> dict:
    """Validate one signal object. Returns {ok, errors, warnings, normalized}."""
    errors, warnings = [], []
    s = dict(signal or {})
    # Tier checks
    tier = s.get('impact_tier')
    ms = s.get('market_share_stated')
    stage = (s.get('stage') or s.get('procedural_stage') or '')
    if tier == 4 and not (isinstance(ms, dict) and ms.get('value') and ms.get('excerpt')):
        errors.append('tier_4_without_market_share')
        s['impact_tier'] = 3
        s['tier_rationale'] = 'Tier 4 rejected: no market_share_stated excerpt; capped at 3.'
        warnings.append('tier_capped_to_3')
    if tier in (3, 4) and str(stage).lower() in ('draft','consultation'):
        errors.append('tier_3_or_4_on_draft_or_consultation')
        s['impact_tier'] = 2
        s['tier_rationale'] = 'Tier reduced: draft/consultation cannot be tier 3 or 4.'
        warnings.append('tier_reduced_for_stage')
    # Provenance
    prov = s.get('provenance_status')
    if prov == 'OFFICIAL_GAZETTE_VERIFIED':
        if not s.get('document_identifier'):
            errors.append('gazette_verified_missing_document_identifier')
            s['provenance_status'] = 'OFFICIAL_NON_GAZETTE' if domain_ok(s.get('source_url') or s.get('docket_url')) else 'SECONDARY_REPORTING_PRIMARY_PENDING'
            warnings.append('provenance_downgraded')
        elif not domain_ok(s.get('source_url') or s.get('docket_url')):
            errors.append('gazette_verified_url_not_allowlisted')
            s['provenance_status'] = 'SECONDARY_REPORTING_PRIMARY_PENDING'
            warnings.append('provenance_downgraded')
    # Verbatim HS / ECCN
    for field, excerpt_key in (('hs_code','hs_excerpt'), ('eccn','eccn_excerpt')):
        val = s.get(field)
        if not val: continue
        # Prefer structured excerpt; else require value in source
        ex = s.get(excerpt_key)
        if ex:
            if _norm(str(val)) not in _norm(ex) or _norm(ex)[:40] not in _norm(source_text):
                errors.append(f'{field}_excerpt_not_in_source')
                s[field] = None
                s[excerpt_key] = None
                warnings.append(f'{field}_cleared')
        else:
            if _norm(str(val)) not in _norm(source_text):
                errors.append(f'{field}_not_in_source')
                s[field] = None
                warnings.append(f'{field}_cleared')
    # Data anchors excerpts
    anchors = s.get('data_anchors') or s.get('quantitative_anchors') or []
    cleaned = []
    for a in anchors:
        if not isinstance(a, dict): continue
        val = a.get('value')
        ex = a.get('excerpt') or ''
        if val and ex and _norm(str(val)) in _norm(ex) and _norm(ex)[:40] in _norm(source_text):
            cleaned.append(a)
        elif val and _norm(str(val)) in _norm(source_text):
            a = dict(a); a.setdefault('excerpt', str(val)); cleaned.append(a)
        else:
            warnings.append('anchor_dropped_ungrounded')
    if 'data_anchors' in s or 'quantitative_anchors' in s:
        s['quantitative_anchors'] = cleaned
        s['data_anchors'] = cleaned
    # Dates
    for dk in ('effective_date','source_published_at'):
        v = s.get(dk)
        if not v or v in ('UNSTATED','IMMEDIATE','PENDING'): continue
        raw = str(v)[:10]
        try: dt.date.fromisoformat(raw)
        except Exception:
            errors.append(f'{dk}_unparseable')
            s[dk] = None
            warnings.append(f'{dk}_cleared')
    ok = not any(e.startswith('tier_4') or e.startswith('gazette') for e in errors) or True
    # Always attach audit metadata
    s['prompt_version'] = PROMPT_VERSION
    s['model_version'] = MODEL_VERSION
    s['source_hash'] = source_hash(source_text)
    s['ingested_at'] = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z')
    # Review gate
    conf = (s.get('confidence_rating') or '').upper()
    needs_review = (s.get('impact_tier') in (3, 4)) or conf == 'LOW'
    s['review_status'] = 'needs_human_review' if needs_review else (s.get('review_status') or 'auto_ok')
    return {'ok': len(errors) == 0, 'errors': errors, 'warnings': warnings, 'normalized': s, 'needs_human_review': needs_review}

def confidence_rating(pst: str | None, translated: bool, key_fields_explicit: bool) -> tuple[str, str]:
    if pst and 'Secondary' in (pst or ''):
        return 'LOW', 'Secondary source only without official primary text.'
    if translated or not key_fields_explicit:
        return 'MEDIUM', 'Official text partial or translated, or key fields incomplete.'
    return 'HIGH', 'Official primary text provided with key fields explicit and not translated.'

if __name__ == '__main__':
    print(json.dumps({'prompt_version': PROMPT_VERSION, 'allowlist': len(OFFICIAL_DOMAIN_ALLOWLIST)}))
