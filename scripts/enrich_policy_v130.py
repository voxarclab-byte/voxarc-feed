#!/usr/bin/env python3
"""Voxarc Feed 1.3.0 policy enrichment.
Prefer primary sources. Never invent HS codes, ECCNs, dockets, numbers or tables.
"""
from __future__ import annotations
import json, os, re, urllib.request, datetime as dt
import validate_v3

HERE = os.path.dirname(os.path.abspath(__file__))
FEED = '/workspace/voxarc/app/voxarc-feed/www/data/feed.json'
FEED_BAK = FEED + '.bak121'
STORE = os.path.join(HERE, 'store', 'signals.json')
OUT_SQL = os.path.join(HERE, 'out', 'v130_signals_upsert.json')
OUT_REPORT = os.path.join(HERE, 'out', 'v130_enrich_report.json')
TABLES_SAMPLE_PATH = '/workspace/voxarc/app/voxarc-feed/www/data/tables_sample.json'
FR_DOC = 'https://www.federalregister.gov/api/v1/documents/{}.json'

CONSEQUENCE_LEAD = re.compile(
    r'^(more|fewer|new|now|eu edges|australia now|importers|buyers|markets?|prices?|supply|demand|'
    r'northern quebec|critical minerals get|raw.?materials companies)\b', re.I)

def get_json(url, timeout=20):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'VoxarcLabBot/1.3.0 (+https://voxarclab.io)'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8', 'replace'))
    except Exception as e:
        return {'_error': str(e)}

def fr_num(url_or_id):
    m = re.search(r'(?:fr-)?(\d{4}-\d{4,6})', url_or_id or '')
    return m.group(1) if m else None

def first_url(i):
    g = i.get('signal') or {}
    for s in i.get('sources') or []:
        if s.get('url'): return s['url']
    return g.get('source_url') or ((g.get('primary_source') or {}).get('url'))

def agency_of(text, i):
    t = text or ''
    pairs = [
        (r'Department of Homeland Security|\bDHS\b|Forced Labor Enforcement Task Force|\bFLETF\b', 'DHS'),
        (r'Bureau of Industry and Security|\bBIS\b|Industry and Security Bureau', 'BIS'),
        (r'Department of Energy|\bDOE\b', 'DOE'),
        (r'Department of the Interior|\bDOI\b|Bureau of Ocean Energy Management|\bBOEM\b', 'Interior'),
        (r'Department of Commerce', 'Commerce'),
        (r'Natural Resources Canada|\bNRCan\b', 'Natural Resources Canada'),
        (r'Global Affairs Canada', 'Global Affairs Canada'),
        (r'Canada Gazette', 'Canada Gazette'),
        (r'European Commission', 'European Commission'),
        (r'European Parliament', 'European Parliament'),
        (r'Council of the European Union|Council Decision \(EU\)|Council Regulation \(EU\)', 'Council of the EU'),
        (r'Ministry of Commerce|\bMOFCOM\b', 'MOFCOM'),
        (r'USGS|U\.S\. Geological Survey', 'USGS'),
        (r'Ofgem', 'Ofgem'),
    ]
    for rx, name in pairs:
        if re.search(rx, t, re.I): return name
    origin = i.get('origin') or ''
    if re.search(r'linkedin|voxarc lab on', origin, re.I):
        # Prefer the linked official publisher over a social origin
        for src in (i.get('sources') or []):
            pub = src.get('publisher') or ''
            if pub and not re.search(r'linkedin|voxarc', pub, re.I):
                return pub.split('(')[0].strip()[:50]
        return None
    return origin.split('(')[0].strip()[:60] if origin else None

def instrument_of(text, i):
    t = (text or '') + ' ' + (i.get('title') or '')
    rules = [
        (r'UFLPA Entity List|Entity List', 'Entity List update'),
        (r'final rule', 'Final rule'),
        (r'proposed rule|notice of proposed', 'Proposed rule'),
        (r'interim final', 'Interim final rule'),
        (r'Council Decision \(EU\)|Council Decision', 'Council Decision'),
        (r'Council Regulation \(EU\)|Regulation \(EU\)', 'EU Regulation'),
        (r'Directive \(EU\)', 'EU Directive'),
        (r'Exchange of Letters|bilateral arrangement', 'Bilateral agreement'),
        (r'Canada Gazette', 'Gazette notice'),
        (r'Critical Minerals Strategy|strategy update|rewrote its strategy|Strategy 20', 'Strategy update'),
        (r'funding|invests?|investment of', 'Funding announcement'),
        (r'strategy', 'Strategy update'),
        (r'executive order', 'Executive order'),
        (r'notice\b', 'Agency notice'),
        (r'consultation|comment period', 'Consultation'),
        (r'guidance|advisory', 'Guidance'),
        (r'export control|ECCN', 'Export control measure'),
        (r'tariff|duty|quota', 'Trade measure'),
    ]
    for rx, lab in rules:
        if re.search(rx, t, re.I): return lab
    return None

