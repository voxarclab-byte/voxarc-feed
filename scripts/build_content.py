#!/usr/bin/env python3
"""Build the bundled Voxarc Lab briefing feed (www/data/feed.json + www/img/*.jpg)
from the Voxarc Lab daily content pipeline output (daily/<slug>/spec.json + linkedin.txt).
Usage: python3 scripts/build_content.py /workspace/voxarc/daily [/workspace/voxarc/specs]
"""
import json, os, re, sys, glob, datetime
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
DAILY = ARGS[0] if len(ARGS) > 0 else '/workspace/voxarc/daily'
SPECS = ARGS[1] if len(ARGS) > 1 else '/workspace/voxarc/specs'
OUT = os.path.join(ROOT, 'www', 'data', 'feed.json')
IMG = os.path.join(ROOT, 'www', 'img', 'briefs')
os.makedirs(os.path.dirname(OUT), exist_ok=True); os.makedirs(IMG, exist_ok=True)

GEO = re.compile(r'tariff|export[- ]control|export licen|export ban|trade (talk|deal|war|consult|mechanism)|investment (filter|screen)|sanction|state[- ]?(owned|equity|stake)|sovereign|geopolit|geoeconom|strategic autonomy|supply chain|offtake|stockpil', re.I)

def topics(kicker, text):
    k = kicker.lower(); t = set()
    if 'arctic' in k or re.search(r'\barctic\b', text[:600], re.I): t.add('arctic')
    if re.search(r'\bai\b', k): t.add('ai')
    if 'mineral' in k or 'rare earth' in k or re.search(r'rare earth|critical mineral|lithium|gallium', text[:800], re.I): t.add('minerals')
    if 'geo' in k or len(GEO.findall(text)) >= 2: t.add('geo')
    return sorted(t)

def clean_body(txt):
    lines = txt.strip().splitlines()
    out = []
    for l in lines:
        s = l.strip()
        if re.fullmatch(r'(#\w+\s*)+', s): continue
        if s.lower().startswith('decision-ready policy intelligence'): continue
        out.append(l.rstrip())
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()

items = []
for d in sorted(glob.glob(os.path.join(DAILY, '*/'))):
    slug = os.path.basename(d.rstrip('/'))
    spec_p = os.path.join(d, 'spec.json')
    if not os.path.exists(spec_p):
        alt = os.path.join(SPECS, slug + '.json')
        if not os.path.exists(alt): continue
        spec_p = alt
    spec = json.load(open(spec_p))
    li = os.path.join(d, 'linkedin.txt')
    body = open(li).read() if os.path.exists(li) else (spec.get('captions', {}) or {}).get('linkedin', '')
    if not body.strip(): continue
    body = clean_body(body)
    m = re.match(r'(\d{4}-\d{2}-\d{2})(?:-(\d{2})(\d{2}))?', slug)
    date = m.group(1); hh, mm = (m.group(2), m.group(3)) if m.group(2) else ('07', '00')
    published = f'{date}T{hh}:{mm}:00-04:00'
    headline_md = spec['headline']
    title = re.sub(r'\[\[|\]\]', '', headline_md)
    kicker = spec.get('kicker', 'Policy Signal')
    img_rel = None
    for cand in ([] if '--with-images' not in sys.argv else ['post_x_1600x900.png', 'post_square_1080x1080.png']):
        p = os.path.join(d, cand)
        if os.path.exists(p):
            im = Image.open(p).convert('RGB'); im.thumbnail((960, 960))
            fn = f'{slug}.jpg'; im.save(os.path.join(IMG, fn), quality=78, optimize=True, progressive=True)
            img_rel = f'img/briefs/{fn}'; break
    paras = [p.strip() for p in body.split('\n\n') if p.strip()]
    summary = paras[0] if paras else title
    if len(paras) > 1 and len(summary) < 90: summary = summary + ' ' + paras[1]
    words = len(body.split())
    items.append({
        'id': slug, 'published': published, 'kicker': kicker, 'title': title, 'titleMarkup': headline_md,
        'topics': topics(kicker, body), 'summary': summary, 'body': body,
        'stat': spec.get('stat'), 'keyPoints': [re.sub(r'\[\[|\]\]', '', x) for x in spec.get('lines', [])],
        'sources': spec.get('sources', []), 'sourceLine': spec.get('source_line', ''),
        'image': img_rel, 'readMinutes': max(1, -(-words // 200)),
    })
items.sort(key=lambda x: x['published'], reverse=True)
feed = {'version': 1, 'publisher': 'Voxarc Lab', 'generated': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'items': items}
json.dump(feed, open(OUT, 'w'), ensure_ascii=False, indent=1)
print(len(items), 'briefings ->', OUT)
for i in items: print(i['id'], i['topics'], i['title'][:60])
