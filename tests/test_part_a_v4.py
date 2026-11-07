#!/usr/bin/env python3
"""Part A v4 gates (body text-identical to v3; enforce in code)."""
import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import validate_v3 as v

fails=[]
def check(cond, msg):
    print(('PASS ' if cond else 'FAIL ') + msg)
    if not cond: fails.append(msg)

check(v.PROMPT_VERSION == 'v4', 'PROMPT_VERSION is v4')

src = (
  "Federal Register notice 2026-22094 Entity List update. "
  "The measure affects suppliers representing 40 percent of the relevant market. "
  "Export license requirement is enforced."
)

# Tier 4 requires market_share excerpt >25%
t4, rat = v.impact_tier_from_fields('Entity List update', 'enforcement', {'value':'40%','excerpt':'40 percent of the relevant market'})
check(t4 == 4 and '25' in rat, 'tier 4 when market share >25% with excerpt')
t3, _ = v.impact_tier_from_fields('Entity List update', 'enforcement', None)
check(t3 == 3, 'without market share max is 3')

r = v.validate_signal({
  'instrument_type':'Entity List update','stage':'enforcement','impact_tier':4,
  'market_share_stated':{'value':'40%'},  # missing excerpt
  'confidence_rating':'HIGH','translated':False,
}, src, hash_basis='source_body')
check(r['normalized']['impact_tier'] <= 3, 'tier 4 without excerpt capped')
check('tier_capped_to_3' in r['warnings'] or r['normalized']['impact_tier']==3, 'tier cap warning or result')

# Translation caps HIGH -> MEDIUM
r2 = v.validate_signal({
  'instrument_type':'study','stage':'draft','impact_tier':1,
  'confidence_rating':'HIGH','translated':True,
}, 'A draft study about minerals. '*5, hash_basis='source_body')
check(r2['normalized']['confidence_rating']=='MEDIUM', 'translated HIGH capped to MEDIUM')
check('confidence_capped_for_translation' in r2['warnings'], 'translation cap warning')

# Identifier must be in source; excerpt mismatch cleared
r3 = v.validate_signal({
  'document_identifier':'9999-FAKE','identifier_excerpt':'not real',
  'instrument_type':'study','stage':'draft','confidence_rating':'LOW','translated':False,
}, src, hash_basis='source_body')
check(r3['normalized'].get('document_identifier') is None, 'fake identifier cleared')

r4 = v.validate_signal({
  'document_identifier':'2026-22094','identifier_excerpt':'Federal Register notice 2026-22094 Entity List',
  'instrument_type':'Entity List update','stage':'enforcement','confidence_rating':'HIGH','translated':False,
  'primary_source_type':'Federal Register','source_url':'https://www.federalregister.gov/d/2026-22094',
}, src, hash_basis='source_body')
check(r4['normalized'].get('document_identifier')=='2026-22094', 'verbatim identifier kept with excerpt')

# High impact needs human review
r5 = v.validate_signal({
  'instrument_type':'Entity List update','stage':'enforcement','confidence_rating':'HIGH','translated':False,
}, src, hash_basis='source_body')
check(r5['needs_human_review'] is True and r5['normalized']['review_status']=='needs_human_review', 'tier3 needs human review')

# Prompt file exists and equals v3 body
pa=open(os.path.join(ROOT,'prompts','ingestion_engine_v4.txt')).read().strip()
pb=open(os.path.join(ROOT,'prompts','ingestion_engine_v3.txt')).read().strip()
check(pa==pb, 'Part A v4 body text-identical to v3')

print('RESULT', len(fails), 'failed')
sys.exit(1 if fails else 0)