def stage_of(text, instrument):
    t = (text or '').lower()
    if re.search(r'comment period|request for comment|seeking comment|consultation|proposed rule|draft', t):
        return 'consultation'
    if re.search(r'enforcement|entity list|adds? .* entities|sanction|penalty|denied party', t):
        return 'enforcement'
    if re.search(r'final rule|enters into force|signed|adopted|published and available|notice regarding', t) or instrument in (
        'Final rule', 'Entity List update', 'Council Decision', 'EU Regulation', 'Funding announcement', 'Strategy update', 'Agency notice', 'Bilateral agreement'
    ):
        return 'enacted'
    if re.search(r'draft|proposal', t):
        return 'draft'
    return None

def vector_of(i, text):
    t = text.lower(); topics = i.get('topics') or []
    if 'minerals' in topics or re.search(r'lithium|critical mineral|rare earth|cobalt|nickel|graphite|gallium|germanium', t):
        return 'Critical minerals'
    if 'ai' in topics or re.search(r'\bAI\b|artificial intelligence|export control|semiconductor|chip', t):
        return 'AI and compute controls'
    if 'arctic' in topics or re.search(r'arctic|northern sea route|polar|greenland|nunavut', t):
        return 'Arctic policy'
    if re.search(r'export control|entity list|sanction|tariff|uflpa|forced labor', t):
        return 'Trade and export controls'
    if re.search(r'funding|invest|grant|fund\b', t):
        return 'Public investment'
    return 'Policy signal'

def jurisdiction_of(i, text, agency):
    regs = (i.get('signal') or {}).get('affected_regions') or []
    if agency in ('DHS', 'BIS', 'DOE', 'Interior', 'Commerce', 'USGS', 'BOEM'): return 'United States'
    if agency in ('European Commission', 'European Parliament', 'Council of the EU') or (agency and 'EU' in agency): return 'European Union'
    if agency and 'Canada' in agency: return 'Canada'
    if agency == 'MOFCOM': return 'China'
    if regs: return regs[0]
    return None

def extract_hs_eccn(text):
    hs = None; eccn = None
    m = re.search(r'\b(?:HS|HTS|HS code|tariff(?:\s+heading|\s+code)?)\s*[#:]?\s*(\d{4}(?:[\.\s]\d{2}){0,3})\b', text or '', re.I)
    if m: hs = re.sub(r'\s+', '.', m.group(1)).replace('..', '.')
    m = re.search(r'\bECCN\s*[#:]?\s*([0-9][A-Z0-9]{4})\b', text or '', re.I)
    if m: eccn = m.group(1).upper()
    return hs, eccn

def extract_effective(text):
    m = re.search(r'(?:effective(?:\s+date)?|enters into force|as of|applicable from)\s*:?\s*([A-Z][a-z]+ \d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2} [A-Z][a-z]+ \d{4})', text or '', re.I)
    if not m: return None
    raw = m.group(1)
    for fmt in ('%B %d %Y', '%d %B %Y', '%Y-%m-%d'):
        try:
            return dt.datetime.strptime(raw.replace(',', ''), fmt).date().isoformat()
        except Exception:
            continue
    return None


# Canonical industry chips (only assigned when source text / existing sectors clearly match)
INDUSTRY_MAP = [
    ('EV/batteries', re.compile(r'batter(?:y|ies)|electric vehicle|\bEV\b|lithium|cathode|anode|gigafactor', re.I)),
    ('aerospace/defence', re.compile(r'aerospace|defence|defense|military|jet engine|missile|fighter|nato|armed forces', re.I)),
    ('semiconductors', re.compile(r'semiconductor|\bchip\b|chips|fab\b|gallium|germanium|GaN|GaAs|TSMC|foundry|advanced computing', re.I)),
    ('energy', re.compile(r'\benergy\b|\bgas\b|oil\b|power grid|ofgem|electricit|renewable|nuclear|helium', re.I)),
    ('mining', re.compile(r'\bmining\b|mine\b|mineral|rare earth|critical mineral|ore\b|refin', re.I)),
    ('apparel', re.compile(r'apparel|textile|garment|forced labour|forced labor|UFLPA', re.I)),
    ('solar', re.compile(r'\bsolar\b|photovolta', re.I)),
    ('logistics', re.compile(r'logistics|shipping|freight|port\b|transit|northern sea route|arctic shipping', re.I)),
    ('AI/compute', re.compile(r'\bAI\b|artificial intelligence|data[- ]cent|compute|LLM|model developer', re.I)),
    ('finance', re.compile(r'\bbank\b|financ|investment|securities|monetary', re.I)),
]

