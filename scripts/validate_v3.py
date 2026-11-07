#!/usr/bin/env python3
"""Part C: code-layer validation for Voxarc Prompt Stack v4 (Part A gates).
Prompts cannot guarantee audit-grade output; this module does.
Part A v4 body is text-identical to v3; version stamp is v4 for stack tracking.
"""
from __future__ import annotations
import hashlib, json, re, datetime as dt
from typing import Any
from urllib.parse import urlparse

PROMPT_VERSION = 'v4'
MODEL_VERSION = 'rules-enrich-v130+v4'
GAZETTE_SOURCE_TYPES = {
    'Federal Register', 'Canada Gazette', 'EU Official Journal', 'Official Journal',
}
# Gazette domains only (not every .gov). Hostname alone never upgrades to GAZETTE_VERIFIED.
GAZETTE_HOST_SUFFIXES = (
    'federalregister.gov', 'govinfo.gov',
    'gazette.gc.ca',
    'eur-lex.europa.eu',
)
OFFICIAL_HOST_SUFFIXES = GAZETTE_HOST_SUFFIXES + (
    'bis.doc.gov', 'energy.gov', 'doi.gov', 'boem.gov', 'usgs.gov', 'commerce.gov',
    'state.gov', 'whitehouse.gov', 'ecfr.gov',
    'europa.eu', 'ec.europa.eu', 'consilium.europa.eu',
    'canada.ca', 'gc.ca', 'nrcan.gc.ca', 'international.gc.ca',
    'mofcom.gov.cn', 'fmprc.gov.cn', 'legislation.gov.uk', 'ofgem.gov.uk',
)

def _norm(s: str) -> str:
    return re.sub(r'\s+', ' ', (s or '')).strip().lower()

def host_of(url: str | None) -> str:
    if not url: return ''
    try:
        return (urlparse(url).hostname or '').lower()
    except Exception:
        return ''

def host_matches(url: str | None, suffixes: tuple[str, ...]) -> bool:
    h = host_of(url)
    if not h: return False
    return any(h == s or h.endswith('.' + s) for s in suffixes)

def source_hash(text: str) -> str:
    return hashlib.sha256((text or '').encode('utf-8', 'replace')).hexdigest()

def impact_tier_from_fields(instrument: str | None, stage: str | None, market_share: dict | None) -> tuple[int, str]:
    inst = (instrument or '').lower()
    st = (stage or '').lower()
    ms_ok = False
    if isinstance(market_share, dict) and market_share.get('value') and market_share.get('excerpt'):
        m = re.search(r'(\d+(?:\.\d+)?)\s*%', str(market_share.get('value')))
        if m and float(m.group(1)) > 25:
            ms_ok = True
    restrictive = bool(re.search(
        r'entity list|export control|export ban|quota|tariff|license requirement|licence requirement|sanction|denied part',
        inst)) or (st == 'enforcement' and bool(re.search(r'entity list|export|sanction|tariff|quota|license|licence|ban', inst)))
    # final rule alone is not tier 3 unless restrictive keywords also present
    if re.search(r'final rule', inst) and re.search(r'ban|restrict|control|tariff|quota|license|licence|entity', inst):
        restrictive = True
    proposal = bool(re.search(r'proposed rule|draft|consultation|comment period', inst)) or st in ('consultation', 'draft')
    monitoring = bool(re.search(r'study|statement|strategy|funding|notice|guidance|speech|bilateral|agreement|investment|meeting|readout', inst))
    if ms_ok and restrictive:
        return 4, 'Tier 4: source states affected market share above 25 percent with excerpt.'
    if restrictive and st not in ('draft', 'consultation'):
        return 3, 'Tier 3: enacted or enforced restriction, list update, tariff, quota or license requirement.'
    if proposal:
        return 2, 'Tier 2: formal proposal, draft or consultation with comment path.'
    return 1, 'Tier 1: non-binding study, strategy, funding, meeting readout or preliminary monitoring.'

