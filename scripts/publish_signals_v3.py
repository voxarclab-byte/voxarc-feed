#!/usr/bin/env python3
"""Publish gate for Prompt Stack v3.
- Validate (+ one retry) then quarantine on hard failure
- Tier 3/4 or confidence LOW require review_status=approved before publish
- On publish: append-only signal_log row (never edit prior log rows)
Writes updated feed.json and out/publish_report.json + SQL for Supabase.
"""
from __future__ import annotations
import json, os, re, datetime as dt
import validate_v3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FEED = os.path.join(ROOT, 'www', 'data', 'feed.json')
OUT = os.path.join(os.path.dirname(ROOT), '..', 'signal_pipeline', 'out')
# prefer sibling signal_pipeline if present
ALT_OUT = '/workspace/voxarc/signal_pipeline/out'
OUT = ALT_OUT if os.path.isdir(os.path.dirname(ALT_OUT)) else os.path.join(ROOT, 'out')

def source_text_of(i: dict) -> tuple[str, str]:
    """Prefer real body / primary source text for hashing."""
    body = (i.get('body') or '').strip()
    if len(body) >= 80:
        return body, 'source_body'
    g = i.get('signal') or {}
    parts = [g.get('crux') or '', i.get('summary') or '', g.get('so_what') or '', i.get('title') or '']
    blob = '\n'.join(p for p in parts if p)
    if len(blob) >= 40:
        return blob, 'bundled_excerpt'
    return blob, 'unverified_migrated'

def mechanism_arctic_fix(i: dict, p: dict) -> dict:
    """Replace news-style Arctic headline with mechanism-first if source supports it."""
    if not (i.get('id') or '').startswith('6acf6f0f'):
        return p
    body = i.get('body') or ''
    # Source supports MFA meeting readout + PanStar transit figure, not a binding instrument
    if re.search(r'Wang Yi|Patrushev|Polar Silk Road|Northern Sea Route|PanStar|20 days', body, re.I):
        p['mechanism_headline'] = 'China MFA | Meeting readout | Polar Silk Road alignment with Russia NSR'
        p['instrument_type'] = p.get('instrument_type') or 'STUDY_OR_STATEMENT'
        # stage was wrongly "enforcement"; meeting readout is not enforcement
        if (p.get('procedural_stage') or '').lower() == 'enforcement' and not re.search(r'enforc|sanction|entity list', body, re.I):
            p['procedural_stage'] = None
        p['impact_tier'] = 1
        p['tier_rationale'] = 'Tier 1: diplomatic meeting readout; no binding restriction stated in source.'
        # keep 20 days only if in body
        if '20 days' in body:
            p['quantitative_anchors'] = [{
                'value': '20 days', 'unit': '', 'label': 'Busan to Europe via Arctic vs ~30 via Suez (PanStar, as stated in briefing body)',
                'kind': 'stat', 'excerpt': '20 days instead of 30'
            }]
        i['title'] = p['mechanism_headline']
        g = i.setdefault('signal', {})
        g['signal_title'] = p['mechanism_headline']
        g['so_what'] = 'Asian carriers and LNG buyers watch NSR timing; sanctions exposure remains a separate compliance question.'
        p['operational_directive'] = g['so_what']
        p['impact_subline'] = g['so_what']
    return p

def publishable(p: dict) -> tuple[bool, str]:
    if p.get('publish_status') == 'quarantined':
        return False, 'quarantined'
    if p.get('review_status') == 'needs_human_review':
        return False, 'awaiting_human_review'
    if p.get('review_status') == 'rejected':
        return False, 'rejected'
    conf = (p.get('confidence_rating') or '').upper()
    tier = p.get('impact_tier')
    if (tier in (3, 4) or conf == 'LOW') and p.get('review_status') != 'approved':
        return False, 'tier_or_low_requires_approval'
    return True, 'ok'