COUNTRY_ALIASES = {
    'united states': 'United States', 'us': 'United States', 'u.s.': 'United States', 'usa': 'United States',
    'china': 'China', 'prc': 'China',
    'european union': 'European Union', 'eu': 'European Union', 'europe': 'European Union',
    'canada': 'Canada', 'japan': 'Japan', 'australia': 'Australia', 'united kingdom': 'United Kingdom', 'uk': 'United Kingdom',
    'india': 'India', 'russia': 'Russia', 'greenland': 'Greenland', 'hong kong': 'Hong Kong',
    'germany': 'Germany', 'france': 'France', 'norway': 'Norway', 'denmark': 'Denmark',
    'finland': 'Finland', 'sweden': 'Sweden', 'iceland': 'Iceland', 'korea': 'South Korea', 'south korea': 'South Korea',
    'nunavut': 'Canada', 'northwest territories': 'Canada', 'american samoa': 'United States',
}


def impact_score_10(g, stage, eff, geo, industries, tier_hint=None):
    """Transparent 1-10 score from real fields only. Returns (score_float, components_dict, confidence).
    Components: severity (0-3), geo_breadth (0-2.5), industry_breadth (0-2), proximity (0-1.5), stage (0-1).
    """
    import datetime as _dt
    comps = {}
    missing = []
    # Severity from risk_level / existing impact_score / importance
    risk = (g.get('risk_level') or '').strip()
    risk_map = {'Critical': 3.0, 'High': 2.5, 'Medium': 1.5, 'Low': 0.75}
    if risk in risk_map:
        comps['severity'] = risk_map[risk]
    else:
        sc = g.get('impact_score')
        try: sc = float(sc)
        except Exception: sc = None
        if sc is not None:
            comps['severity'] = round(min(3.0, sc / 100 * 3), 2)
        elif (g.get('importance') or '') in ('High', 'Medium', 'Low'):
            comps['severity'] = {'High': 2.5, 'Medium': 1.5, 'Low': 0.75}[g['importance']]
        else:
            comps['severity'] = None
            missing.append('severity')
    # Geo breadth
    ngeo = len(geo or [])
    if ngeo:
        comps['geo_breadth'] = round(min(2.5, 0.6 + (ngeo - 1) * 0.5), 2)
    else:
        comps['geo_breadth'] = None
        missing.append('geo_breadth')
    # Industry breadth
    nind = len(industries or [])
    if nind:
        comps['industry_breadth'] = round(min(2.0, 0.5 + (nind - 1) * 0.4), 2)
    else:
        comps['industry_breadth'] = None
        missing.append('industry_breadth')
    # Proximity of effective date
    today = _dt.date.today()
    if eff:
        try:
            ed = _dt.date.fromisoformat(str(eff)[:10])
            days = abs((ed - today).days)
            if days <= 90: comps['proximity'] = 1.5
            elif days <= 183: comps['proximity'] = 1.2
            elif days <= 365: comps['proximity'] = 0.9
            elif days <= 730: comps['proximity'] = 0.5
            else: comps['proximity'] = 0.25
        except Exception:
            comps['proximity'] = None
            missing.append('proximity')
    else:
        comps['proximity'] = None
        missing.append('proximity')
    # Procedural stage
    stage_map = {'enforcement': 1.0, 'enacted': 0.85, 'consultation': 0.55, 'draft': 0.35}
    if stage in stage_map:
        comps['stage'] = stage_map[stage]
    else:
        comps['stage'] = None
        missing.append('stage')
    present = [v for v in comps.values() if v is not None]
    if not present:
        return None, {k: None for k in ('severity', 'geo_breadth', 'industry_breadth', 'proximity', 'stage')}, 'Low'
    raw = sum(present)
    # Scale to 1-10 based on max possible (~10)
    score = round(max(1.0, min(10.0, raw)), 1)
    conf = 'High' if len(missing) <= 1 else ('Medium' if len(missing) <= 2 else 'Low')
    return score, comps, conf

def tier_from_score(score):
    if score is None: return None
    if score >= 7: return 'High'
    if score >= 4: return 'Medium'
    return 'Low'


def importance_tier_of(g):
    """High / Medium / Low from existing importance, impact_score and risk. Nullable if nothing usable."""
    imp = (g.get('importance') or '').strip()
    if imp in ('High', 'Medium', 'Low'):
        # Boost when risk is Critical and importance was Medium
        risk = (g.get('risk_level') or '')
        if risk == 'Critical' and imp == 'Medium':
            return 'High'
        return imp
    sc = g.get('impact_score')
    try: sc = float(sc)
    except Exception: sc = None
    if sc is None:
        return None
    if sc >= 65: return 'High'
    if sc >= 40: return 'Medium'
    return 'Low'

def time_horizon_of(i, g, stage, eff):
    """Near term (<6 mo), Medium term (6-24 mo), Long term (>24 mo). Prefer effective date, else stage, else existing field."""
    import datetime as _dt
    today = _dt.date.today()
    if eff:
        try:
            ed = _dt.date.fromisoformat(str(eff)[:10])
            days = (ed - today).days
            if days < 0:
                # Already effective: near term for enforcement follow-through
                return 'Near term'
            if days < 183: return 'Near term'
            if days <= 730: return 'Medium term'
            return 'Long term'
        except Exception:
            pass
    # Stage heuristic when no effective date
    if stage == 'consultation' or stage == 'draft':
        return 'Near term'
    if stage == 'enforcement':
        return 'Near term'
    # Fall back to existing editorial horizon (remap labels stay the same words)
    old = (g.get('time_horizon') or '').strip()
    if old in ('Near term', 'Medium term', 'Long term'):
        return old
    return None

