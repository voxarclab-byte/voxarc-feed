#!/usr/bin/env python3
"""Fetch official primary sources and open data for Voxarc Feed.

Writes content/primary_items.json (briefings from official sources) and content/datacards.json (small stat/chart
cards). build_content.py merges both into www/data/feed.json, so the app never calls these services itself.

Sources (all free, no key, used within their published terms):
  - Federal Register API (US Office of the Federal Register): public-domain US government works, no key.
    https://www.federalregister.gov/developers/documentation/api/v1
  - Canada Gazette, Part I (Government of Canada): weekly RSS of issues, then the "Proposed Regulations" pages of
    recent issues. Short excerpts with a link back, as the Reproduction of Federal Law Order allows (not presented as
    an official version).
  - World Bank Commodity Price Data ("Pink Sheet"), CC BY 4.0: nickel, copper and aluminum monthly prices.
  - NSIDC Sea Ice Index v4 (NOAA@NSIDC): daily Arctic sea-ice extent, free with citation.
Polite use: one request at a time, >= 1 s apart, a descriptive User-Agent, short timeouts, nothing retried in a loop.

Usage: python3 scripts/ingest_primary.py [--days 35] [--offline-fixtures DIR]
"""
import argparse, csv, datetime, html, io, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vxcontent as V

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'VoxarcFeed/1.0 (Voxarc Lab policy briefings; +https://voxarclab.io/contact)'
FR_API = 'https://www.federalregister.gov/api/v1/documents.json'
GAZETTE_RSS = 'https://gazette.gc.ca/rss/p1-eng.xml'
WB_XLSX = 'https://thedocs.worldbank.org/en/doc/18675f1d1639c7a34d463f59263ba0a2-0050012025/related/CMO-Historical-Data-Monthly.xlsx'
WB_PAGE = 'https://www.worldbank.org/en/research/commodity-markets'
NSIDC_CSV = 'https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv'
NSIDC_PAGE = 'https://nsidc.org/data/g02135/versions/4'
_last = [0.0]
# A primary-source document must name one of these to enter the feed (topic words like "security" or "energy" alone
# pull in food-stamp and payments rules).
RELEVANT = re.compile(r'(?i)critical[- ]mineral|critical material|rare earth|lithium|cobalt|nickel|graphite|gallium|germanium|antimony|helium|tungsten|uranium|'
                      r'seabed|mineral (?:lease|resources|security)|resources management|mining|\barctic|alaska outer continental|beaufort|chukchi|icebreaker|northern sea route|'
                      r'artificial intelligence|\bAI\b|semiconductor|advanced computing|export administration|entity list|export control|outbound investment|'
                      r'countries of concern|sanction|tariff|section 232|supply chain')


def get(url, binary=False, timeout=25):
    wait = 1.0 - (time.time() - _last[0])
    if wait > 0: time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    _last[0] = time.time()
    return data if binary else data.decode('utf-8', 'replace')


# ---------------------------------------------------------------- Federal Register
FR_FIELDS = ['title', 'type', 'abstract', 'document_number', 'html_url', 'publication_date', 'agencies', 'comments_close_on',
             'effective_on', 'docket_ids', 'dates', 'action']
FR_QUERIES = [
    ('critical minerals', {'conditions[term]': '"critical minerals" | "critical material" | "rare earth"'}),
    ('export controls', {'conditions[agencies][]': 'industry-and-security-bureau'}),
    ('arctic', {'conditions[term]': 'Arctic | Alaska OCS | "polar icebreaker"'}),
    ('artificial intelligence', {'conditions[term]': '"artificial intelligence"', 'conditions[type][]': ['PRORULE', 'RULE']}),
]
FR_SKIP = re.compile(r'(?i)\bmeeting\b|sunshine act|privacy act of 1974|information collection|paperwork reduction|system of records|agency forms|charter renewal|advisory committee')
FR_TYPE = {'Proposed Rule': ('proposed a rule', 'Proposed rule'), 'Rule': ('issued a final rule', 'Final rule'), 'Notice': ('published a notice', 'Notice'),
           'Presidential Document': ('published a presidential document', 'Presidential document')}


