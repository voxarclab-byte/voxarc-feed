#!/usr/bin/env python3
"""Build the Voxarc Feed content file (www/data/feed.json).

Source of truth: Voxarc Lab's own published LinkedIn posts (content/linkedin_posts.json, exported
from the Voxarc Lab Buffer account, status=sent). Posts that came out of the daily content pipeline
are enriched with the structured fields of their spec (headline, key figure, key points, sources)
from /workspace/voxarc/daily/<slug>/spec.json.

Usage: python3 scripts/build_content.py [--posts content/linkedin_posts.json] [--daily /workspace/voxarc/daily] [--out www/data/feed.json]
"""
import json, os, re, sys, glob, datetime, unicodedata, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vxcontent as V

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument('--posts', default=os.path.join(ROOT, 'content', 'linkedin_posts.json'))
ap.add_argument('--daily', default='/workspace/voxarc/daily')
ap.add_argument('--out', default=os.path.join(ROOT, 'www', 'data', 'feed.json'))
ap.add_argument('--primary', default=os.path.join(ROOT, 'content', 'primary_items.json'), help='official-source briefings from ingest_primary.py')
ap.add_argument('--cards', default=os.path.join(ROOT, 'content', 'datacards.json'), help='data cards from ingest_primary.py')
A = ap.parse_args()

# Brand / promotional posts are not briefings.
EXCLUDE_STARTS = ["We’re drowning in information", "We're drowning in information", "Early Access to Voxarc", "I’ve spent years watching",
                  "Your morning briefing is 26 hours late", "Policy changes don't wait", "For the last decade, AI has been optimized"]
MIN_WORDS = 130

def norm_math(s):  # turn LinkedIn "bold" math letters into plain letters, keep superscripts
    return ''.join(unicodedata.normalize('NFKC', c) if 0x1D400 <= ord(c) <= 0x1D7FF else c for c in s)

def strip_emoji(s):
    return re.sub(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200b]', '', s)

def clean_body(txt):
    txt = norm_math(txt).replace('\u200b', '')
    out = []
    for l in txt.splitlines():
        s = l.strip()
        if re.fullmatch(r'(#\S+\s*)+', s): continue
        if s.lower().startswith('decision-ready policy intelligence'): continue
        if re.fullmatch(r'https?://\S+', s): continue
        l = re.sub(r'\*\*(.+?)\*\*', r'\1', l)
        l = re.sub(r'(?<![\w@])@(?=[A-Z])', '', l)          # LinkedIn @mentions
        l = re.sub(r'\s#\w+', '', l) if s.count('#') > 2 else l
        out.append(strip_emoji(l).rstrip())
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()

def key(t): return re.sub(r'\W+', '', norm_math(t).lower())[:60]

TOPIC_RX = {
    'arctic': r'\barctic|greenland|nunavut|iqaluit|northern sea route|northwest passage|nuuk|high north|svalbard|inuit',
    'ai': r'\bai\b|artificial intelligence|data[- ]cent|compute|gpu|semiconductor|chip|quantum|frontier model|llm|agentic',
    'minerals': r'critical[- ]mineral|rare earth|gallium|copper|lithium|helium|yttrium|nickel|cobalt|graphite|seabed|\bmine[sd]?\b|mining|refin',
    'geo': r'tariff|export[- ]control|export licen|trade|sanction|chokepoint|strait|sovereign|geopolit|geoeconom|stockpil|offtake|supply chain|oil|\bgas\b|energy|wealth fund|investment|security|defen[cs]e',
}
def topics(kicker, text):
    k = kicker.lower(); t = []
    if 'arctic' in k: t.append('arctic')
    if re.search(r'\bai\b', k): t.append('ai')
    if 'mineral' in k or 'rare earth' in k: t.append('minerals')
    if 'geo' in k: t.append('geo')
    scores = {n: len(re.findall(rx, text, re.I)) for n, rx in TOPIC_RX.items()}
    for n, c in sorted(scores.items(), key=lambda x: -x[1]):
        need = 3 if n != 'geo' else 4
        if c >= need and n not in t: t.append(n)
    if not t: t.append(max(scores, key=scores.get))
    order = ['arctic', 'ai', 'minerals', 'geo']
    return sorted(t[:3], key=order.index)