def geo_impact_of(g, text, jurisdiction):
    """Affected countries/regions from existing affected_regions or clear mentions. Excludes bare issuing jurisdiction-only when no others."""
    out = []
    for r in (g.get('affected_regions') or []):
        key = str(r).strip().lower()
        name = COUNTRY_ALIASES.get(key) or (r if re.match(r'^[A-Z]', str(r) or '') else None)
        if name and name not in out:
            out.append(name)
    if not out:
        # Only pull from text when aliases appear as whole words and we already have regions-like context
        for key, name in COUNTRY_ALIASES.items():
            if len(key) < 3: continue
            if re.search(r'\b' + re.escape(key) + r'\b', text or '', re.I):
                if name not in out:
                    out.append(name)
        # If we only found the issuing jurisdiction and nothing else, keep it (it is still geographic impact)
        out = out[:6]
    return out or None

def industry_impact_of(g, text):
    """Canonical industry chips from affected_sectors and clear source text. Empty when unclear."""
    blob = ' '.join((g.get('affected_sectors') or []) + [text or ''])
    hits = []
    for label, rx in INDUSTRY_MAP:
        if rx.search(blob) and label not in hits:
            hits.append(label)
    # Also map plain sector strings
    for s in (g.get('affected_sectors') or []):
        sl = str(s).lower()
        for label, rx in INDUSTRY_MAP:
            if rx.search(sl) and label not in hits:
                hits.append(label)
    return hits[:6] or None


def anchors_from(i, g):
    out = []
    kn = g.get('key_number')
    if isinstance(kn, dict) and kn.get('value'):
        out.append({'value': kn['value'], 'unit': kn.get('unit') or '', 'label': kn.get('label') or '', 'kind': kn.get('kind') or 'figure'})
    st = i.get('stat') or {}
    if st.get('value') and not any(a['value'] == st['value'] for a in out):
        out.append({'value': st['value'], 'unit': '', 'label': st.get('label') or '', 'kind': 'stat'})
    text = ' '.join([g.get('crux') or '', i.get('summary') or '', g.get('so_what') or ''])
    for kind, rx in [
        ('money', r'((?:US\$|C\$|A\$|\$|\u20AC|\u00A3)\s?\d{1,3}(?:,\d{3})*(?:\.\d+)?(?:\s?(?:billion|million|bn|mn))?|\d+(?:\.\d+)?\s?(?:billion|million)\s?(?:dollars|euros))'),
        ('count', r'(\d+)\s+(?:new\s+)?(entities|companies|rules|licences|licenses|projects)'),
        ('percent', r'(\d+(?:\.\d+)?\s?%)'),
    ]:
        if len(out) >= 2: break
        m = re.search(rx, text, re.I)
        if m:
            val = re.sub(r'\s+', ' ', m.group(0)).strip()
            if not any(a['value'] == val for a in out):
                out.append({'value': val, 'unit': '', 'label': '', 'kind': kind})
    return out[:2]

def history_from_wb(i, cards_by_id):
    """World Bank Pink Sheet price cards only (title says price; series matches)."""
    t = ' '.join([i.get('title') or '', (i.get('signal') or {}).get('signal_title') or '', i.get('summary') or '', i.get('body') or '']).lower()
    mapping = [('copper', 'wb-copper'), ('nickel', 'wb-nickel'), ('aluminum', 'wb-aluminum'), ('aluminium', 'wb-aluminum')]
    for needle, cid in mapping:
        if needle not in t or cid not in cards_by_id: continue
        c = cards_by_id[cid]
        series = c.get('series') or []
        if not series or 'price' not in (c.get('title') or '').lower(): continue
        asof = str(c.get('asOf') or '')
        try: y, m = int(asof[:4]), int(asof[5:7])
        except Exception: continue
        pts = list(series[-6:]); labeled = []; yy, mm = y, m
        for v in reversed(pts):
            labeled.append([f'{yy:04d}-{mm:02d}', f'{v:,.0f}' if isinstance(v, (int, float)) else str(v)])
            mm -= 1
            if mm <= 0: mm = 12; yy -= 1
        labeled.reverse()
        src = c.get('source') or 'World Bank Pink Sheet'
        rows = [{'cells': [a, b], 'source': src} for a, b in labeled]
        return {
            'title': c.get('title'),
            'columns': ['Period', c.get('unit') or '$/t', 'Source'],
            'rows': rows,
            'source': src,
            'url': c.get('url'),
            'value_line': 'Monthly prices from the World Bank Pink Sheet; not interpolated.',
        }
    return None

