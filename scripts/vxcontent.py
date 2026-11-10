"""Voxarc Feed content pipeline helpers (pure functions, no network).

- topics(): topic classification shared by every source
- so_what(): the three-line "So what" block (what changed, who it affects, what to watch)
- text_deadlines(): comment / consultation / funding deadlines written in prose
- quality_gate(): the checks every briefing must pass before it is published
All of it is deterministic and rule-based: no model calls, no cost per build.
"""
import datetime, re

TOPIC_RX = {
    'arctic': r'\barctic|greenland|nunavut|iqaluit|northern sea route|northwest passage|nuuk|high north|svalbard|inuit|beaufort|chukchi|polar bear|walrus',
    'ai': r'\bai\b|artificial intelligence|data[- ]cent|compute|gpu|semiconductor|chip|quantum|frontier model|llm|agentic',
    'minerals': r'critical[- ]mineral|critical material|raw material|rare earth|gallium|copper|lithium|helium|yttrium|nickel|cobalt|graphite|seabed|mineral lease|mineral resources|nodules|\bmine[sd]?\b|\bmining\b|refin',
    'geo': r'tariff|export[- ]control|export licen|export administration|entity list|trade|sanction|chokepoint|strait|sovereign|geopolit|geoeconom|stockpil|offtake|supply chain|oil|\bgas\b|energy|wealth fund|investment|security|defen[cs]e',
}
ORDER = ['arctic', 'ai', 'minerals', 'geo']
KICK = {'arctic': 'Arctic', 'ai': 'AI Policy', 'minerals': 'Critical Minerals', 'geo': 'Geoeconomics'}


# Approved taxonomy groups beyond the four legacy desks (www/js/taxonomy.js ids). An item joins a group when its
# title names the group's subject, or its text does so at least `need` times. Official documents use need=2,
# Voxarc's own analysis posts need=3 (longer texts).
TAXO_RX = {
    'ai-investment-infrastructure': r'data[- ]cent(?:er|re)s?|hyperscale|\bcompute (?:capacity|infrastructure|cluster)|\bGPUs?\b|AI (?:infrastructure|factor(?:y|ies)|gigafactor|compute|investment)|sovereign (?:AI|compute)|supercomput',
    'energy-power': r'\bnuclear\b|reactor|spent fuel|uranium|electric (?:grid|power|utilit)|power (?:grid|plant|generation|sector|market)|\bgrid\b|transmission line|liquefied natural gas|\bLNG\b|natural gas pipeline|hydropower|wind turbine|offshore wind|photovoltaic|solar (?:cell|module|energy)|energy storage|generating station',
    'trade-sanctions': r'sanction|\bOFAC\b|tariff|\bduties\b|section 232|section 301|adjusting imports|export control|export administration|entity list|listed entities|end-user control|de minimis|importers? of record|customs|forced labor|\bUFLPA\b|restrictive measures|dual-use|trade (?:agreement|remedy|measures|relief)|market access',
    'strategic-supply-chains': r'supply[- ]chains?|maritime|shipbuilding|deepwater port|\bports?\b (?:infrastructure|of entry|terminal|authority)|terminal 2|shipping (?:route|lane)|freight|logistics|stockpil|critical (?:material|mineral)s? list|industrial (?:base|inputs|machinery)|trade corridor',
    'defense-technology': r'defen[cs]e (?:production|procurement|acquisition|industr|investment|technolog|cooperation|readiness|projects?|research)|office of naval research|\bDFARS\b|munitions|unmanned|\bdrones?\b|counter-UAS|\bmilitary\b|armed forces|\bNATO\b|\bnavy\b|naval|warship|frigate|submarine|fighter jet',
    'semiconductors': r'semiconductor|microelectronic|\bchips?\b|\bDRAM\b|integrated circuit|\bwafers?\b|lithography|foundr(?:y|ies)|chipmak|gallium|germanium',
    'economic-security': r'outbound investment|\bCFIUS\b|foreign investment|investment (?:security|screening)|securities investments|economic security|defense production act|industrial (?:policy|strategy|incentive)|national interest project|project of national interest|sovereign wealth',
    'cyber-digital-sovereignty': r'cyber|critical infrastructure security|information security|data security|sensitive personal data|data (?:locali[sz]ation|residency|access and use|act)|sovereign cloud|digital (?:sovereignty|infrastructure|identity)|\bcloud\b|ransomware',
    'space-satellites': r'\bspace\b|satellite|launch (?:vehicle|site|licens)|reentry|atmospheric return|orbital|\borbit\b|remote sensing|earth observation|spaceport|canadarm|flight safety limits|flight abort',
}
TAXO_IDS = list(TAXO_RX)