KICK = {'arctic': 'Arctic', 'ai': 'AI Policy', 'minerals': 'Critical Minerals', 'geo': 'Geoeconomics'}
STAT_RX = re.compile(r'^((?:[A-Z]{0,2}[$€£])?\d[\d.,²⁶]*\s?(?:%|[a-zA-Z]+)?(?:\s(?:billion|million|kg|days|GW|tasks|FLOPs|cable system|instead of \d+|vs \d+|full, against a \d+% target|AI bills))?)\.\s+(.*)$', re.S)

def derive(body):
    paras = [p.strip() for p in body.split('\n\n') if p.strip()]
    first = paras[0] if paras else ''
    stat = None
    m = STAT_RX.match(first.replace('\n', ' ') + (' ' + paras[1] if len(paras) > 1 and len(first) < 40 else ''))
    if m and len(m.group(1)) <= 40:
        rest = m.group(2).strip()
        lab = re.split(r'(?<=[.!?])\s', rest, maxsplit=1)[0]
        lab = re.sub(r"^(That's|That is|That’s)\s+", '', lab).rstrip('.')
        if len(lab) > 150: lab = lab[:147].rsplit(' ', 1)[0] + '…'
        stat = {'value': m.group(1), 'label': lab[0].upper() + lab[1:] if lab else ''}
    # title: first sentence of the post (or first line), trimmed
    line = first.split('\n')[0].strip()
    sent = re.split(r'(?<=[.!?])\s', line, maxsplit=1)[0].strip()
    if stat and len(sent) <= 45:  # "104 vs 35." -> use the following sentence as headline
        nxt = re.split(r'(?<=[.!?])\s', (first + ' ' + (paras[1] if len(paras) > 1 else '')).replace('\n', ' '), maxsplit=2)
        sent = (nxt[1] if len(nxt) > 1 else sent).strip()
    title = sent.rstrip('.').strip(' :')
    if len(title) > 110:
        cut = title[:108]; cut = cut.rsplit(' ', 1)[0]
        title = cut.rstrip(',;:—-') + '…'
    summary = first.replace('\n', ' ')
    if len(paras) > 1 and len(summary) < 120: summary += ' ' + paras[1].replace('\n', ' ')
    if len(summary) > 260: summary = summary[:257].rsplit(' ', 1)[0] + '…'
    srcs = []
    for l in body.splitlines():
        mm = re.match(r'^\s*(Sources?|Data)\s*:\s*(.+)$', l)
        if mm: srcs.append({'publisher': 'Source', 'date': '', 'title': mm.group(2).strip(), 'url': ''})
    return title, stat, summary, srcs

# daily pipeline specs, keyed by the start of their LinkedIn text
specs = {}
for d in glob.glob(os.path.join(A.daily, '*/')):
    sp, li = os.path.join(d, 'spec.json'), os.path.join(d, 'linkedin.txt')
    if os.path.exists(sp) and os.path.exists(li):
        specs[key(open(li).read())] = json.load(open(sp))