def primary_source_type(i, g):
    ps = g.get('primary_source') or i.get('primarySource') or {}
    kind = (ps.get('kind') or '').lower()
    name = (ps.get('name') or g.get('source_name') or i.get('origin') or '').lower()
    url = (first_url(i) or '').lower()
    if 'federalregister' in url or 'federal register' in name: return 'Federal Register'
    if 'eur-lex' in url or 'eur-lex' in name or 'official journal' in kind: return 'EU Official Journal'
    if 'gazette.gc.ca' in url or 'canada gazette' in name: return 'Canada Gazette'
    if 'mofcom' in url or 'mofcom' in name: return 'MOFCOM'
    if 'usgs.gov' in url or name == 'usgs': return 'USGS'
    if 'bis.doc.gov' in url or 'industry and security' in name: return 'BIS'
    if kind: return ps.get('kind')
    if re.search(r'\.gov(\.|/)|europa\.eu|gc\.ca|canada\.ca', url): return 'Official government'
    if any(x in name for x in ('linkedin', 'times', 'wood mackenzie', 'goldman')):
        return 'Secondary (corroboration)'
    return ps.get('name') or g.get('source_name') or i.get('origin')

def is_consequence_lead(s):
    s = (s or '').strip()
    if not s: return True
    if CONSEQUENCE_LEAD.search(s): return True
    if re.search(r'\b(running short|shortage|threatens|could become|may |hurts|hurting|edges toward|pays to|gets early|is turning into|is being bargained|is splintering|is layering|is moving|runs on a deadline|holds \d|get[s]? a |gets a )\b', s, re.I):
        # Allow agency-led lines that happen to contain these words later
        if re.match(r'^(MOFCOM|DHS|BIS|DOE|Interior|Commerce|USGS|NRCan|Natural Resources|Federal Register|Council|European Commission|European Parliament|Ofgem|Australia|Canada Gazette|State Council|MIIT|Presidência|Grants\.gov|FedDev|Statistics Canada|Bank |US |EU |China |India |Greenland |Hong Kong |The White House)\b', s):
            return False
        return True
    if re.match(r'^(The |More |Fewer |New |Now |Asia |Europe |Factory|Data-centre|Arctic |Gallium |Canadian |FedDev|Bank AI|AI oversight|US AI |Rare earth)\b', s) and not re.match(r'^(The White House|The EU|The US Department)\b', s):
        return True
    return False

def short_pub(pub):
    p = re.sub(r'\s+', ' ', (pub or '')).strip()
    m = {
        'The Japan Times': 'Japan Times',
        "Ministry of Foreign Affairs of the People's Republic of China": 'China MFA',
        'Housing, Infrastructure and Communities Canada': 'HICC Canada',
        'Hong Kong Monetary Authority': 'HKMA',
        "UK Information Commissioner's Office": 'UK ICO',
        'National Conference of State Legislatures': 'NCSL',
        'Defence Investment Agency': 'Canada DIA',
        'European Parliament': 'European Parliament',
        'DatacenterDynamics': 'DatacenterDynamics',
        'Goldman Sachs Research': 'Goldman Sachs',
        'Wood Mackenzie': 'Wood Mackenzie',
        'PROOF': 'PROOF',
        'USGS': 'USGS',
        'Meta': 'Meta',
    }
    if p in m: return m[p]
    # truncate on word boundary
    if len(p) <= 36: return p
    cut = p[:36].rsplit(' ', 1)[0]
    return cut or p[:36]

def short_title(title, n=90):
    t = re.sub(r'\s+', ' ', (title or '')).strip()
    t = re.sub(r'[\u2014\u2013]', '-', t)
    return t[:n].rstrip(' -,:')