def provenance_of(primary_source_type: str | None, url: str | None, document_identifier: str | None) -> str:
    """Gazette verified requires gazette-class source type + document id + gazette host.
    Hostname alone never invents a gazette label."""
    pst = primary_source_type or ''
    is_gazette_type = pst in GAZETTE_SOURCE_TYPES
    if is_gazette_type and document_identifier and host_matches(url, GAZETTE_HOST_SUFFIXES):
        return 'OFFICIAL_GAZETTE_VERIFIED'
    if pst and 'Secondary' not in pst and host_matches(url, OFFICIAL_HOST_SUFFIXES):
        return 'OFFICIAL_NON_GAZETTE'
    if pst and 'Secondary' not in pst and not url and is_gazette_type and document_identifier:
        # document without URL cannot be gazette-verified
        return 'OFFICIAL_NON_GAZETTE'
    return 'SECONDARY_REPORTING_PRIMARY_PENDING'

def confidence_rating(pst: str | None, translated: bool, key_fields_explicit: bool) -> tuple[str, str]:
    if pst and 'Secondary' in (pst or ''):
        return 'LOW', 'Secondary source only without official primary text.'
    if translated or not key_fields_explicit:
        return 'MEDIUM', 'Official text partial or translated, or key fields incomplete.'
    return 'HIGH', 'Official primary text provided with key fields explicit and not translated.'

def parse_date_flexible(raw: Any) -> tuple[str | None, str | None]:
    """Return (iso_or_token, prose_raw). Prose kept when not parseable; no forced fake ISO."""
    if raw is None or raw == '':
        return None, None
    s = str(raw).strip()
    if s in ('UNSTATED', 'IMMEDIATE', 'PENDING'):
        return s, None
    if re.match(r'^\d{4}-\d{2}-\d{2}', s):
        try:
            dt.date.fromisoformat(s[:10])
            return s[:10], None
        except Exception:
            return None, s
    for fmt in ('%B %d %Y', '%B %d, %Y', '%d %B %Y', '%b %d %Y', '%b %d, %Y'):
        try:
            return dt.datetime.strptime(re.sub(r'\s+', ' ', s.replace(',', '')), fmt.replace(',', '')).date().isoformat(), s
        except Exception:
            continue
    # prose date preserved; ISO left null
    return None, s

