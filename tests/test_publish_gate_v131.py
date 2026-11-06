#!/usr/bin/env python3
"""Targeted tests: validator, retry/quarantine, publish gate, provenance honesty, Arctic mechanism."""
import json, os, sys, tempfile, shutil
HERE=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import validate_v3 as v

fails=[]
def check(cond, msg):
    print(('PASS ' if cond else 'FAIL ') + msg)
    if not cond: fails.append(msg)

# Provenance: hostname alone is not gazette
check(v.provenance_of('Official government', 'https://www.fmprc.gov.cn/x', None) == 'OFFICIAL_NON_GAZETTE', 'MFA host is non-gazette official')
check(v.provenance_of('Official government', 'https://www.federalregister.gov/d/1', '2026-22094') != 'OFFICIAL_GAZETTE_VERIFIED', 'FR host without gazette source type is not gazette verified')
check(v.provenance_of('Federal Register', 'https://www.federalregister.gov/d/1', '2026-22094') == 'OFFICIAL_GAZETTE_VERIFIED', 'FR + type + doc id is gazette verified')
check(v.provenance_of('Federal Register', 'https://example.com/x', '2026-22094') != 'OFFICIAL_GAZETTE_VERIFIED', 'FR type on non-gazette host is not gazette verified')

# Hash from source body
h=v.source_hash('hello body')
check(len(h)==64, 'source hash sha256 length')
r=v.validate_signal({'impact_tier':1,'confidence_rating':'HIGH'}, 'hello body '*10, hash_basis='source_body')
check(r['normalized']['source_hash_status']=='verified' and r['normalized']['source_hash_basis']=='source_body', 'verified hash from body')
r2=v.validate_signal({'impact_tier':1}, '', hash_basis='unverified_migrated')
check(r2['normalized']['source_hash_status']=='unverified_migrated' and r2['normalized']['source_hash'] is None, 'migrated unverified has null hash')
check(r2['quarantine'] if 'quarantine' in r2 else (not r2['ok']), 'empty source fails hard')

# Retry then quarantine on persistent hard error
bad={'hs_code':'9999.99.99','impact_tier':1,'confidence_rating':'HIGH','primary_source_type':'Federal Register','document_identifier':'1','source_url':'https://www.federalregister.gov/d/1'}
out=v.validate_with_retry(bad, 'This source has no HS code at all. '*5, hash_basis='source_body')
check(out['attempts']==2 and out['normalized'].get('hs_code') is None and out['ok'], 'HS not in source cleared on retry and ok')

# Tier recompute: enforcement stage alone without restrictive instrument is tier 1
t1, _=v.impact_tier_from_fields(None, 'enforcement', None)
check(t1==1, 'enforcement without restrictive instrument is tier 1')
t3, _=v.impact_tier_from_fields('Entity List update', 'enforcement', None)
check(t3==3, 'entity list + enforcement is tier 3')

# Dates: prose kept
iso, prose=v.parse_date_flexible('1 October 2026')
check(iso=='2026-10-01' and prose is not None, 'prose date parses to ISO and keeps raw')
iso2, prose2=v.parse_date_flexible('sometime next winter')
check(iso2 is None and prose2=='sometime next winter', 'unparseable prose kept without fake ISO')

# Feed publish gate: held LOW not published; UFLPA published; Arctic mechanism-first
feed=json.load(open(os.path.join(ROOT,'www/data/feed.json')))
by={i['id']:i['signal']['policy'] for i in feed['items']}
check(by['fr-2026-22094'].get('publish_status')=='published' and by['fr-2026-22094'].get('review_status')=='approved', 'UFLPA published after recorded approval')
check(by['6ad66e84a07c63635f9885eb'].get('publish_status')!='published', 'LOW confidence Goldman held')
arctic=by['6acf6f0f0708b0daf40ec136']
check(arctic.get('mechanism_headline','').startswith('China MFA |'), 'Arctic mechanism-first Issuing Body | Vehicle | Scope')
check('building demand' not in (arctic.get('mechanism_headline') or '').lower(), 'Arctic not news-style building demand')
check(arctic.get('procedural_stage') in (None, '', 'NOT_DETERMINABLE'), 'Arctic stage not false enforcement')
check(arctic.get('source_hash_status')=='verified' and arctic.get('source_hash_basis')=='source_body', 'Arctic hash from source body')
pub=sum(1 for i in feed['items'] if i['signal']['policy'].get('publish_status')=='published')
held=sum(1 for i in feed['items'] if i['signal']['policy'].get('publish_status')!='published')
check(pub==40 and held==3, f'40 published / 3 held (got {pub}/{held})')

# Anchor not backfilled
sig={'quantitative_anchors':[{'value':'99%','excerpt':'not in source'}], 'impact_tier':1,'confidence_rating':'HIGH'}
vr=v.validate_signal(sig, 'The document mentions nothing of that figure.', hash_basis='source_body')
check(vr['normalized']['quantitative_anchors']==[], 'ungrounded anchor dropped')

print('RESULT', len(fails), 'failed')
sys.exit(1 if fails else 0)