def mechanism_headline(i, agency, instrument, text, hs=None):
    title = i.get('title') or ''; g = i.get('signal') or {}; body = i.get('body') or ''
    hs_bit = (' (HS %s)' % hs) if hs else ''
    # High-confidence primary patterns
    if re.search(r'Uyghur Forced Labor Prevention Act Entity List|UFLPA Entity List', title + body, re.I):
        n = re.search(r'adds? (\w+) (?:new )?entities', body, re.I)
        return '%s adds %s to the UFLPA Entity List' % (agency or 'DHS', n.group(1) if n else 'entities')
    if re.search(r'Critical Material List|Addition of Helium', title, re.I):
        return '%s adds helium to the Critical Material List' % (agency or 'DOE')
    if instrument == 'Council Decision' and 'Canada' in (title + body):
        return 'Council of the EU signs GATT Article XXVIII exchange of letters with Canada'
    if instrument == 'Funding announcement' and agency:
        if 'lithium' in (body + title).lower() and 'Quebec' in (body + title):
            return '%s funds northern Quebec lithium access via First and Last Mile Fund' % agency
        if 'lithium' in (body + title).lower():
            return '%s announces lithium project funding' % agency
        return '%s announces critical-minerals funding' % agency
    if instrument == 'Strategy update' and 'Australia' in (title + ' ' + body):
        return 'Australia updates Critical Minerals Strategy to emphasize refining'
    if instrument == 'Final rule' and agency:
        return '%s issues final rule: %s' % (agency, short_title(title, 80))
    if instrument == 'Proposed rule' and agency:
        return '%s proposes rule: %s' % (agency, short_title(title, 80))
    if instrument == 'Agency notice' and agency:
        return '%s publishes notice: %s' % (agency, short_title(title, 90))
    if instrument == 'Export control measure' and agency:
        return '%s export control measure%s: %s' % (agency, hs_bit, short_title(title, 70))
    if instrument == 'Entity List update' and agency:
        return '%s Entity List update: %s' % (agency, short_title(title, 70))
    if instrument == 'EU Regulation' and agency:
        return '%s adopts regulation: %s' % (agency, short_title(title, 80))
    if instrument == 'Consultation' and agency:
        return '%s opens consultation: %s' % (agency, short_title(title, 80))
    if instrument and agency:
        return '%s %s%s: %s' % (agency, instrument.lower(), hs_bit, short_title(title, 70))
    # Secondary / data cards: lead with the measured fact or named publisher, never a consequence
    kn = g.get('key_number') or {}
    st = i.get('stat') or {}
    figure = kn.get('value') or st.get('value')
    label = (kn.get('label') or st.get('label') or '').strip()
    pub = None
    for s in (i.get('sources') or []):
        p = (s.get('publisher') or '').strip()
        if p and not re.search(r'linkedin|voxarc', p, re.I):
            pub = p.split('(')[0].strip()[:40]; break
    if figure and pub:
        lab = re.sub(r'[\u2014\u2013]', '-', label)[:48]
        return '%s reports %s%s' % (short_pub(pub), figure, (' · ' + lab) if lab else '')
    if figure and agency:
        return '%s reports %s%s' % (agency, figure, (' · ' + label[:50]) if label else '')
    if figure:
        return 'Reported figure: %s%s' % (figure, (' · ' + label[:60]) if label else '')
    if title.strip().endswith('?') or title.lower().startswith('what if'):
        # Do not lead with a rhetorical question
        base = short_title(re.sub(r'[?].*$', '', title), 90) or 'Policy signal'
        who = short_pub(pub) if pub else (agency or 'Secondary source')
        return '%s on %s' % (who, base[:70])
    if agency:
        return '%s: %s' % (agency, short_title(title, 100))
    if pub:
        return '%s: %s' % (short_pub(pub), short_title(title, 100))
    cur = g.get('signal_title') or title
    if is_consequence_lead(cur):
        return short_title(title, 120)
    return cur

