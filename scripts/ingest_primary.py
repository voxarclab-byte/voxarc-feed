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
  - EUR-Lex, Official Journal of the EU (L series) RSS: reuse allowed for commercial or non-commercial purposes with
    the source acknowledged (Commission Decision 2011/833/EU, EUR-Lex legal notice). Titles only, linked to the act.
  - Natural Resources Canada news releases via the Government of Canada news API (api.io.canada.ca): title, the
    one-paragraph lead and a link back, attributed (canada.ca terms: non-commercial reproduction with attribution).
  - Grants.gov search2 / fetchOpportunity API (no key; US government data): open funding calls and their close dates,
    which feed "Upcoming deadlines". Agency contact names, e-mails and phones are never copied.
  - USGS Mineral Commodity Summaries 2026 (public domain, US government work): lithium, cobalt and rare earths.
  - Not used: Arctic Council documents (terms for reuse are not clearly stated), Regulations.gov (needs an API key).
  - World Bank Commodity Price Data ("Pink Sheet"), CC BY 4.0: nickel, copper and aluminum monthly prices.
  - NSIDC Sea Ice Index v4 (NOAA@NSIDC): daily Arctic sea-ice extent, free with citation.
  - Government of Canada news releases, all departments (same api.io.canada.ca feed as NRCan): only releases whose
    title names an approved topic (trade, sanctions, defence, nuclear, ports, space, cyber, AI, minerals, Arctic).
Coverage (Nov 10, 2026): Federal Register queries were widened from 4 search terms to agency and document-type queries
(OFAC, USTR, CBP, BIS, FERC, NRC, DOE, FCC space, FAA commercial space, DFARS, Treasury investment security,
presidential documents) so every approved taxonomy group in www/js/taxonomy.js has an official feed. Items are
tagged with those group ids (vxcontent.TAXO_RX) in addition to arctic / ai / minerals / geo.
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
EURLEX_RSS = 'https://eur-lex.europa.eu/EN/display-feed.rss?rssId=222'
NRCAN_API = 'https://api.io.canada.ca/io-server/gc/news/en/v2?dept=naturalresourcescanada&type=newsreleases&sort=publishedDate&orderBy=desc&pick=15&format=atom'
GRANTS_SEARCH = 'https://api.grants.gov/v1/api/search2'
GRANTS_FETCH = 'https://api.grants.gov/v1/api/fetchOpportunity'
GRANTS_QUERIES = ['critical minerals', 'rare earth', 'Arctic', 'artificial intelligence', 'semiconductor', 'cybersecurity', 'nuclear energy', 'space', 'supply chain', 'defense manufacturing']
USGS_MCS = 'https://pubs.usgs.gov/periodicals/mcs2026/mcs2026-%s.pdf'
USGS_PAGE = 'https://pubs.usgs.gov/publication/mcs2026'
USGS_MINERALS = [  # (file slug, card id, name, price row label, price unit)
    ('lithium', 'usgs-lithium', 'Lithium', r'battery-grade lithium carbonate', '$/t, battery-grade lithium carbonate'),
    ('cobalt', 'usgs-cobalt', 'Cobalt', r'U\.S\. spot, cathode', '$/lb, US spot cathode'),
    ('rare-earths', 'usgs-ree', 'Rare earths', r'Neodymium-praseodymium \(NdPr\) oxide', '$/kg, NdPr oxide'),
]
_last = [0.0]
# A primary-source document must name one of these to enter the feed (topic words like "security" or "energy" alone
# pull in food-stamp and payments rules).
RELEVANT_CORE = re.compile(r'(?i)critical[- ]mineral|critical material|rare earth|lithium|cobalt|nickel|graphite|gallium|germanium|antimony|helium|tungsten|uranium|'
                      r'seabed|mineral (?:lease|resources|security)|resources management|\bmining\b|\barctic|alaska outer continental|beaufort|chukchi|icebreaker|northern sea route|'
                      r'artificial intelligence|\bAI\b|semiconductor|advanced computing|export administration|entity list|export control|outbound investment|'
                      r'countries of concern|sanction|tariff|section 232|supply chain')


class _Relevant:
    """RELEVANT_CORE or any approved taxonomy group (vxcontent.TAXO_RX); same .search/.findall interface as a regex."""
    def search(self, text): return RELEVANT_CORE.search(text or '') or next((m for m in (re.search(rx, text or '', re.I) for rx in V.TAXO_RX.values()) if m), None)
    def findall(self, text): return RELEVANT_CORE.findall(text or '') + [x for rx in V.TAXO_RX.values() for x in re.findall(rx, text or '', re.I)]


RELEVANT = _Relevant()