posts = json.load(open(A.posts))
OV = json.load(open(os.path.join(ROOT, 'content', 'overrides.json'))) if os.path.exists(os.path.join(ROOT, 'content', 'overrides.json')) else {'exclude': [], 'titles': {}}
BF_PATH = os.path.join(ROOT, 'content', 'source_backfill.json')
BF = json.load(open(BF_PATH)) if os.path.exists(BF_PATH) else {'sources': {}, 'dropped': {}}
items, seen = [], set()
for p in posts:
    if p['id'] in BF.get('dropped', {}): continue  # could not be sourced: withdrawn from the app
    raw = p['text'] or ''
    if len(raw.split()) < MIN_WORDS or p['id'] in OV.get('exclude', []): continue
    if any(norm_math(strip_emoji(raw)).strip().startswith(x) for x in EXCLUDE_STARTS): continue
    k = key(raw)
    if k in seen: continue
    seen.add(k)
    body = clean_body(raw)
    lines = []
    for l in body.split('\n'):
        st = l.strip()
        for rx, rep in OV.get('line_edits', []):
            st2 = re.sub(rx, rep, st)
            if st2 != st: st = st2; l = st2
        if st == '' and l.strip() != '': continue
        lines.append(l)
    body = re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip()
    body = re.sub(r'(?<!\w)\*([^*\n]+)\*(?!\w)', r'\1', body)
    title, stat, summary, srcs = derive(body)
    spec = specs.get(k) or next((v for kk, v in specs.items() if kk[:40] == k[:40]), None)
    kicker = None; key_points = []; title_md = None; sources = srcs; sw = None
    if spec:
        title_md = spec['headline']; title = re.sub(r'\[\[|\]\]', '', title_md)
        kicker = spec.get('kicker'); stat = spec.get('stat') or stat
        key_points = [re.sub(r'\[\[|\]\]', '', x) for x in spec.get('lines', [])]
        sources = spec.get('sources') or srcs
        sw = spec.get('so_what')
    if p['id'] in BF.get('sources', {}):  # checked source links backfilled for the back catalogue
        linked = [{k: v for k, v in x.items() if k != 'check'} for x in BF['sources'][p['id']]]
        sources = linked + [x for x in sources if x.get('url') and x.get('url') not in {y['url'] for y in linked}]
    if not spec and p['id'] in OV.get('titles', {}):
        title_md = OV['titles'][p['id']]; title = re.sub(r'\[\[|\]\]', '', title_md)
    tps = topics(kicker or '', body)
    if not kicker:
        sc = {n: len(re.findall(TOPIC_RX[n], body, re.I)) for n in tps}
        kicker = KICK[max(tps, key=lambda n: sc[n])] + ' · Analysis'
    words = len(body.split())
    items.append({
        'id': p['id'], 'published': p['sentAt'], 'kicker': kicker, 'title': title, 'titleMarkup': title_md or title,
        'topics': tps, 'primary': next((n for n in ['arctic', 'minerals', 'ai', 'geo'] if KICK[n].split()[0].lower() in kicker.lower() and n in tps), tps[0]), 'summary': summary, 'body': body, 'stat': stat, 'keyPoints': key_points,
        'sources': [dict(s, url='' if s.get('url') in OV.get('dead_urls', []) else s.get('url', '')) for s in sources if s.get('title')], 'image': None, 'readMinutes': max(1, -(-words // 200)),
        'origin': 'Voxarc Lab on LinkedIn',
    })
    it = items[-1]
    it['deadlines'] = V.text_deadlines(body, p['sentAt'], next((s.get('url') for s in it['sources'] if s.get('url')), ''))
    if OV.get('so_what', {}).get(p['id']): sw = OV['so_what'][p['id']]
    if sw: it['soWhat'] = sw
    it['soWhat'] = V.so_what(it)
# Sprint W3: no grandfathering. Every item, old or new, needs a source link to publish.
legacy_ids = set()
primary = json.load(open(A.primary))['items'] if os.path.exists(A.primary) else []
cards = json.load(open(A.cards))['cards'] if os.path.exists(A.cards) else []
for it in primary:
    it['soWhat'] = V.so_what(it)
items, report = V.quality_gate(items + primary, grandfathered=legacy_ids)
report['withdrawn_unsourced'] = [{'id': k, 'reason': v} for k, v in BF.get('dropped', {}).items()]
for it in items:
    c = V.attach_card(it, cards)
    if c: it['dataCard'] = c
json.dump(report, open(os.path.join(ROOT, 'content', 'quality_report.json'), 'w'), ensure_ascii=False, indent=1)
print('quality gate:', report['checked'], 'checked,', len(report['dropped']), 'dropped,', len(report['duplicates']), 'duplicates,', len(report['withdrawn_unsourced']), 'unsourced back-catalogue items withdrawn,', report['published'], 'published')
for d in report['dropped']: print('  dropped:', d['id'], d['problems'])
items.sort(key=lambda x: x['published'], reverse=True)
feed = {'version': 1, 'publisher': 'Voxarc Lab', 'generated': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), 'items': items,
        'dataCards': V.desk_cards(cards)}  # Week 4: topic desk heroes (source and as-of date on every card)
os.makedirs(os.path.dirname(A.out), exist_ok=True)
json.dump(feed, open(A.out, 'w'), ensure_ascii=False, indent=1)
from collections import Counter
c = Counter(t for i in items for t in i['topics'])
print(len(items), 'briefings ->', A.out, dict(c), 'with spec:', sum(1 for i in items if i['keyPoints']), 'primary:', sum(1 for i in items if i.get('primarySource')),
      'with deadlines:', sum(1 for i in items if i.get('deadlines')), 'with data cards:', sum(1 for i in items if i.get('dataCard')))
for i in items: print(i['published'][:10], ','.join(i['topics']).ljust(20), ((i['stat'] or {}).get('value') or '-').ljust(14), i['title'][:70], ('[' + i['dataCard']['id'] + ']') if i.get('dataCard') else '')