def taxo_topics(title, text='', need=2):
    """Approved taxonomy group ids this item belongs to (beyond arctic / ai / minerals / geo)."""
    out = []
    for gid, rx in TAXO_RX.items():
        if re.search(rx, title or '', re.I) or len(re.findall(rx, text or '', re.I)) >= need: out.append(gid)
    return out


def add_taxo(item, need=2):
    """Append approved taxonomy group ids to item['topics'] (legacy topics stay first). Returns the ids added."""
    tps = [t for t in (item.get('topics') or []) if t not in TAXO_RX]
    text = ' '.join([item.get('summary') or '', (item.get('body') or '')[:2500]])
    add = taxo_topics(item.get('title') or '', text, need)
    item['topics'] = tps + add
    return add


def topic_scores(text):
    return {n: len(re.findall(rx, text or '', re.I)) for n, rx in TOPIC_RX.items()}


def topics(kicker, text, need=None):
    k = (kicker or '').lower(); t = []
    if 'arctic' in k: t.append('arctic')
    if re.search(r'\bai\b', k): t.append('ai')
    if 'mineral' in k or 'rare earth' in k: t.append('minerals')
    if 'geo' in k: t.append('geo')
    scores = topic_scores(text)
    for n, c in sorted(scores.items(), key=lambda x: -x[1]):
        th = (need or {}).get(n, 3 if n != 'geo' else 4)
        if c >= th and n not in t: t.append(n)
    if not t: t.append(max(scores, key=scores.get) if max(scores.values()) else 'geo')
    return sorted(t[:3], key=ORDER.index)