def get(url, binary=False, timeout=25, body=None):
    wait = 1.0 - (time.time() - _last[0])
    if wait > 0: time.sleep(wait)
    hd = {'User-Agent': UA, 'Accept-Encoding': 'identity'}
    if body is not None: hd['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, headers=hd, data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    _last[0] = time.time()
    return data if binary else data.decode('utf-8', 'replace')


# ---------------------------------------------------------------- Federal Register
FR_FIELDS = ['title', 'type', 'abstract', 'document_number', 'html_url', 'publication_date', 'agencies', 'comments_close_on',
             'effective_on', 'docket_ids', 'dates', 'action', 'raw_text_url']
FR_QUERIES = [
    ('critical minerals', {'conditions[term]': '"critical minerals" | "critical material" | "rare earth"'}),
    ('export controls', {'conditions[agencies][]': 'industry-and-security-bureau'}),
    ('arctic', {'conditions[term]': 'Arctic | Alaska OCS | "polar icebreaker"'}),
    ('artificial intelligence', {'conditions[term]': '"artificial intelligence"', 'conditions[type][]': ['PRORULE', 'RULE']}),
    # Nov 10, 2026: one query family per approved taxonomy group, by issuing agency or document type (narrower than full-text terms)
    ('presidential documents', {'conditions[type][]': 'PRESDOCU'}),
    ('sanctions (OFAC)', {'conditions[agencies][]': 'foreign-assets-control-office'}),
    ('trade (USTR)', {'conditions[agencies][]': 'trade-representative-office-of-united-states'}),
    ('customs (CBP rules)', {'conditions[agencies][]': 'u-s-customs-and-border-protection', 'conditions[type][]': ['PRORULE', 'RULE']}),
    ('energy (FERC, NRC, DOE rules)', {'conditions[agencies][]': ['federal-energy-regulatory-commission', 'nuclear-regulatory-commission', 'energy-department'], 'conditions[type][]': ['PRORULE', 'RULE']}),
    ('space and satellites', {'conditions[term]': 'satellite | "commercial space" | "space launch" | reentry | "remote sensing"', 'conditions[type][]': ['PRORULE', 'RULE']}),
    ('cybersecurity', {'conditions[term]': 'cybersecurity | "cyber incident" | "sensitive personal data"', 'conditions[type][]': ['PRORULE', 'RULE']}),
    ('defense acquisition', {'conditions[agencies][]': ['defense-acquisition-regulations-system', 'defense-department'], 'conditions[type][]': ['PRORULE', 'RULE']}),
    ('semiconductors', {'conditions[term]': 'semiconductor | semiconductors | microelectronics'}),
    ('investment security', {'conditions[term]': '"outbound investment" | CFIUS | "investment security"'}),
    ('supply chains and maritime', {'conditions[term]': '"supply chain" | "deepwater port" | shipbuilding | maritime', 'conditions[type][]': ['PRORULE', 'RULE']}),
    ('data centres', {'conditions[term]': '"data center" | "data centers" | "AI infrastructure"'}),
]
FR_SKIP = re.compile(r'(?i)\bmeeting\b|sunshine act|privacy act of 1974|information collection|paperwork reduction|system of records|agency forms|charter renewal|advisory committee|'
                     r'medicare|medicaid|safety zone|drawbridge|instrument approach|airworthiness|antidumping|countervailing|less-than-fair-value|duty-free entry|'
                     r'performance review board|continuation of the national emergency|national \w+ (?:week|month|day)|, 20\d\d$|technical correction|'
                     r'foreign-trade zone|components thereof|scoping period|environmental (?:assessment|impact statement)|not to review|initial determination|termination of investigation')
FR_SKIP_ABSTRACT = re.compile(r'(?i)updates to the identifying information|publishing the names of one or more persons|notice of (?:the )?availability|confirming the effective date')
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
    if not abstract and doc.get('_lead'): abstract = doc['_lead']
    if FR_SKIP_ABSTRACT.search(abstract[:300]): return None  # list maintenance, not a decision  # presidential documents carry no abstract: first lines of the official text
    text = title + ' ' + abstract
    if not RELEVANT.search(title) and len(RELEVANT.findall(abstract)) < 2: return None
    tps = V.topics('', text, need={'arctic': 1, 'ai': 1, 'minerals': 1, 'geo': 1})
    tps = tps + [g for g in V.taxo_topics(title, abstract) if g not in tps]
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


def fr_lead(doc, words=110):
    """First paragraph(s) of a Federal Register document's official raw text (public domain), for documents without an abstract."""
    raw = None
    for wait in (0, 4):  # one polite retry: the text host sometimes refuses a request right after the API call
        time.sleep(wait)
        try: raw = get(doc['raw_text_url'], timeout=20); break
        except Exception as e: err = type(e).__name__
    if raw is None: print('Federal Register text failed:', doc.get('document_number'), err, file=sys.stderr); return ''
    t = re.sub(r'\[\[Page \d+\]\]|_{5,}', ' ', strip_tags(raw))[:8000]
    title = re.sub(r'\s+', ' ', doc.get('title') or '').strip()
    t = re.sub(r'\s+', ' ', t)
    k = t.rfind(title[:60]) if title else -1  # the official text starts after the document's own title line
    if k >= 0: t = t[k + len(title):]
    t = re.sub(r'^[\s.,;:-]*(?:By the President of the United States of America\s*)?(?:A Proclamation\s*)?', '', t)
    w = t.split()
    return ' '.join(w[:words]).rstrip(',;:') + ('...' if len(w) > words else '') if len(w) > 20 else ''


def fetch_fr(days, limit, per_topic_cap=3):
    docs, seen = [], set()
    same = set()
    for name, params in FR_QUERIES:
        try: res = json.loads(get(fr_url(params, days, per_page=40))).get('results') or []
        except Exception as e: print('Federal Register query failed:', name, type(e).__name__, file=sys.stderr); continue
        for d in res:
            if d.get('document_number') in seen: continue
            seen.add(d.get('document_number'))
            if not (d.get('abstract') or '').strip() and d.get('raw_text_url') and not FR_SKIP.search(d.get('title') or '') and RELEVANT.search(d.get('title') or ''):
                d['_lead'] = fr_lead(d)
            it = normalize_fr(d)
            if it:
                k = (it['published'][:10], it['summary'][:200])  # one agency text filed as several documents the same day
                if k in same: continue
                same.add(k); docs.append(it)
    # open comment periods and rules first, then newest
    today = datetime.date.today().isoformat()
    def score(i): return (any(x['date'] >= today and x['type'] != 'effective' for x in i['deadlines']), i['keyPoints'][0].startswith(('Proposed', 'Final')), i['published'])
    docs.sort(key=score, reverse=True)
    # newest first within each bucket, capped per topic group so one busy agency cannot fill the feed
    docs.sort(key=lambda i: (i['published'][:10], score(i)), reverse=True)
    picked, per_topic = [], {}
    for i in docs:
        key = next((t for t in i['topics'] if t in V.TAXO_RX), i['primary'])
        if per_topic.get(key, 0) >= per_topic_cap: continue
        per_topic[key] = per_topic.get(key, 0) + 1; picked.append(i)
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
    tps = tps + [x for x in V.taxo_topics(title, issues) if x not in tps]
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
        for url, _ in regs[:10]:
            try: it = parse_gazette_reg(get(url), date, url)
            except Exception as e: print('Gazette page failed:', url, type(e).__name__, file=sys.stderr); continue
            if it: out.append(it)
            if len(out) >= limit: return out
    return out


# ---------------------------------------------------------------- EUR-Lex (Official Journal, L series)
EU_EXTRA = re.compile(r'(?i)raw material|restrictive measures|dual-use|\bArctic\b|artificial intelligence|semiconductor|\bchips?\b|cyber|space programme|satellite|defence|'
                      r'energy (?:market|security|union)|electricity|nuclear|data act|digital infrastructure|data access|investment screening|foreign subsidies|economic security|'
                      r'customs|tariff|trade agreement|market access')
EU_SKIP = re.compile(r'(?i)corrigendum|berichtigung|rectificatif|on education|designation of origin|biocidal|statistical committee|nomenclature|fishery|anti-dumping|countervailing|subject to registration|animal|veterinary|third countries, territories|plant protection|maximum residue|wine|spirit drink|winter-sanding|winter-salting|re-suspension of particulates')
MONTHS = {m: i + 1 for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}


def rss_date(s):
    m = re.search(r'(\d{1,2}) (\w{3}) (\d{4})', s or '')
    return '%s-%02d-%02d' % (m.group(3), MONTHS[m.group(2)], int(m.group(1))) if m and m.group(2) in MONTHS else None


def parse_eurlex(rss_xml, limit=2):
    """Official Journal L-series RSS -> briefings for acts on minerals, sanctions, dual-use, AI or Canada."""
    out, seen = [], set()
    for it in re.findall(r'<item>(.*?)</item>', rss_xml, re.S):
        tm = re.search(r'<title>(.*?)</title>', it, re.S)
        if not tm: continue
        full = html.unescape(re.sub(r'\s+', ' ', tm.group(1))).strip()
        cm = re.match(r'(CELEX:[0-9A-Z()]+|OJ:L_\d+):\s*(.+)$', full)  # the feed switched new acts to OJ:L_<year><number> ids on Nov 10, 2026
        if not cm: continue
        ref, title = cm.group(1), cm.group(2)
        if not re.match(r'[A-Z]', title): continue  # untranslated entries
        celex = ref.split(':', 1)[1] if ref.startswith('CELEX:') else None
        if not celex:  # OJ:L_202602480 -> CELEX 32026D2480 / 32026R2480 / 32026L2480 from the act type in the title
            num = ref[5:]; kind = 'R' if re.search(r'\bRegulation\b', title[:80]) else 'L' if re.search(r'\bDirective\b', title[:80]) else 'D' if re.search(r'\bDecision\b', title[:80]) else None
            if not kind or not re.match(r'^(\d{4})0*(\d+)$', num): continue
            y, n = re.match(r'^(\d{4})0*(\d+)$', num).groups(); celex = '3%s%s%04d' % (y, kind, int(n))
        if EU_SKIP.search(title) or not (RELEVANT.search(title) or EU_EXTRA.search(title)): continue
        pub = rss_date((re.search(r'<pubDate>(.*?)</pubDate>', it) or [None, ''])[1])
        if not pub: continue
        key = title[-80:]  # a CFSP Decision and its twin Regulation share the same subject ending: keep one
        if key in seen: continue
        seen.add(key)
        url = 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=' + (ref if ref.startswith('OJ:') else 'CELEX:' + celex)
        act = re.match(r'^((?:(?:Council|Commission|European Parliament)[^0-9]*?)?(?:Decision|Regulation|Directive|Recommendation)(?: \((?:EU|CFSP|Euratom)\))?(?: No)? \d{4}/\d+)', title)
        act = act.group(1) if act else 'An EU act'
        subject = re.sub(r'^.*? of \d{1,2} \w+ \d{4} ', '', title)
        tps = V.topics('', title, need={'arctic': 1, 'ai': 1, 'minerals': 1, 'geo': 1})
        tps = tps + [g for g in V.taxo_topics(title) if g not in tps]
        prim = next((t for t in ['minerals', 'arctic', 'ai', 'geo'] if t in tps), tps[0])
        body = '\n\n'.join([
            title + '.',
            'Published in the Official Journal of the European Union, L series, on %s. CELEX number %s. Act type: %s.' % (V.fmt_day(pub), celex, act.split(' (')[0].split(' 20')[0]),
            'Why it matters: Publication in the Official Journal is what makes an EU act law. Read the act on EUR-Lex for its scope, the annexes it changes and the date it applies from.'])
        item = {
            'id': 'eu-' + celex.lower().replace('(', '').replace(')', ''), 'published': pub + 'T09:00:00Z', 'kicker': V.KICK[prim] + ' \u00B7 EU Official Journal',
            'title': V.clip(act + ': ' + subject[0].upper() + subject[1:] if subject else title, 110), 'topics': tps, 'primary': prim,
            'summary': V.clip(title, 260), 'body': body, 'stat': None, 'keyPoints': [act, 'Published ' + V.fmt_day(pub)],
            'sources': [{'publisher': 'EUR-Lex (Official Journal of the EU)', 'date': pub, 'title': title, 'url': url}],
            'image': None, 'readMinutes': 1, 'origin': 'EUR-Lex',
            'primarySource': {'name': 'EUR-Lex', 'kind': 'Official Journal of the European Union', 'terms': '\u00A9 European Union, https://eur-lex.europa.eu (reuse under Decision 2011/833/EU)'},
            'deadlines': [],
        }
        item['titleMarkup'] = item['title']
        item['soWhat'] = {'changed': 'The EU published %s in the Official Journal on %s, %s' % (act, V.fmt_day(pub), V.clip(subject, 160)),
                          'who': V.TOPIC_AUDIENCE[prim], 'watch': 'The date it applies from, set in the act\'s final article on EUR-Lex'}
        item['soWhat'] = V.so_what(item)
        out.append(item)
        if len(out) >= limit: break
    return out


# ---------------------------------------------------------------- Natural Resources Canada news
GC_NEWS_API = 'https://api.io.canada.ca/io-server/gc/news/en/v2?type=newsreleases&sort=publishedDate&orderBy=desc&pick=100&format=atom'
GC_SKIP = re.compile(r'(?i)highlights|to participate|to attend|to travel|appointment|appoints|new president|honours?|recipients|anniversary|concludes (?:visit|participation)|'
                     r'welcome|returns? (?:to canada|home)|contraband|lockdown|seizures?|fined|remembers|recogni[sz]es|national historic|statement from|affordab|homelessness|ceremony')


def parse_gcnews(atom_xml, limit=4, skip_urls=()):
    """Government of Canada news releases (all departments) -> briefings, only for titles that name an approved topic."""
    out = []
    for e in re.findall(r'<entry>(.*?)</entry>', atom_xml, re.S):
        g = lambda tag: html.unescape(re.sub(r'\s+', ' ', (re.search(r'<%s[^>]*>(.*?)</%s>' % (tag, tag), e, re.S) or [None, ''])[1])).strip()
        title, summ, dept = strip_tags(g('title')), strip_tags(g('summary')), strip_tags(g('name')) or 'Government of Canada'
        url = (re.search(r'<link href="(https://www\.canada\.ca/[^"]+)"', e) or [None, ''])[1]
        pub = g('updated')[:10]
        if not (title and url and re.match(r'\d{4}-\d{2}-\d{2}$', pub)) or url in skip_urls: continue
        if GC_SKIP.search(title) or not RELEVANT.search(title): continue  # the title itself must name the subject
        if len(summ) < 80: continue
        summ = re.sub(r'^Today, ', 'On %s, ' % V.fmt_day(pub), summ)
        ctext = re.sub(r'(?i)mine countermeasures?', 'countermeasures', title + ' ' + summ)  # naval mine clearance is not mining
        tps = V.topics('', ctext, need={'arctic': 1, 'ai': 2, 'minerals': 2, 'geo': 2})
        tps = tps + [x for x in V.taxo_topics(title, summ) if x not in tps]
        prim = next((t for t in ['minerals', 'arctic', 'ai', 'geo'] if t in tps), tps[0])
        money = re.search(r'(?:over |more than |up to )?\$[\d.,]+ (?:million|billion)', summ)
        body = '\n\n'.join([summ,
            '%s published this news release on %s. The text above is the release\'s lead paragraph; the full release is on canada.ca.' % (dept, V.fmt_day(pub)),
            'Why it matters: This is the Government of Canada\'s own announcement. Read the release for the measure, who it applies to and when it takes effect.'])
        slug = re.sub(r'[^a-z0-9]+', '-', url.rsplit('/', 1)[-1].replace('.html', ''))[:60]
        item = {
            'id': ('nrcan-' if 'natural-resources-canada' in url else 'gc-') + slug, 'published': pub + 'T15:00:00Z',
            'kicker': V.KICK[prim] + ' \u00B7 ' + dept, 'title': V.clip(title, 110), 'topics': tps, 'primary': prim,
            'summary': V.clip(summ, 260), 'body': body, 'stat': {'value': re.sub(r'^(?:over|more than|up to) ', '', money.group(0)), 'label': 'announced by %s (%s)' % (dept, V.fmt_day(pub))} if money else None,
            'keyPoints': [x for x in ['News release from ' + dept, (money.group(0) + ' announced') if money else None] if x],
            'sources': [{'publisher': dept, 'date': pub, 'title': title, 'url': url}],
            'image': None, 'readMinutes': 1, 'origin': 'Government of Canada',
            'primarySource': {'name': dept, 'kind': 'Government of Canada news release', 'terms': 'Lead paragraph with attribution and link (canada.ca terms)'},
            'deadlines': V.text_deadlines(summ, pub, url),
        }
        item['titleMarkup'] = item['title']
        item['soWhat'] = {'changed': V.clip(V.sentences(summ)[0] if V.sentences(summ) else title, 220), 'who': V.TOPIC_AUDIENCE[prim],
                          'watch': 'Follow-on regulations, orders or funding details from ' + dept}
        item['soWhat'] = V.so_what(item)
        out.append(item)
        if len(out) >= limit: break
    return out


def fetch_gcnews(limit, skip_urls=()):
    try: return parse_gcnews(get(GC_NEWS_API, timeout=40), limit, skip_urls)
    except Exception as e: print('Government of Canada news failed:', type(e).__name__, file=sys.stderr); return []


def parse_nrcan(atom_xml, limit=2):
    out = []
    for e in re.findall(r'<entry>(.*?)</entry>', atom_xml, re.S):
        g = lambda tag: html.unescape(re.sub(r'\s+', ' ', (re.search(r'<%s[^>]*>(.*?)</%s>' % (tag, tag), e, re.S) or [None, ''])[1])).strip()
        title, summ = strip_tags(g('title')), strip_tags(g('summary'))
        url = (re.search(r'<link href="(https://www\.canada\.ca/[^"]+)"', e) or [None, ''])[1]
        pub = g('updated')[:10]
        if not (title and url and re.match(r'\d{4}-\d{2}-\d{2}$', pub)): continue
        if not RELEVANT.search(title + ' ' + summ): continue
        if re.match(r'(?i)minister \w+ (?:promotes|tours|highlights|celebrates|meets)', title): continue  # visits, not decisions
        summ = re.sub(r'^Today, ', 'On %s, ' % V.fmt_day(pub), summ)
        tps = V.topics('', title + ' ' + summ, need={'arctic': 1, 'ai': 1, 'minerals': 1, 'geo': 1})
        tps = tps + [x for x in V.taxo_topics(title, summ) if x not in tps]
        prim = next((t for t in ['minerals', 'arctic', 'ai', 'geo'] if t in tps), tps[0])
        money = re.search(r'(?:over |more than |up to )?\$[\d.,]+ (?:million|billion)', summ)
        body = '\n\n'.join([summ,
            'Natural Resources Canada published this news release on %s. The text above is the release\'s lead paragraph; the full release is on canada.ca.' % V.fmt_day(pub),
            'Why it matters: This is the federal department responsible for mining, energy and the critical minerals strategy. Read the release for the project, the program and the conditions attached to the money.'])
        item = {
            'id': 'nrcan-' + re.sub(r'[^a-z0-9]+', '-', url.rsplit('/', 1)[-1].replace('.html', ''))[:60], 'published': pub + 'T15:00:00Z',
            'kicker': V.KICK[prim] + ' \u00B7 NRCan', 'title': V.clip(title, 110), 'topics': tps, 'primary': prim,
            'summary': V.clip(summ, 260), 'body': body, 'stat': {'value': re.sub(r'^(?:over|more than|up to) ', '', money.group(0)), 'label': 'federal investment announced by Natural Resources Canada (%s)' % V.fmt_day(pub)} if money else None,
            'keyPoints': [x for x in ['News release from Natural Resources Canada', (money.group(0) + ' announced') if money else None] if x],
            'sources': [{'publisher': 'Natural Resources Canada', 'date': pub, 'title': title, 'url': url}],
            'image': None, 'readMinutes': 1, 'origin': 'Natural Resources Canada',
            'primarySource': {'name': 'NRCan', 'kind': 'Government of Canada news release', 'terms': 'Lead paragraph with attribution and link (canada.ca terms)'},
            'deadlines': V.text_deadlines(summ, pub, url),
        }
        item['titleMarkup'] = item['title']
        item['soWhat'] = {'changed': V.clip(V.sentences(summ)[0] if V.sentences(summ) else title, 220), 'who': V.TOPIC_AUDIENCE[prim],
                          'watch': 'Project milestones and any follow-on funding announced by NRCan'}
        item['soWhat'] = V.so_what(item)
        out.append(item)
        if len(out) >= limit: break
    return out


# ---------------------------------------------------------------- Grants.gov funding calls
def gg_date(s):
    m = re.match(r'(\d{2})/(\d{2})/(\d{4})$', s or '')
    return '%s-%s-%s' % (m.group(3), m.group(1), m.group(2)) if m else None


def grants_candidates(hits, today=None, max_open_days=200):
    """search2 hits -> open calls on our topics that close in the future and opened recently."""
    today = today or datetime.date.today()
    out = []
    for h in hits:
        close, opened = gg_date(h.get('closeDate')), gg_date(h.get('openDate'))
        if not close or not opened or close <= today.isoformat() or close > (today + datetime.timedelta(days=400)).isoformat(): continue
        if (today - datetime.date.fromisoformat(opened)).days > max_open_days: continue
        if not (RELEVANT.search(h.get('title') or '')): continue
        if (h.get('oppStatus') or 'posted') != 'posted': continue
        out.append(dict(h, _close=close, _open=opened))
    return out


def normalize_grant(h, opp):
    syn = (opp or {}).get('synopsis') or {}
    title = re.sub(r'\s+', ' ', h.get('title') or opp.get('opportunityTitle') or '').strip().rstrip(':;,. ')
    # synopsis.agencyName sometimes holds the grantor contact's name ("Grantor Jane Doe"): never use it when it does
    sa = (syn.get('agencyName') or '').strip()
    if re.search(r'(?i)grantor', sa) or (syn.get('agencyContactName') and sa.split()[-1:] == (syn.get('agencyContactName') or '').split()[-1:]): sa = ''
    agency = (((opp or {}).get('agencyDetails') or {}).get('agencyName') or h.get('agency') or sa or 'A US federal agency').strip()
    top = ((opp or {}).get('topAgencyDetails') or {}).get('agencyName') or ''
    desc = strip_tags(syn.get('synopsisDesc') or '')
    desc = re.sub(r'(?i)\S+@\S+|\(?\d{3}\)?[ .-]?\d{3}[ .-]\d{4}', '', desc)  # never copy contact details
    sents = [x for x in V.sentences(desc) if not re.search(r'(?i)to obtain a copy|click|contact|e-?mail|phone', x)][:3]
    num, close, opened = h.get('number') or '', h['_close'], h['_open']
    url = 'https://www.grants.gov/search-results-detail/%s' % h['id']
    money = [x for x in [('Estimated total funding: $' + syn['estimatedFundingFormatted']) if syn.get('estimatedFundingFormatted') and syn.get('estimatedFunding') not in ('0', '') else None,
                         ('Award ceiling: $' + syn['awardCeilingFormatted']) if syn.get('awardCeilingFormatted') and syn.get('awardCeiling') not in ('0', '') else None,
                         ('Expected awards: ' + syn['numberOfAwards']) if syn.get('numberOfAwards') not in (None, '', '0') else None] if x]
    tps = V.topics('', title + ' ' + desc, need={'arctic': 1, 'ai': 1, 'minerals': 1, 'geo': 1})
    tps = tps + [x for x in V.taxo_topics(title, desc) if x not in tps]
    prim = next((t for t in ['minerals', 'arctic', 'ai', 'geo'] if t in tps), tps[0])
    body = '\n\n'.join([x for x in [
        '%s%s posted funding opportunity %s, "%s", on Grants.gov on %s. Applications close %s.' % (agency, (' (' + top + ')') if top and top not in agency else '', num, title, V.fmt_day(opened), V.fmt_day(close)),
        ' '.join(sents),
        ('. '.join(money) + '.') if money else '',
        'Why it matters: Federal funding calls show where Washington is paying for research and capacity. Check the full notice of funding opportunity for eligibility, cost-share rules and how to apply.'] if x])
    dl = [{'type': 'funding', 'label': V.DEADLINE_LABEL['funding'], 'date': close, 'url': url}]
    item = {
        'id': 'gg-' + str(h['id']), 'published': opened + 'T12:00:00Z', 'kicker': V.KICK[prim] + ' \u00B7 Grants.gov', 'title': V.clip('Funding call: ' + title, 110),
        'topics': tps, 'primary': prim, 'summary': V.clip('%s is taking applications until %s for %s.' % (agency, V.fmt_day(close), title), 260), 'body': body,
        'stat': {'value': '$' + syn['estimatedFundingFormatted'], 'label': 'estimated total funding, applications due %s' % V.fmt_day(close)} if syn.get('estimatedFundingFormatted') and syn.get('estimatedFunding') not in ('0', '') else None,
        'keyPoints': [x for x in ['Funding call ' + num + ' from ' + agency, 'Applications due ' + V.fmt_day(close)] + money[:1] if x],
        'sources': [{'publisher': 'Grants.gov', 'date': opened, 'title': title, 'url': url}],
        'image': None, 'readMinutes': 1, 'origin': 'Grants.gov',
        'primarySource': {'name': 'Grants.gov', 'kind': 'US federal funding opportunity', 'terms': 'Public US government data (no key)'},
        'deadlines': dl,
    }
    item['titleMarkup'] = item['title']
    elig = re.sub(r'\s+', ' ', syn.get('applicantEligibilityDesc') or '').strip()
    item['soWhat'] = {'changed': '%s opened funding call %s, %s' % (agency, num, title),
                      'who': V.clip(elig, 160) if 20 < len(elig) < 300 and not re.search(r'(?i)see section', elig) else 'Researchers, companies and institutions eligible for US federal awards',
                      'watch': 'Applications due %s on Grants.gov' % V.fmt_day(close)}
    item['soWhat'] = V.so_what(item)
    return item


def fetch_grants(limit=3):
    cands, seen = [], set()
    for q in GRANTS_QUERIES:
        try: hits = json.loads(get(GRANTS_SEARCH, body={'keyword': q, 'oppStatuses': 'posted', 'rows': 25})).get('data', {}).get('oppHits') or []
        except Exception as e: print('Grants.gov search failed:', q, type(e).__name__, file=sys.stderr); continue
        for h in grants_candidates(hits):
            if h['id'] not in seen: seen.add(h['id']); cands.append(h)
    cands.sort(key=lambda h: h['_close'])
    out = []
    for h in cands[:limit]:
        try: opp = json.loads(get(GRANTS_FETCH, body={'opportunityId': int(h['id'])})).get('data') or {}
        except Exception as e: print('Grants.gov fetch failed:', h['id'], type(e).__name__, file=sys.stderr); opp = {}
        out.append(normalize_grant(h, opp))
    return out


# ---------------------------------------------------------------- USGS Mineral Commodity Summaries
NUM = r'(?:[\d,]+(?:\.\d+)?|W|NA|\u2014|--)'


def _nums(tokens):
    vals = []
    for t in tokens:
        if re.fullmatch(r'\d{1,2}', t): continue  # footnote markers
        if re.fullmatch(r'[\d,]+(?:\.\d+)?', t): vals.append(float(t.replace(',', '')))
        elif t in ('W', 'NA', '\u2014', '--', '>'): vals.append(None)
    return vals


def parse_mcs(text, name, price_rx):
    """pdftotext -layout output of one MCS chapter -> production table and price series."""
    lines = text.split('\n')
    start = next((k for k, l in enumerate(lines) if 'Mine production' in l), None)
    end = next((k for k, l in enumerate(lines) if start is not None and k > start and l.strip().startswith('World Resources')), None)
    if start is None or end is None: return None
    rows, cur = [], None
    for l in lines[start + 2:end]:
        m = re.match(r'^\s*([A-Z][A-Za-z .,()\u2019\'-]+?)(?:\s{2,}|\s*$)(.*)$', l)
        if m and re.search(r'[a-z]', m.group(1)):
            cur = [m.group(1).strip(), []]; rows.append(cur); rest = m.group(2)
        else: rest = l
        if cur is not None: cur[1] += re.findall(r'>?[\d,]+(?:\.\d+)?|\bW\b|\bNA\b|\u2014', rest)
    table = {}
    for nm, toks in rows:
        v = _nums([t.lstrip('>') for t in toks])
        if len(v) >= 2: table[re.sub(r'\s*\d+$', '', nm)] = v[:3]
    world = next((v for k, v in table.items() if k.lower().startswith('world total')), None)
    if not world or not world[1]: return None
    countries = {k: v for k, v in table.items() if not re.match(r'(?i)world|other|united states$', k) and v[1]}
    if 'United States' in table and table['United States'][1]: countries['United States'] = table['United States']
    top = max(countries.items(), key=lambda kv: kv[1][1]) if countries else None
    price = None
    for k, l in enumerate(lines):
        if re.search(price_rx, l):
            vals = re.findall(r'(?<![\w.,])\d[\d,]*(?:\.\d+)?(?![\w.%])', l.split(re.search(price_rx, l).group(0))[-1])
            vals = [float(x.replace(',', '')) for x in vals if not re.fullmatch(r'\d', x)][-5:]
            if len(vals) == 5: price = vals
            break
    return {'world2024': world[0], 'world2025': world[1], 'top': (top[0], top[1][1]) if top else None, 'price': price}


def usgs_card(slug, cid, name, parsed, price_unit):
    if not parsed: return None
    w = parsed['world2025']; top = parsed['top']
    share = ('%s %d%%' % (top[0], round(100 * top[1] / w))) if top else ''
    ch = '%+.0f%% vs 2024' % ((w / parsed['world2024'] - 1) * 100) if parsed['world2024'] else ''
    return {'id': cid, 'kind': 'level', 'title': name + ': world mine production', 'value': '{:,.0f} t'.format(w), 'unit': {'usgs-lithium': 'lithium content', 'usgs-cobalt': 'cobalt content', 'usgs-ree': 'rare-earth oxide'}.get(cid, '') + ', 2025 estimate' + (' (excludes US)' if cid == 'usgs-lithium' else ''),
            'change': '; '.join(x for x in [ch, ('Top producer: ' + share) if share else ''] if x),
            'series': parsed['price'] or [], 'seriesLabel': ('Price, ' + price_unit + ', 2021\u20132025') if parsed['price'] else '',
            'asOf': '2026-01-30', 'asOfLabel': 'USGS MCS 2026 (Jan 2026)', 'source': 'USGS Mineral Commodity Summaries 2026',
            'license': 'Public domain (US government work)', 'url': USGS_MCS % slug}


def fetch_usgs():
    import subprocess, tempfile
    cards = []
    for slug, cid, name, rx, unit in USGS_MINERALS:
        try:
            with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
                f.write(get(USGS_MCS % slug, binary=True, timeout=40)); f.flush()
                txt = subprocess.run(['pdftotext', '-layout', f.name, '-'], capture_output=True, text=True, timeout=60).stdout
            c = usgs_card(slug, cid, name, parse_mcs(txt, name, rx), unit)
            if c: cards.append(c)
        except Exception as e: print('USGS failed:', slug, type(e).__name__, file=sys.stderr)
    return cards


def fetch_eurlex(limit):
    try: return parse_eurlex(get(EURLEX_RSS), limit)
    except Exception as e: print('EUR-Lex failed:', type(e).__name__, file=sys.stderr); return []


def fetch_nrcan(limit):
    try: return parse_nrcan(get(NRCAN_API), limit)
    except Exception as e: print('NRCan failed:', type(e).__name__, file=sys.stderr); return []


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
    # weekly buckets (7-day windows ending today), last 52 weeks; real counts, zeros are real zero weeks
    wk = [0] * 52; el = [0] * 52
    for r in results:
        try: dd = (today - datetime.date.fromisoformat((r.get('publication_date') or '')[:10])).days
        except ValueError: continue
        if 0 <= dd < 364:
            wk[51 - dd // 7] += 1
            if 'entity list' in (r.get('title') or '').lower(): el[51 - dd // 7] += 1
    return {'id': 'bis-rules', 'kind': 'count', 'title': 'US export-control rules (BIS)', 'value': str(ytd), 'unit': 'final rules in %d so far' % today.year,
            'change': '%d in the last 12 months' % sum(counts.values()), 'series': [counts[k] for k in months], 'seriesLabel': 'Final rules per month, last 12 months', 'weekly': wk, 'weeklyEntityList': el, 'weeklyLabel': 'Final rules per week, last 52 weeks',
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
    ser90 = [[d.isoformat(), round(v, 3)] for d, v in rows if (last_d - d).days < 90]
    return {'id': 'nsidc-ice', 'kind': 'level', 'title': 'Arctic sea-ice extent', 'value': '%.2fM km\u00B2' % last_v, 'unit': 'daily extent',
            'change': ('%+.2fM km\u00B2 vs the 1981\u20132010 average for the date' % (last_v - avg)) if avg else '', 'series': [round(v, 3) for v in ser],
            'seriesLabel': 'Daily, last 30 days', 'daily90': ser90, 'daily90Label': 'Daily, last 90 days (gaps are missing NSIDC days, not filled)', 'asOf': last_d.isoformat(), 'asOfLabel': V.fmt_day(last_d.isoformat()),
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
    u = fetch_usgs(); cards += u; status['usgs'] = 'ok (%d)' % len(u) if u else 'failed'
    return cards, status


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=35)
    ap.add_argument('--fr-limit', type=int, default=20)
    ap.add_argument('--fr-per-topic', type=int, default=3)
    ap.add_argument('--gazette-issues', type=int, default=4)
    ap.add_argument('--gazette-limit', type=int, default=3)
    ap.add_argument('--eurlex-limit', type=int, default=6)
    ap.add_argument('--nrcan-limit', type=int, default=2)
    ap.add_argument('--gcnews-limit', type=int, default=10)
    ap.add_argument('--grants-limit', type=int, default=4)
    a = ap.parse_args()
    fr = fetch_fr(a.days, a.fr_limit, a.fr_per_topic)
    cg = fetch_gazette(a.gazette_issues, a.gazette_limit)
    eu = fetch_eurlex(a.eurlex_limit)
    nr = fetch_nrcan(a.nrcan_limit)
    nr += fetch_gcnews(a.gcnews_limit, skip_urls={s['url'] for i in nr for s in i['sources']})
    gg = fetch_grants(a.grants_limit)
    cards, st = fetch_cards()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    json.dump({'fetched': now, 'sources': {'federal_register': len(fr), 'canada_gazette': len(cg), 'eur_lex': len(eu), 'canada_news (NRCan + all departments)': len(nr), 'grants_gov': len(gg)}, 'items': fr + cg + eu + nr + gg},
              open(os.path.join(ROOT, 'content', 'primary_items.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({'fetched': now, 'status': st, 'cards': cards}, open(os.path.join(ROOT, 'content', 'datacards.json'), 'w'), ensure_ascii=False, indent=1)
    print('Federal Register:', len(fr), '| Canada Gazette:', len(cg), '| EUR-Lex:', len(eu), '| Canada news:', len(nr), '| Grants.gov:', len(gg), '| data cards:', [c['id'] for c in cards], st)
    for i in fr + cg + eu + nr + gg: print(' ', i['published'][:10], i['id'], i['title'][:70], [d['label'] + ' ' + d['date'] for d in i['deadlines']])