def main():
    feed = json.load(open(FEED))
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')
    report = {'published': [], 'held': [], 'quarantined': [], 'log_rows': [], 'stats': {}}
    upsert_sql = []
    log_sql = []
    review_sql = []

    for i in feed['items']:
        g = i.setdefault('signal', {})
        p = dict(g.get('policy') or {})
        src, basis = source_text_of(i)
        p = mechanism_arctic_fix(i, p)
        # ensure primary_source_type present for provenance
        if not p.get('primary_source_type'):
            p['primary_source_type'] = (g.get('primary_source') or {}).get('kind') or g.get('source_name')
        result = validate_v3.validate_with_retry(p, src, hash_basis=basis)
        p = result['normalized']
        p['_validation'] = {
            'ok': result['ok'], 'errors': result.get('errors'), 'hard_errors': result.get('hard_errors'),
            'warnings': result.get('warnings'), 'attempts': result.get('attempts'),
            'needs_human_review': result.get('needs_human_review'),
        }
        if result.get('quarantine'):
            p['publish_status'] = 'quarantined'
            p['review_status'] = 'needs_human_review'
            report['quarantined'].append(i['id'])
            review_sql.append(
                "insert into public.review_queue (signal_id, reason, status) select %s, %s, 'pending' where not exists (select 1 from public.review_queue where signal_id=%s and status='pending');"
                % (json.dumps(i['id']), json.dumps('quarantine_after_validation_retry'), json.dumps(i['id']))
            )
        elif result.get('needs_human_review') and p.get('review_status') != 'approved':
            p['publish_status'] = 'needs_review'
            p['review_status'] = 'needs_human_review'
            report['held'].append({'id': i['id'], 'reason': 'tier_or_low_confidence'})
            review_sql.append(
                "insert into public.review_queue (signal_id, reason, status) select %s, %s, 'pending' where not exists (select 1 from public.review_queue where signal_id=%s and status='pending');"
                % (json.dumps(i['id']), json.dumps('tier_3_4_or_confidence_LOW'), json.dumps(i['id']))
            )
        else:
            # eligible for publish (auto_ok or previously approved)
            if p.get('review_status') not in ('approved', 'auto_ok'):
                p['review_status'] = 'auto_ok'
            ok, why = publishable(p)
            if ok:
                p['publish_status'] = 'published'
                p['published_at'] = now
                call = p.get('mechanism_headline') or g.get('signal_title') or i.get('title')
                log_row = {
                    'signal_id': i['id'],
                    'published_at': now,
                    'call_text': call,
                    'confidence_rating': p.get('confidence_rating'),
                    'impact_tier': p.get('impact_tier'),
                    'expected_outcome': p.get('operational_directive') or p.get('impact_subline'),
                    'prompt_version': p.get('prompt_version'),
                    'model_version': p.get('model_version'),
                    'source_hash': p.get('source_hash'),
                }
                report['published'].append(i['id'])
                report['log_rows'].append(log_row)
                log_sql.append(
                    "insert into public.signal_log (signal_id, published_at, call_text, confidence_rating, impact_tier, expected_outcome, prompt_version, model_version, source_hash) "
                    "select {sid}, {pub}::timestamptz, {call}, {conf}, {tier}, {exp}, {pv}, {mv}, {sh} "
                    "where not exists (select 1 from public.signal_log where signal_id={sid} and source_hash is not distinct from {sh} and call_text is not distinct from {call});".format(
                        sid=json.dumps(i['id']), pub=json.dumps(now), call=json.dumps(call),
                        conf=json.dumps(p.get('confidence_rating')), tier='NULL' if p.get('impact_tier') is None else int(p['impact_tier']),
                        exp=json.dumps(p.get('operational_directive') or p.get('impact_subline')),
                        pv=json.dumps(p.get('prompt_version')), mv=json.dumps(p.get('model_version')),
                        sh=json.dumps(p.get('source_hash')),
                    )
                )
            else:
                p['publish_status'] = 'needs_review'
                report['held'].append({'id': i['id'], 'reason': why})

        g['policy'] = p
        g['signal_title'] = p.get('mechanism_headline') or g.get('signal_title')
        # SQL upsert of publish fields
        pa_sql = 'NULL' if not p.get('published_at') else ("%s::timestamptz" % json.dumps(p.get('published_at')))
        upsert_sql.append(
            "update public.signals set publish_status={ps}, review_status={rs}, provenance_status={prov}, "
            "impact_tier={tier}, confidence_rating={cr}, source_hash={sh}, source_hash_status={shs}, "
            "source_hash_basis={shb}, mechanism_headline={mh}, published_at={pa}, updated_at=now() where id={sid};".format(
                ps=json.dumps(p.get('publish_status')), rs=json.dumps(p.get('review_status')),
                prov=json.dumps(p.get('provenance_status')),
                tier='NULL' if p.get('impact_tier') is None else int(p['impact_tier']),
                cr=json.dumps(p.get('confidence_rating')), sh=json.dumps(p.get('source_hash')),
                shs=json.dumps(p.get('source_hash_status')), shb=json.dumps(p.get('source_hash_basis')),
                mh=json.dumps(p.get('mechanism_headline')),
                pa=pa_sql,
                sid=json.dumps(i['id']),
            )
        )

    feed['version'] = '1.3.1'
    feed['generated'] = now
    feed['publish_meta'] = {
        'prompt_version': validate_v3.PROMPT_VERSION,
        'published_count': len(report['published']),
        'held_count': len(report['held']),
        'quarantined_count': len(report['quarantined']),
        'gate': 'tier_3_4_or_LOW_requires_approval; hard_validation_retry_then_quarantine',
    }
    json.dump(feed, open(FEED, 'w'), indent=2, ensure_ascii=False)
    os.makedirs(OUT, exist_ok=True)
    report['stats'] = {
        'published': len(report['published']),
        'held': len(report['held']),
        'quarantined': len(report['quarantined']),
        'log_rows': len(report['log_rows']),
    }
    json.dump(report, open(os.path.join(OUT, 'v131_publish_report.json'), 'w'), indent=2)
    open(os.path.join(OUT, 'v131_publish.sql'), 'w').write('\n'.join(upsert_sql + review_sql + log_sql))
    print(json.dumps(report['stats'], indent=2))
    print('held', report['held'][:10])
    print('quarantined', report['quarantined'])

if __name__ == '__main__':
    main()