# ---------------------------------------------------------------- text helpers
MONTHS = {m: i + 1 for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def sentences(text):
    text = re.sub(r'\s+', ' ', text or '').strip()
    # do not split on "U.S." / "e.g." / "No." style abbreviations
    parts = re.split(r'(?<!\bU\.S\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bNo\.)(?<!\bvs\.)(?<=[.!?])\s+(?=[A-Z0-9“"€$£])', text)
    return [p.strip() for p in parts if p.strip()]


def clip(s, n=150):
    """Shorten to n chars at a clause boundary, never mid-word."""
    s = re.sub(r'\s+', ' ', s or '').strip().rstrip()
    if len(s) <= n: return s
    cut = s[:n]
    for sep in ['; ', ': ', ', ', ' – ', ' — ', ' (']:
        k = cut.rfind(sep)
        if k > n * 0.55: return cut[:k].rstrip(' ,;:(') + '…'
    return cut.rsplit(' ', 1)[0].rstrip(' ,;:') + '…'


def fmt_day(iso):
    y, m, d = (int(x) for x in iso[:10].split('-'))
    return f'{MON[m - 1]} {d}, {y}'


def parse_date(s, ref):
    """'Nov 19', 'November 19, 2026', '19 November 2026', '2026-11-19' -> ISO date. Year inferred from ref (the
    publication date): a month/day without a year that falls before ref belongs to the next year."""
    s = s.strip()
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', s)
    if m: return s[:10]
    m = re.match(r'([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?', s) or None
    if m: mon, day, yr = m.group(1), int(m.group(2)), m.group(3)
    else:
        m = re.match(r'(\d{1,2})\s+([A-Za-z]{3,9})\.?(?:\s+(\d{4}))?', s)
        if not m: return None
        day, mon, yr = int(m.group(1)), m.group(2), m.group(3)
    mi = MONTHS.get(mon[:3].lower())
    if not mi or not 1 <= day <= 31: return None
    y = int(yr) if yr else ref.year
    try: dt = datetime.date(y, mi, day)
    except ValueError: return None
    if not yr and dt < ref - datetime.timedelta(days=14): dt = datetime.date(y + 1, mi, day)
    return dt.isoformat()


DATE_PAT = r'(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*(?:\s+\d{4})?|\d{4}-\d{2}-\d{2})'
DEADLINE_RX = [
    ('comment', r'(?:public )?comments?(?: period)?(?: are| is)? (?:due|close[sd]?|must be received|ends?)(?: on| by)?\s+(' + DATE_PAT + ')'),
    ('comment', r'(?:open )?for (?:public )?comments? until\s+(' + DATE_PAT + ')'),
    ('consultation', r'call for evidence[^.]{0,80}?\(deadline\s+(' + DATE_PAT + r')\)'),
    ('comment', r'(?:submit|send) (?:written )?comments? (?:on or )?(?:by|before)\s+(' + DATE_PAT + ')'),
    ('consultation', r'consultations?(?: period)?(?: runs until| closes?| ends?| open until)(?: on)?\s+(' + DATE_PAT + ')'),
    ('consultation', r'(?:submissions|representations|feedback)(?: are)? (?:due|accepted until|close[sd]?)(?: on| by)?\s+(' + DATE_PAT + ')'),
    ('funding', r'(?:applications?|proposals?|bids?)(?: are)? (?:due|close[sd]?|must be (?:received|submitted))(?: on| by)?\s+(' + DATE_PAT + ')'),
    ('funding', r'(?:submit|send) (?:a |an |your )?(?:complete )?(?:application|proposal)s? (?:on or )?(?:by|before)\s+(' + DATE_PAT + ')'),
    ('deadline', r'deadline (?:is|of|for [^.]{0,60}? is)\s+(' + DATE_PAT + ')'),
    ('event', r'will hold [^.]{0,60}? on (?:[A-Z][a-z]+day, )?(' + DATE_PAT + ')'),
]
DEADLINE_LABEL = {'comment': 'Comments close', 'consultation': 'Consultation closes', 'funding': 'Applications due', 'deadline': 'Deadline', 'effective': 'Takes effect', 'event': 'Key date'}


def text_deadlines(text, published_iso, url=''):
    """Deadlines written in prose. Returns [{type, label, date, url}] sorted by date, unique by (type, date)."""
    ref = datetime.date.fromisoformat(published_iso[:10])
    out, seen = [], set()
    for typ, rx in DEADLINE_RX:
        for m in re.finditer(rx, text or '', re.I):
            iso = parse_date(m.group(1), ref)
            if not iso or (typ, iso) in seen: continue
            if iso < ref.isoformat(): continue  # a deadline before publication is history, not a signal
            seen.add((typ, iso)); out.append({'type': typ, 'label': DEADLINE_LABEL[typ], 'date': iso, 'url': url or ''})
    return sorted(out, key=lambda x: x['date'])


# ---------------------------------------------------------------- "So what"
ROLE_WORDS = [
    (r'\binvestors?\b', 'investors'), (r'\bminers?\b|\bmining compan', 'miners'), (r'offtakers?', 'offtakers'), (r'recyclers?', 'recyclers'),
    (r'exporters?', 'exporters'), (r'importers?', 'importers'), (r'chipmakers?|semiconductor (?:firms|makers|companies)', 'chipmakers'),
    (r'cloud providers?|hyperscalers?', 'cloud providers'), (r'AI (?:labs|developers|companies)|model developers', 'AI developers'),
    (r'data[- ]cent(?:er|re) (?:operators|developers)', 'data-centre developers'), (r'shipp(?:ers|ing (?:companies|operators|lines))|shipowners?|carriers', 'shipping operators'),
    (r'Inuit|Indigenous|First Nations', 'Indigenous communities'), (r'defen[cs]e (?:planners|ministries|contractors)|militar', 'defence planners'),
    (r'insurers?', 'insurers'), (r'utilities', 'utilities'), (r'automakers?|carmakers?', 'automakers'), (r'refiners?|processors?', 'processors'),
    (r'regulators?', 'regulators'), (r'manufacturers?', 'manufacturers'), (r'start-?ups?', 'start-ups'), (r'banks?\b|lenders?', 'lenders'),
]
TOPIC_AUDIENCE = {
    'minerals': 'Miners, processors, offtakers and investors in critical-mineral supply chains',
    'ai': 'AI developers, compute and cloud providers, and the firms that deploy their models',
    'arctic': 'Arctic governments, Indigenous communities, shipping and defence planners',
    'geo': 'Exporters, importers and investors exposed to trade and security policy',
}
WATCH_RX = r'\b(next (?:step|year|month|week|round|phase|vote|session|test)|comes? next|expected|will (?:vote|decide|publish|take effect|resume|need)|talks|vote|deadline|by (?:early |mid-|late )?(?:20\d\d|spring|summer|autumn|fall|winter)|resume|final rule|take[s]? effect|implementation|comes? into force|due|until|pending|still needs?|will|is set to|targets?)\b|\b20(?:2[6-9]|3\d)\b'
CHANGE_RX = r'\b(approved|announced|backed|voted|passed|published|proposed|launched|signed|issued|added|imposed|banned|cut|raised|opened|closed|awarded|unveiled|adopted|released|finali[sz]ed|set|named|blocked|cleared|introduced|ordered|agreed|expanded|tightened|lifted|delayed)\b'


def _section(body, name):
    m = re.search(r'^' + name + r'\s*:\s*(.+)$', body or '', re.M | re.I)
    return m.group(1).strip() if m else ''


ANAPHOR = re.compile(r"(?i)^(that|that's|that’s|this|these|those|it|it's|it’s|they|them|and|but|meanwhile|so|here|\w+ (?:days|weeks|months) (?:earlier|later))\b")


def _who_from(text):
    for rx in [r'\bFor ((?:[\w\-’\' ]{2,40}, ){0,4}[\w\-’\' ]{2,40} (?:and|or) [\w\-’\' ]{2,40}),', r'\bFor ([^,]{3,80}),']:
        m = re.search(rx, text or '')
        if m and not re.match(r'(?i)(now|years|decades|example|instance|the first|once|context|comparison|those|these|them|it|this|that)\b', m.group(1)):
            return m.group(1)
    return ''


def _roles(text):
    found = []
    for rx, lab in ROLE_WORDS:
        if re.search(rx, text or '', re.I) and lab not in found: found.append(lab)
    return found


def _join(a):
    return a[0] if len(a) == 1 else ', '.join(a[:-1]) + ' and ' + a[-1]


def _cap(s): return s[:1].upper() + s[1:] if s else s


def so_what(item):
    """Three short lines: what changed, who it affects, what to watch next. Uses an editorial override when the item
    carries one (item['soWhat'] already set with all three keys), otherwise derives them from the briefing text."""
    sw = item.get('soWhat')
    if isinstance(sw, dict) and all(sw.get(k) for k in ('changed', 'who', 'watch')):
        return {k: clip(sw[k], 160) for k in ('changed', 'who', 'watch')}
    body = item.get('body') or ''
    paras = [p.strip() for p in body.split('\n\n') if p.strip()]
    main = [p for p in paras if not re.match(r'^(\d+[.)]|Why it matters|Caveat|Sources?|Data)\b', p) and not p.endswith('?') and len(p) > 30]
    sents = [s for p in main[:4] for s in sentences(p)]
    # what changed: the first sentence with a change verb, else the lead that is not just a number
    plain = [s for s in sents if not ANAPHOR.match(s) and len(s) > 40 and not s.endswith(':')]
    stat = item.get('stat') or {}
    stat_line = f"{stat['value']}: {stat['label']}" if stat.get('value') and len(stat.get('label') or '') > 25 else ''
    changed = next((s for s in plain if re.search(CHANGE_RX, s, re.I)), '') or stat_line or (plain[0] if plain else '') or item.get('title', '')
    # who it affects: "For X, ..." in Why it matters, else role words in the text, else the topic audience
    why = _section(body, 'Why it matters')
    who = _who_from(why) or _who_from(body)
    if who: who = _cap(who)
    else:
        roles = _roles(why + ' ' + body)
        prim = item.get('primary') or (item.get('topics') or ['geo'])[0]
        who = _cap(_join(roles[:4])) if len(roles) >= 2 else TOPIC_AUDIENCE.get(prim, TOPIC_AUDIENCE['geo'])
    # what to watch: a deadline, else a forward-looking sentence in Caveat / the body, else the next formal step
    dl = next((x for x in item.get('deadlines') or [] if isinstance(x, dict) and re.match(r'^\d{4}-\d{2}-\d{2}$', x.get('date') or '') and x.get('label')), None)
    cav = _section(body, 'Caveat')
    watch = ''
    if dl: watch = f"{dl['label']} {fmt_day(dl['date'])}"
    if not watch:
        cand = [s for s in sentences(cav) + sents[1:] + sentences(why) if re.search(WATCH_RX, s, re.I) and s != changed and not s.endswith(':') and not ANAPHOR.match(s) and len(s) > 30]
        watch = cand[0] if cand else ''
    if not watch and cav: watch = sentences(cav)[0]
    if not watch: watch = 'No dated next step yet. Watch for formal follow-up from the governments named here'
    return {'changed': _cap(clip(changed, 150)), 'who': _cap(clip(who, 120)), 'watch': _cap(clip(watch, 140))}


# ---------------------------------------------------------------- quality gate
FORBIDDEN = re.compile(r'(?i:\bundefined\b|\bnull\b|\[\[|\]\]|lorem ipsum|\bTODO\b|placeholder|deck attached|report attached|in the comments)|\bNaN\b')
GATE = {'min_words': 60, 'min_summary_chars': 60, 'min_title_chars': 12, 'dup_jaccard': 0.8}


def _tok(s): return set(w for w in re.findall(r'[a-z0-9]+', (s or '').lower()) if len(w) > 2)


def has_source_link(i):
    return any(isinstance(s, dict) and re.match(r'^https://\S+$', s.get('url') or '') for s in i.get('sources') or [])


def check_item(i, require_link=True):
    """Returns a list of problems; empty means the briefing can be published."""
    p = []
    title, body, summ = i.get('title') or '', i.get('body') or '', i.get('summary') or ''
    if not i.get('id'): p.append('no id')
    if len(title) < GATE['min_title_chars']: p.append('title too short')
    if len(body.split()) < GATE['min_words']: p.append('thin: fewer than %d words' % GATE['min_words'])
    if len(summ) < GATE['min_summary_chars']: p.append('summary too short')
    if require_link and not has_source_link(i): p.append('no source link')
    if FORBIDDEN.search(' '.join([title, summ, body])): p.append('placeholder or forbidden text')
    sw = i.get('soWhat') or {}
    if not all(isinstance(sw.get(k), str) and len(sw.get(k).strip()) >= 4 for k in ('changed', 'who', 'watch')): p.append('missing So what')
    try: datetime.datetime.fromisoformat((i.get('published') or '').replace('Z', '+00:00'))
    except ValueError: p.append('bad date')
    for dl in i.get('deadlines') or []:
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', dl.get('date') or '') or dl.get('type') not in DEADLINE_LABEL: p.append('bad deadline'); break
    return p


def quality_gate(items, grandfathered=()):
    """Drop briefings that fail the checks and remove duplicates (same id, same source URL or near-identical title;
    the richer copy wins). Ids in `grandfathered` (the back catalogue published before the gate existed) are not
    required to carry a source link but are flagged in the report. Returns (kept, report)."""
    report = {'checked': len(items), 'dropped': [], 'duplicates': [], 'flagged': []}
    def richness(i): return (has_source_link(i), len((i.get('body') or '').split()), len(i.get('keyPoints') or []))
    ok = []
    for i in items:
        legacy = i.get('id') in set(grandfathered)
        probs = check_item(i, require_link=not legacy)
        if probs: report['dropped'].append({'id': i.get('id'), 'title': i.get('title'), 'problems': probs}); continue
        ok.append(i)
    kept = []
    for i in sorted(ok, key=richness, reverse=True):
        urls = {s.get('url') for s in i.get('sources') or [] if s.get('url')}
        dup = None
        for k in kept:
            if k['id'] == i['id']: dup = k; break
            if i.get('origin') == k.get('origin') and i.get('primarySource') and urls & {s.get('url') for s in k.get('sources') or [] if s.get('url')}: dup = k; break
            a, b = _tok(i['title']), _tok(k['title'])
            if a and b and len(a & b) / len(a | b) >= GATE['dup_jaccard']: dup = k; break
        if dup: report['duplicates'].append({'id': i['id'], 'title': i['title'], 'kept': dup['id']}); continue
        kept.append(i)
    kept.sort(key=lambda x: x['published'], reverse=True)
    report['flagged'] = [{'id': i['id'], 'title': i.get('title'), 'problems': ['no source link (back catalogue)']} for i in kept if i['id'] in set(grandfathered) and not has_source_link(i)]
    report['published'] = len(kept)
    return kept, report


# ---------------------------------------------------------------- data cards
CARD_RULES = [  # (card id, topic it needs, pattern in the briefing text)
    ('bis-rules', None, r'export[- ]control|export licen|outbound investment|\bBIS\b|Bureau of Industry and Security'),
    ('usgs-ree', 'minerals', r'rare[- ]earth|\bNdPr\b|neodymium'),
    ('usgs-lithium', 'minerals', r'\blithium'),
    ('usgs-cobalt', 'minerals', r'\bcobalt'),
    ('wb-nickel', 'minerals', r'\bnickel'),
    ('wb-copper', 'minerals', r'\bcopper'),
    ('wb-aluminum', 'minerals', r'\balumin'),
    ('nsidc-ice', 'arctic', r'sea[- ]ice|shipping|northern sea route|northwest passage|\bNSR\b|\bNWP\b|cruise|transit|icebreaker|beaufort|walrus|polar bear'),
]


def attach_card(item, cards, today=None, max_age_days=60):
    """At most one data card per briefing: the first rule whose topic and keyword both match. Cards are current
    indicators, so only briefings from the last `max_age_days` get one."""
    today = today or datetime.date.today()
    try: age = (today - datetime.date.fromisoformat((item.get('published') or '')[:10])).days
    except ValueError: return None
    if age > max_age_days: return None
    by = {c['id']: c for c in cards or []}
    head = ' '.join([item.get('title') or '', item.get('summary') or ''])
    for text in (head, head + ' ' + (item.get('body') or '')):  # a match in the headline beats one deep in the body
        for cid, topic, rx in CARD_RULES:
            if cid in by and (topic is None or topic in (item.get('topics') or [])) and re.search(rx, text, re.I):
                return by[cid]
    return None


# ---------------------------------------------------------------- Week 4: topic desk data cards
# Each topic desk leads with its live official indicator instead of repeating a briefing's number. Only cards that
# carry a title, value, source, as-of date and an https link are published; a desk with no card simply has no hero.
DESK_CARDS = {
    'arctic': ['nsidc-ice'],                               # NSIDC Sea Ice Index: the ice that sets the shipping season
    'minerals': ['wb-copper', 'wb-nickel', 'wb-aluminum'],  # World Bank Pink Sheet monthly prices
    'ai': ['bis-rules'],                                   # BIS export-control final rules, Federal Register API
    'geo': ['bis-rules'],                                  # export controls are also the core trade-security tool
}
DESK_FIELDS = ('id', 'kind', 'title', 'value', 'unit', 'change', 'series', 'seriesLabel', 'asOf', 'asOfLabel', 'source', 'license', 'url', 'weekly', 'weeklyEntityList', 'weeklyLabel', 'daily90', 'daily90Label')


def desk_cards(cards):
    by = {c.get('id'): c for c in cards or [] if isinstance(c, dict)}
    out = []
    for cid in dict.fromkeys(x for ids in DESK_CARDS.values() for x in ids):
        c = by.get(cid)
        if not c or not all(str(c.get(k) or '').strip() for k in ('title', 'value', 'source', 'asOfLabel')): continue
        if not re.match(r'^https://\S+$', str(c.get('url') or '')): continue
        d = {k: c[k] for k in DESK_FIELDS if k in c}
        d['desks'] = [t for t, ids in DESK_CARDS.items() if cid in ids]
        out.append(d)
    return out