def fr_url(params, days, per_page=20):
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    q = [('per_page', per_page), ('order', 'newest'), ('conditions[publication_date][gte]', since)] + [('fields[]', f) for f in FR_FIELDS]
    for k, v in params.items():
        for x in (v if isinstance(v, list) else [v]): q.append((k, x))
    return FR_API + '?' + urllib.parse.urlencode(q)


def agency_names(doc):
    out = []
    for a in doc.get('agencies') or []:
        n = a.get('name') or a.get('raw_name')
        if n and n not in out: out.append(n.replace(' Department', '').strip() if n.endswith(' Department') else n)
    return out


def normalize_fr(doc):
    """Federal Register document -> Voxarc briefing (or None when it is not a useful briefing)."""
    title = re.sub(r'\s+', ' ', doc.get('title') or '').strip()
    abstract = re.sub(r'\s+', ' ', doc.get('abstract') or '').strip()
    if not title or FR_SKIP.search(title): return None
    text = title + ' ' + abstract
    if not RELEVANT.search(title) and len(RELEVANT.findall(abstract)) < 2: return None
    tps = V.topics('', text, need={'arctic': 1, 'ai': 1, 'minerals': 1, 'geo': 1})
    ag = agency_names(doc); agency = ag[-1] if ag else 'A US agency'
    if 'Industry and Security Bureau' in ag: agency = 'The Commerce Department\'s Bureau of Industry and Security (BIS)'
    verb, tlabel = FR_TYPE.get(doc.get('type'), ('published a document', doc.get('type') or 'Document'))
    pub = doc.get('publication_date')
    dls = []
    if doc.get('comments_close_on'):
        appl = re.search(r'(?i)\bappl(?:y|ication)', (doc.get('dates') or '') + ' ' + title) and not re.search(r'(?i)comment', doc.get('dates') or '')
        typ = 'funding' if appl else 'comment'
        dls.append({'type': typ, 'label': V.DEADLINE_LABEL[typ], 'date': doc['comments_close_on'], 'url': doc.get('html_url', '')})
    for x in V.text_deadlines((doc.get('dates') or '') + ' ' + abstract, pub, doc.get('html_url', '')):
        if not any(d['date'] == x['date'] for d in dls): dls.append(x)
    if doc.get('effective_on') and doc['effective_on'] >= pub: dls.append({'type': 'effective', 'label': 'Takes effect', 'date': doc['effective_on'], 'url': doc.get('html_url', '')})
    dls.sort(key=lambda x: x['date'])
    short = title
    if len(title) > 110 and ';' in title:
        segs = [x.strip() for x in title.split(';')]; short = segs[0]
        for x in segs[1:]:
            if len(short) + len(x) + 2 > 110: break
            short += '; ' + x
        if len(short) < 30 and len(segs) > 1: short = V.clip(segs[0] + '; ' + segs[1], 110)
    paras = [abstract] if abstract else []
    if doc.get('dates'): paras.append('Key dates: ' + re.sub(r'\s+', ' ', doc['dates']).strip())
    paras.append('Document type: %s. Agency: %s.%s' % (tlabel, ', '.join(ag) or 'not listed', (' Docket: ' + ', '.join(doc['docket_ids']) + '.') if doc.get('docket_ids') else ''))
    paras.append('Why it matters: This is the official text. Check the Federal Register notice for the exact scope, definitions and how to comment.')
    body = '\n\n'.join(paras)
    prim = next((t for t in ['minerals', 'arctic', 'ai', 'geo'] if t in tps), tps[0])
    who_hits = [s for s in V.sentences(abstract) if re.search(r'(?i)\b(would require|requires?|applies to|apply to|affect|bidders?|exporters?|importers?|companies|entities|operators|applicants|manufacturers|owners|lessees|persons|firms)\b', s) and not re.search(r'(?i)\bannounces?\b', s)]
    watch = None
    nxt = [d for d in dls if d['type'] != 'effective'] or dls
    if nxt: watch = '%s %s on federalregister.gov' % (nxt[0]['label'], V.fmt_day(nxt[0]['date'])) if nxt[0]['type'] == 'comment' else '%s %s' % (nxt[0]['label'], V.fmt_day(nxt[0]['date']))
    item = {
        'id': 'fr-' + doc['document_number'], 'published': pub + 'T12:00:00Z', 'kicker': V.KICK[prim] + ' \u00B7 Federal Register',
        'title': V.clip(short, 110), 'topics': tps, 'primary': prim, 'summary': V.clip(abstract or title, 260), 'body': body,
        'stat': None, 'keyPoints': [x for x in [tlabel + ' from ' + (ag[-1] if ag else 'a US agency'), (nxt[0]['label'] + ' ' + V.fmt_day(nxt[0]['date'])) if nxt else None,
                                                ('Docket ' + doc['docket_ids'][0]) if doc.get('docket_ids') else None] if x],
        'sources': [{'publisher': 'Federal Register', 'date': pub, 'title': title, 'url': doc.get('html_url', '')}],
        'image': None, 'readMinutes': max(1, -(-len(body.split()) // 200)), 'origin': 'Federal Register',
        'primarySource': {'name': 'Federal Register', 'kind': 'Official US government publication', 'terms': 'Public domain (US government work)'},
        'deadlines': dls,
    }
    item['titleMarkup'] = item['title']
    item['soWhat'] = {'changed': '%s %s: %s' % (agency, verb, re.sub(r'^Notice of (?:Publication of )?', '', short)),
                      'who': who_hits[0] if who_hits else V.TOPIC_AUDIENCE[prim],
                      'watch': watch or 'Watch for the final rule or implementing guidance from ' + (ag[-1] if ag else 'the agency')}
    item['soWhat'] = V.so_what(item)
    return item


def fetch_fr(days, limit):
    docs, seen = [], set()
    for name, params in FR_QUERIES:
        try: res = json.loads(get(fr_url(params, days))).get('results') or []
        except Exception as e: print('Federal Register query failed:', name, type(e).__name__, file=sys.stderr); continue
        for d in res:
            if d.get('document_number') in seen: continue
            seen.add(d.get('document_number'))
            it = normalize_fr(d)
            if it: docs.append(it)
    # open comment periods and rules first, then newest
    today = datetime.date.today().isoformat()
    def score(i): return (any(x['date'] >= today and x['type'] != 'effective' for x in i['deadlines']), i['keyPoints'][0].startswith(('Proposed', 'Final')), i['published'])
    docs.sort(key=score, reverse=True)
    picked, per_topic = [], {}
    for i in docs:
        if per_topic.get(i['primary'], 0) >= 2: continue
        per_topic[i['primary']] = per_topic.get(i['primary'], 0) + 1; picked.append(i)
        if len(picked) >= limit: break
    return picked


# ---------------------------------------------------------------- Canada Gazette
def strip_tags(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def gazette_issues(rss_xml, n):
    import xml.etree.ElementTree as ET
    out = []
    for it in ET.fromstring(rss_xml.encode('utf-8')).iter('item'):
        link = (it.findtext('link') or '').strip()
        m = re.search(r'/p1/(\d{4})/(\d{4}-\d{2}-\d{2})/html/index-eng\.html$', link)
        if m: out.append((m.group(2), link))
    return sorted(set(out), reverse=True)[:n]


def gazette_reg_links(index_html, base):
    links = []
    for href, txt in re.findall(r'<a[^>]+href="(\./reg\d+-eng\.html)"[^>]*>(.*?)</a>', index_html, re.S):
        links.append((urllib.parse.urljoin(base, href), strip_tags(txt)))
    return links


def parse_gazette_reg(page_html, pub_date, url):
    """A Canada Gazette, Part I proposed-regulation page -> briefing, or None when it is off-topic."""
    t = strip_tags(page_html)
    m = re.search(r'<title>(.*?)</title>', page_html, re.S)
    title = re.sub(r'^.*?Number \d+:\s*', '', strip_tags(m.group(1))).split(' \u2013 ')[0].split(' - Canada Gazette')[0].strip() if m else ''
    if not title: return None
    dept = re.search(r'Sponsoring (?:department|agency|departments) (.+?) REGULATORY IMPACT', t)
    dept = dept.group(1).strip() if dept else 'Government of Canada'
    issues = re.search(r'\) Issues (.+?) (?:Background|Objective|Objectives|Description) ', t)
    issues = issues.group(1) if issues else ''
    desc = re.search(r' Description (.+?) (?:Regulatory development|Consultation|Modern treaty|Instrument choice|Regulatory analysis) ', t)
    desc = desc.group(1) if desc else ''
    text = title + ' ' + issues + ' ' + desc
    if not RELEVANT.search(title + ' ' + issues): return None
    days = re.search(r'representations concerning the proposed (?:Regulations|Order|regulatory amendments?)[^.]{0,40}? within (\d+) days after the date of publication', t)
    dls = []
    if days:
        close = (datetime.date.fromisoformat(pub_date) + datetime.timedelta(days=int(days.group(1)))).isoformat()
        dls.append({'type': 'comment', 'label': 'Comments close', 'date': close, 'url': url})
    tps = V.topics('', text, need={'arctic': 2, 'ai': 2, 'minerals': 2, 'geo': 4})
    prim = next((x for x in ['minerals', 'arctic', 'ai', 'geo'] if x in tps), tps[0])
    iss = V.sentences(issues)[:3]; ds = V.sentences(desc)[:3]
    body = '\n\n'.join([x for x in [' '.join(iss), ' '.join(ds),
                       'Sponsoring department: %s. Published in the Canada Gazette, Part I, on %s.%s' % (dept, V.fmt_day(pub_date), (' Interested persons may comment within %s days of publication.' % days.group(1)) if days else ''),
                       'Why it matters: This is a proposed regulation, open for comment before it is made final. Read the Gazette notice for the full text and the Regulatory Impact Analysis Statement.'] if x])
    who = next((s for s in V.sentences(desc + ' ' + issues) if re.search(r'(?i)\b(apply to|applies to|affect|who operate|businesses|operators|companies|stakeholders|Indigenous|holders|issuers|providers|institutions)\b', s) and not re.search(r'(?i)^current|^the following|legislation includes', s)), '')
    item = {
        'id': 'cg-' + pub_date + '-' + re.search(r'(reg\d+)-eng', url).group(1), 'published': pub_date + 'T14:00:00Z',
        'kicker': V.KICK[prim] + ' \u00B7 Canada Gazette', 'title': V.clip('Proposed: ' + title, 110), 'topics': tps, 'primary': prim,
        'summary': V.clip(' '.join(iss[:2]) or title, 260), 'body': body, 'stat': None,
        'keyPoints': [x for x in ['Proposed regulation from ' + dept, (dls[0]['label'] + ' ' + V.fmt_day(dls[0]['date'])) if dls else None] if x],
        'sources': [{'publisher': 'Canada Gazette, Part I', 'date': pub_date, 'title': title, 'url': url}],
        'image': None, 'readMinutes': max(1, -(-len(body.split()) // 200)), 'origin': 'Canada Gazette',
        'primarySource': {'name': 'Canada Gazette', 'kind': 'Official Government of Canada publication', 'terms': 'Excerpt with link; not the official version'},
        'deadlines': dls,
    }
    item['titleMarkup'] = item['title']
    item['soWhat'] = {'changed': '%s proposed the %s' % (dept, title), 'who': who or V.TOPIC_AUDIENCE[prim],
                      'watch': ('Comments close %s (%s days after publication)' % (V.fmt_day(dls[0]['date']), days.group(1))) if dls else 'Final regulations in the Canada Gazette, Part II'}
    item['soWhat'] = V.so_what(item)
    return item


def fetch_gazette(issues_n, limit):
    out = []
    try: issues = gazette_issues(get(GAZETTE_RSS), issues_n)
    except Exception as e: print('Canada Gazette RSS failed:', type(e).__name__, file=sys.stderr); return out
    for date, link in issues:
        try: regs = gazette_reg_links(get(link), link)
        except Exception as e: print('Gazette issue failed:', date, type(e).__name__, file=sys.stderr); continue
        for url, _ in regs[:6]:
            try: it = parse_gazette_reg(get(url), date, url)
            except Exception as e: print('Gazette page failed:', url, type(e).__name__, file=sys.stderr); continue
            if it: out.append(it)
            if len(out) >= limit: return out
    return out


# ---------------------------------------------------------------- data cards
def wb_cards(xlsx_bytes, metals=(('Nickel', 'wb-nickel'), ('Copper', 'wb-copper'), ('Aluminum', 'wb-aluminum'))):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), read_only=True, data_only=True)
    rows = list(wb['Monthly Prices'].iter_rows(values_only=True))
    hdr = next(r for r in rows if r and 'Nickel' in r); units = rows[rows.index(hdr) + 1]
    data = [r for r in rows if r and isinstance(r[0], str) and re.match(r'^\d{4}M\d{2}$', r[0])]
    cards = []
    for name, cid in metals:
        k = list(hdr).index(name)
        ser = [(r[0], float(r[k])) for r in data if isinstance(r[k], (int, float))][-13:]
        if len(ser) < 13: continue
        last, prev = ser[-1][1], ser[0][1]
        y, m = ser[-1][0].split('M')
        cards.append({'id': cid, 'kind': 'price', 'title': name + ' price', 'value': '${:,.0f}'.format(last), 'unit': 'per tonne' if 'mt' in str(units[k]) else str(units[k]),
                      'change': '{:+.0f}% vs a year earlier'.format((last / prev - 1) * 100), 'series': [round(v, 1) for _, v in ser],
                      'seriesLabel': 'Monthly average, last 13 months', 'asOf': '%s-%s' % (y, m), 'asOfLabel': '%s %s' % (V.MON[int(m) - 1], y),
                      'source': 'World Bank Commodity Price Data (Pink Sheet)', 'license': 'CC BY 4.0', 'url': WB_PAGE})
    return cards


def bis_card(results, today=None):
    """Count of BIS final rules (export controls) per month from Federal Register results."""
    today = today or datetime.date.today()
    months = []
    y, m = today.year, today.month
    for _ in range(12):
        months.insert(0, '%04d-%02d' % (y, m)); m -= 1
        if m == 0: y, m = y - 1, 12
    counts = {k: 0 for k in months}
    for r in results:
        k = (r.get('publication_date') or '')[:7]
        if k in counts: counts[k] += 1
    ytd = sum(v for k, v in counts.items() if k.startswith(str(today.year)))
    return {'id': 'bis-rules', 'kind': 'count', 'title': 'US export-control rules (BIS)', 'value': str(ytd), 'unit': 'final rules in %d so far' % today.year,
            'change': '%d in the last 12 months' % sum(counts.values()), 'series': [counts[k] for k in months], 'seriesLabel': 'Final rules per month, last 12 months',
            'asOf': today.isoformat(), 'asOfLabel': V.fmt_day(today.isoformat()), 'source': 'Federal Register API, Bureau of Industry and Security',
            'license': 'Public domain (US government work)', 'url': 'https://www.federalregister.gov/agencies/industry-and-security-bureau'}


def nsidc_card(csv_text):
    rows = []
    for r in csv.reader(io.StringIO(csv_text)):
        if len(r) < 4 or not r[0].strip().isdigit(): continue
        try: rows.append((datetime.date(int(r[0]), int(r[1]), int(r[2])), float(r[3])))
        except ValueError: continue
    if len(rows) < 60: return None
    last_d, last_v = rows[-1]
    base = [v for d, v in rows if 1981 <= d.year <= 2010 and d.month == last_d.month and abs(d.day - last_d.day) <= 2]
    avg = sum(base) / len(base) if base else None
    ser = [v for _, v in rows[-30:]]
    return {'id': 'nsidc-ice', 'kind': 'level', 'title': 'Arctic sea-ice extent', 'value': '%.2fM km\u00B2' % last_v, 'unit': 'daily extent',
            'change': ('%+.2fM km\u00B2 vs the 1981\u20132010 average for the date' % (last_v - avg)) if avg else '', 'series': [round(v, 3) for v in ser],
            'seriesLabel': 'Daily, last 30 days', 'asOf': last_d.isoformat(), 'asOfLabel': V.fmt_day(last_d.isoformat()),
            'source': 'NSIDC Sea Ice Index, Version 4 (NOAA@NSIDC)', 'license': 'Free to use with citation', 'url': NSIDC_PAGE}


def fetch_cards():
    cards, status = [], {}
    try:
        url = WB_XLSX  # the file id changes each month: take the current link from the World Bank page when it is there
        try:
            m = re.search(r'https://thedocs\.worldbank\.org/[^"\s]+CMO-Historical-Data-Monthly\.xlsx', get(WB_PAGE))
            if m: url = m.group(0)
        except Exception: pass
        cards += wb_cards(get(url, binary=True, timeout=40)); status['worldbank'] = 'ok'
    except Exception as e: status['worldbank'] = 'failed: ' + type(e).__name__
    try:
        since = datetime.date.today().replace(day=1) - datetime.timedelta(days=335)
        url = FR_API + '?' + urllib.parse.urlencode([('per_page', 500), ('conditions[agencies][]', 'industry-and-security-bureau'), ('conditions[type][]', 'RULE'),
                                                    ('conditions[publication_date][gte]', since.replace(day=1).isoformat()), ('fields[]', 'publication_date'), ('fields[]', 'title')])
        cards.append(bis_card(json.loads(get(url)).get('results') or [])); status['bis'] = 'ok'
    except Exception as e: status['bis'] = 'failed: ' + type(e).__name__
    try:
        c = nsidc_card(get(NSIDC_CSV, timeout=40))
        if c: cards.append(c)
        status['nsidc'] = 'ok' if c else 'no data'
    except Exception as e: status['nsidc'] = 'failed: ' + type(e).__name__
    return cards, status


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=35)
    ap.add_argument('--fr-limit', type=int, default=5)
    ap.add_argument('--gazette-issues', type=int, default=4)
    ap.add_argument('--gazette-limit', type=int, default=2)
    a = ap.parse_args()
    fr = fetch_fr(a.days, a.fr_limit)
    cg = fetch_gazette(a.gazette_issues, a.gazette_limit)
    cards, st = fetch_cards()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    json.dump({'fetched': now, 'sources': {'federal_register': len(fr), 'canada_gazette': len(cg)}, 'items': fr + cg},
              open(os.path.join(ROOT, 'content', 'primary_items.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({'fetched': now, 'status': st, 'cards': cards}, open(os.path.join(ROOT, 'content', 'datacards.json'), 'w'), ensure_ascii=False, indent=1)
    print('Federal Register:', len(fr), '| Canada Gazette:', len(cg), '| data cards:', [c['id'] for c in cards], st)
    for i in fr + cg: print(' ', i['published'][:10], i['id'], i['title'][:70], [d['label'] + ' ' + d['date'] for d in i['deadlines']])