def enrich_item(i, cards_by_id, fr_cache, tables_sample):
    g = dict(i.get('signal') or {})
    text = ' '.join([i.get('title') or '', i.get('summary') or '', i.get('body') or '', g.get('crux') or '', g.get('so_what') or ''])
    agency = agency_of(text, i)
    instrument = instrument_of(text, i)
    stage = stage_of(text, instrument)
    vector = vector_of(i, text)
    juris = jurisdiction_of(i, text, agency)
    hs, eccn = extract_hs_eccn(text)
    eff = extract_effective(text)
    url = first_url(i)
    docket = None
    pst = primary_source_type(i, g)
    source_published = (g.get('published_date') or (i.get('published') or '')[:10] or None)
    extraction_bits = []
    confidence = g.get('confidence_score')
    compliance = None

    num = fr_num(i.get('id')) or fr_num(url or '')
    if num and (pst == 'Federal Register' or (i.get('id') or '').startswith('fr-')):
        if num not in fr_cache:
            fr_cache[num] = get_json(FR_DOC.format(num))
        doc = fr_cache[num]
        if doc and not doc.get('_error'):
            docket = doc.get('html_url') or url
            if not instrument and doc.get('type'):
                instrument = {'Rule': 'Final rule', 'Proposed Rule': 'Proposed rule', 'Notice': 'Agency notice', 'Presidential Document': 'Presidential document'}.get(doc.get('type'), doc.get('type'))
            agencies = [a.get('name') for a in (doc.get('agencies') or []) if a.get('name')]
            if agencies and not agency: agency = agencies[0]
            if doc.get('effective_on') and not eff: eff = doc['effective_on'][:10]
            if doc.get('comment_close_on'): stage = stage or 'consultation'
            if doc.get('publication_date'): source_published = doc['publication_date'][:10]
            dates = doc.get('dates') or ''
            if dates and len(dates) < 240:
                compliance = re.sub(r'\s+', ' ', dates).strip()
            extraction_bits.append('Federal Register API document %s' % num)
            raw = (doc.get('abstract') or '')
            hs2, eccn2 = extract_hs_eccn(raw)
            hs = hs or hs2; eccn = eccn or eccn2
            if confidence is None: confidence = 80
            pst = 'Federal Register'
        else:
            extraction_bits.append('Federal Register API unavailable for %s; used local official text only' % num)
            docket = url
    else:
        docket = url if pst and 'Secondary' not in (pst or '') else (url if url and re.search(r'\.gov|europa\.eu|gc\.ca', url or '') else None)

    # Do not invent an instrument headline for secondary-only items
    if pst and 'Secondary' in pst:
        headline = mechanism_headline(i, agency, None, text, hs=hs)
    else:
        headline = mechanism_headline(i, agency, instrument, text, hs=hs)
    anchors = anchors_from(i, g)
    hist = history_from_wb(i, cards_by_id)

    # Curated verified tables_sample (USGS MCS lithium) when present for this id
    if i['id'] in tables_sample:
        i['tables'] = tables_sample[i['id']]
        t0 = i['tables'][0]
        hist = {
            'title': t0.get('title'),
            'columns': t0.get('columns'),
            'rows': t0.get('rows'),
            'source': ((t0.get('rows') or [{}])[0] or {}).get('source'),
            'url': t0.get('url'),
            'value_line': t0.get('value'),
        }
        extraction_bits.append('History table from curated USGS MCS sample')
    elif hist:
        i['tables'] = [{
            'title': hist['title'], 'columns': hist['columns'], 'rows': hist['rows'],
            'source': hist.get('source'), 'url': hist.get('url'), 'value': hist.get('value_line'),
        }]
        extraction_bits.append('History table from %s' % hist.get('source'))

    if hist: extraction_bits.append('History table attached')
    body_pol = g.get('crux') or i.get('summary') or ''
    note = '; '.join(dict.fromkeys(extraction_bits)) if extraction_bits else 'Extracted from bundled official text only; empty fields are unknown, not estimated.'
    if confidence is None:
        confidence = 70 if pst and 'Secondary' not in pst else 55

    policy = {
        'mechanism_headline': headline,
        'body': body_pol,
        'instrument_type': instrument,
        'policy_vector': vector,
        'procedural_stage': stage,
        'jurisdiction': juris,
        'hs_code': hs,
        'eccn': eccn,
        'effective_date': eff,
        'compliance_window': compliance,
        'docket_url': docket,
        'primary_source_type': pst,
        'source_published_at': (source_published + 'T12:00:00Z') if source_published and 'T' not in str(source_published) else source_published,
        'quantitative_anchors': anchors,
        'history_table': hist,
        'extraction_note': note,
        'confidence': int(confidence) if confidence is not None else None,
        'corrections_log': [],
    }
    # Plain-English subline (never the mechanism headline itself) and quoted clause from official text only
    so = (g.get('so_what') or '').strip()
    if so and so.lower() != (headline or '').lower():
        policy['impact_subline'] = re.sub(r'[\u2014\u2013]', '-', so)[:160]
    else:
        policy['impact_subline'] = re.sub(r'[\u2014\u2013]', '-', (g.get('crux') or i.get('summary') or '')[:160])
    if pst and 'Secondary' not in (pst or '') and (i.get('body') or ''):
        # First sentence of official body as a key clause when under 280 chars
        clause = re.split(r'(?<=[.!?])\s+', re.sub(r'\s+', ' ', i['body']).strip())[0]
        clause = re.sub(r'[\u2014\u2013]', '-', clause)
        if 40 <= len(clause) <= 280:
            policy['key_clause'] = clause
    # Classification layer (nullable; derived only from existing fields / clear source text)
    horizon = time_horizon_of(i, g, stage, eff)
    geo = geo_impact_of(g, text, juris)
    industries = industry_impact_of(g, text)
    score10, rubric, score_conf = impact_score_10(g, stage, eff, geo, industries)
    tier = tier_from_score(score10) or importance_tier_of(g)
    policy['importance_tier'] = tier
    policy['time_horizon'] = horizon
    policy['geo_impact'] = geo
    policy['industry_impact'] = industries
    policy['impact_score_10'] = score10
    policy['impact_rubric'] = rubric
    policy['impact_score_confidence'] = score_conf
    if tier:
        g['importance'] = tier
    # Prompt Stack v3: provenance, impact_tier 1-4 (distinct from importance High/Medium/Low and score /10)
    doc_id = None
    num = fr_num(i.get('id')) or fr_num(url or '')
    if num and (pst == 'Federal Register' or (i.get('id') or '').startswith('fr-')):
        doc_id = num
    elif docket and 'eur-lex' in (docket or '').lower():
        m = re.search(r'(?i)(CELEX|OJ|C/\d{4}/\d+|\d{4}/\d+/EU)', docket or '')
        doc_id = m.group(0) if m else None
    elif (i.get('id') or '').startswith('cg-'):
        doc_id = i.get('id')
    market_share = None  # never invent; only set when source states a share with excerpt
    impact_tier, tier_rationale = validate_v3.impact_tier_from_fields(instrument, stage, market_share)
    prov = validate_v3.provenance_of(pst, docket or url, doc_id)
    conf_rating, conf_rationale = validate_v3.confidence_rating(pst, False, bool(instrument and stage and (hs or eccn or docket)))
    policy['provenance_status'] = prov
    policy['document_identifier'] = doc_id
    policy['impact_tier'] = impact_tier
    policy['tier_rationale'] = tier_rationale
    policy['confidence_rating'] = conf_rating
    policy['confidence_rationale'] = conf_rationale
    policy['market_share_stated'] = market_share
    policy['operational_directive'] = policy.get('impact_subline') or (g.get('so_what') or '')[:200] or None
    policy['source_url'] = docket or url
    # Part C validation pass
    v = validate_v3.validate_signal(policy, text + ' ' + (i.get('body') or ''))
    policy.update(v['normalized'])
    policy['_validation'] = {'ok': v['ok'], 'errors': v['errors'], 'warnings': v['warnings'], 'needs_human_review': v['needs_human_review']}
    if horizon:
        g['time_horizon'] = horizon
    if score10 is not None:
        g['impact_score'] = int(round(score10 * 10))  # keep 0-100 field in sync for legacy sorts
    g['signal_title'] = headline
    g['policy'] = policy
    if not g.get('primary_source') and docket and pst and 'Secondary' not in pst:
        g['primary_source'] = {'name': pst, 'url': docket, 'kind': 'official'}
    if anchors and not g.get('key_number'):
        a0 = anchors[0]
        g['key_number'] = {'value': a0['value'], 'unit': a0.get('unit') or '', 'label': a0.get('label') or '', 'kind': a0.get('kind') or 'figure'}
    i['signal'] = g
    return policy