def validate_signal(signal: dict, source_text: str, *, hash_basis: str | None = None) -> dict:
    errors, warnings = [], []
    s = dict(signal or {})
    src = source_text or ''
    if not src.strip():
        errors.append('empty_source_text')
        warnings.append('hash_unverified_migrated')
        hash_basis = hash_basis or 'unverified_migrated'

    ms = s.get('market_share_stated')
    stage = (s.get('stage') or s.get('procedural_stage') or '')
    # Recompute tier from instrument/stage (never trust stale tone-based values)
    recomputed_tier, recomputed_rationale = impact_tier_from_fields(
        s.get('instrument_type'), stage, ms if isinstance(ms, dict) else None)
    s['impact_tier'] = recomputed_tier
    s['tier_rationale'] = recomputed_rationale
    tier = recomputed_tier
    if tier == 4 and not (isinstance(ms, dict) and ms.get('value') and ms.get('excerpt')):
        errors.append('tier_4_without_market_share')
        s['impact_tier'] = 3
        s['tier_rationale'] = 'Tier 4 rejected: no market_share_stated excerpt; capped at 3.'
        warnings.append('tier_capped_to_3')
        tier = 3
    if tier in (3, 4) and str(stage).lower() in ('draft', 'consultation'):
        errors.append('tier_3_or_4_on_draft_or_consultation')
        s['impact_tier'] = 2
        s['tier_rationale'] = 'Tier reduced: draft/consultation cannot be tier 3 or 4.'
        warnings.append('tier_reduced_for_stage')

    # Part A: identifier without supporting excerpt must be null (before provenance)
    doc_id = s.get('document_identifier')
    if doc_id and not s.get('identifier_excerpt'):
        if _norm(str(doc_id)) not in _norm(src):
            errors.append('document_identifier_without_excerpt_or_source')
            s['document_identifier'] = None
            warnings.append('document_identifier_cleared')
        else:
            warnings.append('document_identifier_missing_excerpt')
    elif doc_id and s.get('identifier_excerpt'):
        ex = s.get('identifier_excerpt')
        if _norm(str(doc_id)) not in _norm(ex) or _norm(ex)[:40] not in _norm(src):
            errors.append('identifier_excerpt_not_in_source')
            s['document_identifier'] = None
            s['identifier_excerpt'] = None
            warnings.append('document_identifier_cleared')

    # Part A: market_share_stated requires excerpt; drop incomplete / ungrounded
    ms = s.get('market_share_stated')
    if isinstance(ms, dict):
        if not (ms.get('value') and ms.get('excerpt')):
            s['market_share_stated'] = None
            warnings.append('market_share_incomplete_cleared')
            ms = None
        elif _norm(str(ms.get('excerpt')))[:40] not in _norm(src) and _norm(str(ms.get('value'))) not in _norm(src):
            s['market_share_stated'] = None
            warnings.append('market_share_ungrounded_cleared')
            ms = None
    if s.get('impact_tier') == 4 and not (isinstance(s.get('market_share_stated'), dict) and s['market_share_stated'].get('value') and s['market_share_stated'].get('excerpt')):
        s['impact_tier'] = 3
        s['tier_rationale'] = 'Tier 4 rejected: market_share_stated not grounded in source; capped at 3.'
        warnings.append('tier_capped_to_3')

    # Recompute provenance honestly (never gazette from hostname alone)
    url = s.get('source_url') or s.get('docket_url')
    recomputed = provenance_of(s.get('primary_source_type'), url, s.get('document_identifier'))
    if s.get('provenance_status') == 'OFFICIAL_GAZETTE_VERIFIED' and recomputed != 'OFFICIAL_GAZETTE_VERIFIED':
        errors.append('artificial_gazette_label')
        warnings.append('provenance_downgraded')
    s['provenance_status'] = recomputed

    # Verbatim HS / ECCN — clear if not in source; never invent excerpts
    for field, excerpt_key in (('hs_code', 'hs_excerpt'), ('eccn', 'eccn_excerpt')):
        val = s.get(field)
        if not val:
            continue
        ex = s.get(excerpt_key)
        if ex:
            if _norm(str(val)) not in _norm(ex) or _norm(ex)[:40] not in _norm(src):
                errors.append(f'{field}_excerpt_not_in_source')
                s[field] = None
                s[excerpt_key] = None
                warnings.append(f'{field}_cleared')
        else:
            if _norm(str(val)) not in _norm(src):
                errors.append(f'{field}_not_in_source')
                s[field] = None
                warnings.append(f'{field}_cleared')

    # Anchors: drop if value not in source; do not fabricate excerpts from guesses
    anchors = s.get('data_anchors') or s.get('quantitative_anchors') or []
    cleaned = []
    for a in anchors:
        if not isinstance(a, dict):
            continue
        val = a.get('value')
        if not val:
            continue
        if _norm(str(val)) not in _norm(src):
            warnings.append('anchor_dropped_ungrounded')
            continue
        ex = a.get('excerpt')
        if ex and _norm(str(val)) not in _norm(ex):
            # excerpt must contain the value; do not backfill a fake excerpt
            warnings.append('anchor_excerpt_mismatch_cleared')
            a = dict(a)
            a.pop('excerpt', None)
        cleaned.append(a)
    s['quantitative_anchors'] = cleaned
    s['data_anchors'] = cleaned

    # Dates: parse when possible; keep prose in *_raw without inventing ISO
    for dk in ('effective_date', 'source_published_at'):
        v = s.get(dk)
        if not v or v in ('UNSTATED', 'IMMEDIATE', 'PENDING'):
            continue
        iso, prose = parse_date_flexible(v)
        if iso and iso not in ('UNSTATED', 'IMMEDIATE', 'PENDING'):
            # if ISO claimed, it must appear in source OR be derived from prose that appears
            if iso not in src and (not prose or _norm(prose) not in _norm(src)):
                # allow ISO from structured FR API fields tagged separately
                if not s.get('_date_from_structured_api'):
                    warnings.append(f'{dk}_iso_not_literal_in_source')
            s[dk] = iso if re.match(r'^\d{4}-\d{2}-\d{2}', str(iso)) else iso
            if prose:
                s[f'{dk}_raw'] = prose
        else:
            s[dk] = None
            s[f'{dk}_raw'] = prose or str(v)
            warnings.append(f'{dk}_kept_as_prose')

    basis = hash_basis or ('source_body' if len(src) >= 80 else 'bundled_excerpt')
    if basis == 'unverified_migrated' or not src.strip():
        s['source_hash'] = None
        s['source_hash_status'] = 'unverified_migrated'
        s['source_hash_basis'] = 'unverified_migrated'
    else:
        s['source_hash'] = source_hash(src)
        s['source_hash_status'] = 'verified'
        s['source_hash_basis'] = basis

    s['prompt_version'] = PROMPT_VERSION
    s['model_version'] = MODEL_VERSION
    s['ingested_at'] = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')

    # Part A LANGUAGE: translated => confidence_rating capped at MEDIUM
    if bool(s.get('translated')) and (s.get('confidence_rating') or '').upper() == 'HIGH':
        s['confidence_rating'] = 'MEDIUM'
        s['confidence_rationale'] = ((s.get('confidence_rationale') or '') + ' Cap: translated text cannot be HIGH.').strip()
        warnings.append('confidence_capped_for_translation')

    conf = (s.get('confidence_rating') or '').upper()
    needs_review = (s.get('impact_tier') in (3, 4)) or conf == 'LOW'
    # publish_status is set by publish pipeline; validation only flags review need
    s['review_status'] = 'needs_human_review' if needs_review else (s.get('review_status') if s.get('review_status') in ('approved', 'rejected') else 'auto_ok')

    # Hard validation failures that require retry/quarantine (not soft tier caps already applied)
    hard = [e for e in errors if e in (
        'empty_source_text', 'hs_code_not_in_source', 'eccn_not_in_source',
        'hs_code_excerpt_not_in_source', 'eccn_excerpt_not_in_source',
    )]
    # artificial_gazette_label is a soft downgrade once provenance is recomputed
    ok = len(hard) == 0
    return {
        'ok': ok,
        'errors': errors,
        'hard_errors': hard,
        'warnings': warnings,
        'normalized': s,
        'needs_human_review': needs_review,
    }

def validate_with_retry(signal: dict, source_text: str, *, hash_basis: str | None = None) -> dict:
    """Validate once; on hard failure clear offending fields and retry once; else quarantine."""
    first = validate_signal(signal, source_text, hash_basis=hash_basis)
    if first['ok']:
        first['attempts'] = 1
        first['quarantine'] = False
        return first
    # Retry: strip fields named by hard errors
    s2 = dict(first['normalized'])
    for err in first['hard_errors']:
        if err.startswith('hs_code'):
            s2['hs_code'] = None; s2['hs_excerpt'] = None
        if err.startswith('eccn'):
            s2['eccn'] = None; s2['eccn_excerpt'] = None
        if err == 'artificial_gazette_label':
            s2['provenance_status'] = provenance_of(s2.get('primary_source_type'), s2.get('source_url') or s2.get('docket_url'), s2.get('document_identifier'))
        if err == 'empty_source_text':
            # cannot recover without source
            first['attempts'] = 1
            first['quarantine'] = True
            first['normalized']['publish_status'] = 'quarantined'
            first['normalized']['review_status'] = 'needs_human_review'
            return first
    second = validate_signal(s2, source_text, hash_basis=hash_basis)
    second['attempts'] = 2
    if not second['ok']:
        second['quarantine'] = True
        second['normalized']['publish_status'] = 'quarantined'
        second['normalized']['review_status'] = 'needs_human_review'
    else:
        second['quarantine'] = False
    return second

if __name__ == '__main__':
    print(json.dumps({'prompt_version': PROMPT_VERSION}))