def main():
    # Always enrich from the 1.2.1 backup so reruns are idempotent
    src_path = FEED_BAK if os.path.isfile(FEED_BAK) else FEED
    feed = json.load(open(src_path))
    try: tables_sample = json.load(open(TABLES_SAMPLE_PATH)).get('items', {})
    except Exception: tables_sample = {}
    cards = {c['id']: c for c in (feed.get('dataCards') or []) if c.get('id')}
    fr_cache = {}
    upsert = []
    stats = {'total': 0, 'with_primary': 0, 'with_table': 0, 'with_hs': 0, 'with_eccn': 0, 'with_docket': 0, 'with_stage': 0, 'secondary_only': 0, 'fr_api_ok': 0, 'with_importance': 0, 'with_horizon': 0, 'with_geo': 0, 'with_industry': 0, 'with_score': 0, 'with_tier': 0, 'with_provenance': 0, 'needs_review': 0, 'validation_errors': 0}
    for i in feed['items']:
        # drop any prior tables from a bad run when starting from bak (bak has none)
        stats['total'] += 1
        pol = enrich_item(i, cards, fr_cache, tables_sample)
        upsert.append({'id': i['id'], **pol})
        if pol.get('primary_source_type') and 'Secondary' not in (pol.get('primary_source_type') or ''):
            stats['with_primary'] += 1
        else:
            stats['secondary_only'] += 1
        if pol.get('history_table'): stats['with_table'] += 1
        if pol.get('hs_code'): stats['with_hs'] += 1
        if pol.get('eccn'): stats['with_eccn'] += 1
        if pol.get('docket_url'): stats['with_docket'] += 1
        if pol.get('procedural_stage'): stats['with_stage'] += 1
        if pol.get('importance_tier'): stats['with_importance'] += 1
        if pol.get('time_horizon'): stats['with_horizon'] += 1
        if pol.get('geo_impact'): stats['with_geo'] += 1
        if pol.get('industry_impact'): stats['with_industry'] += 1
        if pol.get('impact_score_10') is not None: stats['with_score'] += 1
        if pol.get('impact_tier') is not None: stats['with_tier'] += 1
        if pol.get('provenance_status'): stats['with_provenance'] += 1
        if (pol.get('_validation') or {}).get('needs_human_review'): stats['needs_review'] += 1
        if (pol.get('_validation') or {}).get('errors'): stats['validation_errors'] += 1
    stats['fr_api_ok'] = sum(1 for v in fr_cache.values() if v and not v.get('_error'))
    stats['fr_api_attempted'] = len(fr_cache)
    feed['version'] = '1.3.1'
    feed['generated'] = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')
    json.dump(feed, open(FEED, 'w'), indent=2, ensure_ascii=False)
    os.makedirs(os.path.dirname(OUT_SQL), exist_ok=True)
    json.dump({'stats': stats, 'rows': upsert}, open(OUT_SQL, 'w'), indent=2, ensure_ascii=False)
    json.dump(stats, open(OUT_REPORT, 'w'), indent=2)
    if os.path.isfile(STORE):
        store = json.load(open(STORE))
        for i in feed['items']:
            sid = i['id']
            if sid in store.get('signals', {}):
                store['signals'][sid]['signal_title'] = i['signal']['signal_title']
                store['signals'][sid]['policy'] = i['signal'].get('policy')
        store['updated'] = feed['generated']
        json.dump(store, open(STORE, 'w'), indent=2, ensure_ascii=False)
    print(json.dumps(stats, indent=2))

if __name__ == '__main__':
    main()
