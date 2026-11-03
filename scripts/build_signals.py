"""Attach a structured `signal` record to every story in the bundled feed (reproducible).
Editorial judgment lives in CURATED (keyed by story index order in feed, matched by id prefix).
Derived fields (related_signals, confidence_score, source, dedup, topic trends) are computed.
Usage: python3 scripts/build_signals.py [www/data/feed.json]"""
import json, re, sys, datetime as dt
P = sys.argv[1] if len(sys.argv) > 1 else 'www/data/feed.json'
H = {'N': 'Near term', 'M': 'Medium term', 'L': 'Long term'}
# id prefix: (signal_title, crux or None, impact 0-100, horizon, sectors, regions, risk, opportunity, watch override or None)
C = {
 'fr-2026-22094': ('UFLPA list adds three entities', 'DHS added three entities to the UFLPA Entity List, widening US import bans tied to Xinjiang forced labour.', 58, 'N', ['Apparel', 'Solar', 'Batteries', 'Logistics'], ['United States', 'China'], 'High', 'Low', None),
 'eu-32026d2457': ('EU signs a new exchange-of-letters agreement', 'The Council authorised signing an agreement by exchange of letters, published in the Official Journal on Oct 29.', 22, 'M', ['Trade', 'Government'], ['European Union'], 'Low', 'Low', None),
 'nrcan-canada-i': ('Ottawa funds northern Quebec lithium access', 'NRCan put over $1.2M into lithium potential and connectivity in northern Quebec.', 34, 'L', ['Mining', 'Batteries', 'Infrastructure'], ['Canada', 'Quebec'], 'Low', 'Medium', None),
 '6ae0c5aae1ae79': ('EU moves toward equity stakes in mines', 'Parliament backed a €2bn EU Critical Raw Materials Centre that could buy stakes in mining firms, 470 to 83.', 78, 'M', ['Mining', 'Recycling', 'Magnets', 'Investment'], ['European Union'], 'Medium', 'High', None),
 '6ae0fb95987fac': ('Australia pivots its minerals plan to refining', 'Australia rebuilt its Critical Minerals Strategy around refining, with a 10% processing tax offset from July 2027.', 74, 'L', ['Mining', 'Refining', 'Batteries', 'Defence'], ['Australia'], 'Low', 'High', None),
 'fr-2026-21896': ('US opens a resources industry listing', 'Commerce invited firms to apply for a US Resources Management Industry Listing; applications due Dec 11.', 40, 'N', ['Mining', 'Services', 'Trade'], ['United States'], 'Low', 'Medium', None),
 'eu-32026r2374': ('EU updates DR Congo sanctions regime', 'The Council amended the Congo restrictive measures regulation (EC 1183/2005) on Oct 27.', 36, 'N', ['Mining', 'Compliance', 'Trade'], ['European Union', 'DR Congo'], 'Medium', 'Low', None),
 '6adfaa09c6ab4e86516a9cb5': ('Helium joins the US critical materials list', 'DOE added helium to its Critical Material List, opening the door to processing support.', 62, 'M', ['Semiconductors', 'Healthcare', 'Industrial gases', 'Space'], ['United States'], 'Medium', 'Medium', None),
 '6adfaa09c6ab4e86516a9cb3': ('US copper stockpile dwarfs the world', 'Tariff fears pulled copper into US warehouses: 170+ days of use versus about 48 globally.', 70, 'N', ['Mining', 'Grid', 'Construction', 'Data centres'], ['United States', 'Chile', 'Global'], 'High', 'Medium', None),
 '6adf4da21af331': ('China adds a jobs test to AI rollouts', 'A State Council guideline treats AI job displacement as a planned risk, not a side effect.', 60, 'M', ['AI', 'Labour', 'Manufacturing'], ['China'], 'Medium', 'Low', None),
 'fr-2026-21786': ('US tightens outbound investment rules', 'Treasury proposed updated Outbound Investment Security Program rules; comments close Dec 7.', 72, 'N', ['Semiconductors', 'AI', 'Quantum', 'Private equity'], ['United States', 'China'], 'High', 'Low', None),
 '6adbb54da4c20d730fe656d6': ('US AI rules fragment at state level', 'States enacted about 280 AI laws in 2026 while Congress has no federal framework.', 66, 'M', ['AI', 'Software', 'Legal'], ['United States'], 'High', 'Low', None),
 '6adbb54da4c20d730fe656b9': ('EU gas storage lags its winter target', 'EU storage stood at 72% on Oct 1 against a 90% target, tightening the winter margin.', 64, 'N', ['Gas', 'Utilities', 'Chemicals'], ['European Union'], 'High', 'Low', None),
 '6adbb54da4c20d730fe656c5': ('Yttrium supply collapses for jet and chip makers', 'China shipped 4,000 kg of yttrium oxide to Japan in September, down from 51,000 kg a year earlier.', 82, 'N', ['Aerospace', 'Semiconductors', 'Defence', 'Coatings'], ['China', 'Japan', 'Global'], 'Critical', 'Medium', None),
 '6ad91237fa09b1': ('Grid queues, not chips, now cap AI', 'Microsoft walked from a 50 MW Essex AI site after grid power was pushed to the 2030s.', 76, 'M', ['Data centres', 'Utilities', 'AI'], ['United Kingdom'], 'High', 'Medium', None),
 '6ad7c0a0a69d84a91a2bf0be': ('EU Arctic strategy pivots to infrastructure', 'The EU backs a Greenland subsea cable and shared icebreakers and drops its call to ban new Arctic oil and gas.', 68, 'L', ['Telecom', 'Shipping', 'Oil and gas', 'Defence'], ['European Union', 'Greenland', 'Arctic'], 'Medium', 'High', None),
 'fr-2026-21462': ('American Samoa offshore mineral lease sale', 'BOEM set the first Pacific OCS mineral lease sale off American Samoa for Nov 19.', 70, 'N', ['Deep-sea mining', 'Nickel', 'Cobalt'], ['United States', 'Pacific'], 'High', 'High', None),
 '6ad7c0a0a69d84a91a2bf0c2': ('First US seabed mineral lease sale is set', 'BOEM opens bidding off American Samoa on Nov 19 with a $3M minimum bid per area.', 72, 'N', ['Deep-sea mining', 'Nickel', 'Cobalt', 'Batteries'], ['United States', 'Pacific'], 'High', 'High', None),
 '6ad66e84a07c63635f9885ed': ('Gallium deadline puts chips on a clock', 'China holds 99% of primary gallium, and its pause on the US export ban has an end date.', 84, 'N', ['Semiconductors', 'Defence', 'Telecom'], ['China', 'United States'], 'Critical', 'Medium', None),
 '6ad66e84a07c63635f9885f2': ('China moves to export-control AI know-how', 'MOFCOM and MOST drafted 40 additions to the restricted technology list, aimed at AI methods, not apps.', 74, 'N', ['AI', 'Software', 'Semiconductors'], ['China', 'Global'], 'High', 'Low', None),
 'fr-2026-21371': ('Alaska North Slope polar bear take rule', 'FWS finalised incidental take rules for polar bears and walruses on the Beaufort Sea and North Slope.', 38, 'L', ['Oil and gas', 'Environment'], ['United States', 'Alaska', 'Arctic'], 'Medium', 'Medium', None),
 'cg-2026-10-17-reg1': ('Canada widens what banks may do', 'Finance proposed rules on non-financial activities for banks and holding companies; comments close Nov 16.', 46, 'M', ['Banking', 'Fintech', 'AI'], ['Canada'], 'Low', 'Medium', None),
 '6ad66e84a07c63635f98861a': ('Nunavut cruise growth leaks local value', 'About 7,000 cruise trips reached Nunavut, but passengers left under 2% of visitor spending.', 30, 'M', ['Tourism', 'Local business'], ['Nunavut', 'Canada'], 'Low', 'Medium', None),
 '6ad66e84a07c63635f9885eb': ('Debt now funds the US AI build', 'Goldman puts 2026 US AI investment at $581B, about 1.8% of GDP, increasingly bond-financed.', 80, 'M', ['AI', 'Credit markets', 'Data centres', 'Utilities'], ['United States'], 'High', 'High', None),
 'nrcan-thompson': ('Thompson nickel complex changes hands', 'The Thompson Mine Complex sale closed with federal and Manitoba backing for Canadian nickel.', 52, 'L', ['Mining', 'Nickel', 'Batteries'], ['Canada', 'Manitoba'], 'Low', 'Medium', None),
 '6ad66e84a07c63635f9885f4': ('Arctic corridors lack the towns to staff them', 'Ottawa funded Grays Bay planning, but no Nunavut town has the 10 to 15k people a corridor implies.', 48, 'L', ['Infrastructure', 'Mining', 'Housing'], ['Nunavut', 'Canada'], 'Medium', 'Medium', None),
 '6ad66e84a07c63635f9885fc': ('Nunavut bets on factory-built homes', 'Ottawa and Nunavut agreed 750 homes, with 30% targeted to be factory-built.', 40, 'L', ['Housing', 'Construction', 'Manufacturing'], ['Nunavut', 'Canada'], 'Low', 'Medium', None),
 '6ad66e84a07c63635f9885fa': ('Data-centre heat could feed Nunavut', '56.4% of Nunavut lived in food-insecure households in 2025; waste-heat greenhouses are one answer.', 34, 'L', ['Agriculture', 'Data centres', 'Energy'], ['Nunavut', 'Canada'], 'Low', 'Medium', None),
 '6ad66e84a07c63635f98860f': ('Arctic security turns into contracts', 'Ottawa signed a C$2.3B Telesat deal for secure military satellite links above the 65th parallel.', 64, 'L', ['Defence', 'Space', 'Telecom'], ['Canada', 'Arctic'], 'Low', 'High', None),
 '6ad0c1add38f38': ('Hong Kong sets supervision for agentic AI', 'The HKMA launched its ART framework for bank AI, with guidance and a consultation to Nov 20.', 56, 'N', ['Banking', 'AI', 'Compliance'], ['Hong Kong'], 'Medium', 'Medium', None),
 '6acf6f0f0708b0': ('Asia lines up behind the Northern Sea Route', 'China, India and South Korea each moved closer to Russia\'s Northern Sea Route in one week.', 72, 'M', ['Shipping', 'LNG', 'Shipbuilding'], ['Russia', 'China', 'India', 'South Korea', 'Arctic'], 'High', 'Medium', None),
 '6ad66e84a07c63635f988615': ('Ottawa adds $500M for AI adoption', 'Canada topped up AI adoption funding by $500M; past projects leveraged about $1.77 per dollar.', 54, 'M', ['AI', 'SMEs', 'Cloud'], ['Canada'], 'Low', 'High', None),
 '6ad66e84a07c63635f9885ef': ('Canada contests strait rules as NSR grows', 'Ottawa signed a pledge on who sets the rules in straits while the Northwest Passage stays quiet.', 50, 'L', ['Shipping', 'Defence'], ['Canada', 'Russia', 'Arctic'], 'Medium', 'Low', None),
 '6ace51427d6da06c8ebdbdc9': ('Waste-heat farming for the North', 'Meta Odense ships 165,000 MWh of heat a year to district heating; northern Canada has no equivalent.', 30, 'L', ['Data centres', 'Agriculture', 'Utilities'], ['Canada', 'Denmark', 'Arctic'], 'Low', 'Medium', None),
 '6ace51427d6da06c8ebdbdd9': ('Arctic compute starts small', 'The IceFox proposal at Hay River starts with two 35 kW pods, not a gigawatt campus.', 36, 'L', ['Data centres', 'Telecom', 'Energy'], ['Northwest Territories', 'Canada'], 'Medium', 'Medium', None),
 '6ace51427d6da06c8ebdbdcd': ('States race to own mineral processing', 'India weighs a six-month minerals reserve and Brazil enacted a law, as states chase the midstream.', 66, 'L', ['Refining', 'Mining', 'Batteries'], ['India', 'Brazil', 'Global'], 'Medium', 'High', None),
 '6ace51427d6da06c8ebdbde8': ('EU AI Office gets a long fining clock', 'Draft rules restart the five-year penalty clock with each step, up to 10 years, for platform AI.', 58, 'M', ['AI', 'Platforms', 'Legal'], ['European Union'], 'High', 'Low', None),
 '6ace51427d6da06c8ebdbdd1': ('Greenland pact screens foreign investors', 'The US, Denmark and Greenland defence pact includes an article that screens non-allied investors.', 70, 'L', ['Defence', 'Mining', 'Infrastructure'], ['Greenland', 'Denmark', 'United States'], 'Medium', 'High', None),
 '6ace51427d6da06c8ebdbdf3': ('EU names 46 new strategic mineral projects', 'The Commission named 46 Strategic Projects in 16 states, lifting the EU pipeline to 93.', 72, 'L', ['Mining', 'Refining', 'Recycling'], ['European Union'], 'Medium', 'High', None),
 '6acab8dbf6dba531c0671d1b': ('Rare earth access runs on a truce clock', 'US officials cite Jan 10, 2027 for the US and China Busan truce on rare earths.', 80, 'N', ['Magnets', 'EVs', 'Defence', 'Electronics'], ['United States', 'China'], 'Critical', 'Medium', None),
 '6acab8dbf6dba531c0671d0a': ('Regulators move from AI principles to supervision', 'The UK ICO opened a six-week call for evidence on agentic AI risks, due Nov 20.', 52, 'N', ['AI', 'Software', 'Privacy'], ['United Kingdom'], 'Medium', 'Medium', None),
 '6acab8dbf6dba531c0671d32': ('Canada layers Arctic diplomacy on operations', '19 allied aircraft joined Op ARCTIC VANGUARD 26 across Labrador and Greenland.', 50, 'M', ['Defence', 'Aerospace'], ['Canada', 'Greenland', 'Arctic'], 'Medium', 'Medium', None),
 'gg-363481': ('NSF funds regional AI infrastructure hubs', 'NSF opened call 26-513 for state and regional AI infrastructure hubs; due Nov 4.', 32, 'N', ['AI', 'Research', 'Cloud'], ['United States'], 'Low', 'Medium', None),
 'gg-363268': ('NSF funds AI-ready science datasets', 'NSF opened call 26-512 to unlock datasets for AI science; due Nov 4.', 28, 'N', ['AI', 'Research', 'Data'], ['United States'], 'Low', 'Medium', None),
 '6ac8edbd6722b5b4db1fbaf0': ('Arctic hyperloop is not in the plan', 'Ottawa\'s $40B+ Arctic plan funds roads, rail, ports and airstrips; no hyperloop.', 26, 'L', ['Infrastructure', 'Transport'], ['Canada', 'Arctic'], 'Low', 'Low', None),
 '6ac8edbd6722b5b4db1fbb12': ('Canada\'s $2B sovereign compute plan', 'The $2B strategy splits into $700M data centres, up to $1B supercomputing and $300M access.', 60, 'L', ['AI', 'Data centres', 'Research'], ['Canada'], 'Low', 'High', None),
 '6ac8edbd6722b5b4db1fbb0c': ('Data centres are a grid stability risk', 'NERC reviewed 60 data centres, about 1,500 MW, dropping off Virginia\'s grid at once.', 62, 'M', ['Utilities', 'Data centres', 'Grid equipment'], ['United States', 'Canada', 'Nordics'], 'High', 'Medium', None),
 '6ac8edbd6722b5b4db1fbb66': ('Canada seeds a $25B sovereign fund', 'Ottawa will seed the Canada Strong Fund with $25B over three years alongside private capital.', 68, 'L', ['Investment', 'Mining', 'Infrastructure'], ['Canada'], 'Low', 'High', None),
 '6ac8edbd6722b5b4db1fbb14': ('AI power demand makes the North strategic', 'The IEA expects data-centre power use to roughly double by 2030, led by AI.', 66, 'L', ['Data centres', 'Utilities', 'Real estate'], ['Nordics', 'Canada', 'Arctic'], 'Medium', 'High', None),
 'gg-361896': ('NSF Arctic social science doctoral grants', 'NSF reopened Arctic DDRIG doctoral grants; applications due Dec 15.', 14, 'N', ['Research', 'Education'], ['United States', 'Arctic'], 'Low', 'Low', None),
 '6ac8edbd6722b5b4db1fbb20': ('Hormuz remains the oil market chokepoint', 'About 20M barrels a day, a fifth of world oil use and of LNG trade, moves through Hormuz.', 70, 'N', ['Oil', 'LNG', 'Shipping', 'Insurance'], ['Middle East', 'Global'], 'Critical', 'Low', None),
 '6ac8edbc6722b5b4db1fbae6': ('Canada funds $900M+ in sovereign tech', 'The NRC is investing $900M+ under the Defence Industrial Strategy, incl. $161M for quantum.', 56, 'L', ['Defence', 'Quantum', 'Research'], ['Canada'], 'Low', 'High', None),
 '6ac8edbd6722b5b4db1fbb06': ('An LNG glut is coming by 2030', 'The IEA sees about 300 bcm a year of new LNG capacity by 2030, 70% from the US and Qatar.', 64, 'L', ['LNG', 'Utilities', 'Shipping'], ['United States', 'Qatar', 'Global'], 'Medium', 'High', None),
}
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from copyright import OFFICIAL
def nodash(s): return re.sub(r'\s*[\u2014\u2013]\s*', ', ', s) if s else s
def look(i, fallback=None):
    for k, v in C.items():
        if i['id'].startswith(k): return v
    if fallback: return fallback(i)
    raise SystemExit('no curated signal for ' + i['id'])
def words(t): return set(w for w in re.findall(r'[a-z]{4,}', t.lower()))
def apply(f, fallback=None):
    """Attach signals; stories without a curated entry go to fallback(item) -> same tuple as C values."""
    items = f['items']
    import os as _o; sys.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); from photos import photo_for
    from copyright import clean as _clean
    for i in items:
        _clean(i)
        if not i.get('image'): i['photo'] = photo_for(i)
    for i in items:
        t, crux, sc, hz, sec, reg, risk, opp, watch = look(i, fallback)
        src = [s for s in (i.get('sources') or []) if s.get('url')]
        s0 = next((s for s in src if OFFICIAL.search(s['url'])), src[0] if src else (i.get('sources') or [{}])[0])
        off = sum(1 for s in src if OFFICIAL.search(s['url']))
        conf = min(95, 55 + 8 * off + 4 * min(3, len(src)) + (5 if i.get('stat') else 0))
        sw = i.get('soWhat') or {}
        from signal_copy import X as _X
        _x = next((v for k, v in _X.items() if i['id'].startswith(k)), None)
        if _x: t = _x[0]
        _sw = _x[1] if _x else nodash((i.get('soWhat') or {}).get('who') and ((i.get('soWhat') or {}).get('who') + ' are most exposed.')) or None
        i['signal'] = {'so_what': _sw, 'n_sources': len(src), 'signal_title': t, 'crux': nodash(crux or sw.get('changed') or i['summary']),
            'importance': 'High' if sc >= 65 else 'Medium' if sc >= 40 else 'Low', 'impact_score': sc,
            'time_horizon': H[hz], 'affected_sectors': sec, 'affected_regions': reg, 'risk_level': risk, 'opportunity_level': opp,
            'related_signals': [], 'watch_next': nodash(watch or sw.get('watch') or 'Follow-on official notices.'),
            'confidence_score': conf, 'source_name': s0.get('publisher', ''), 'source_url': s0.get('url', ''),
            'published_date': i['published'][:10]}
    # near-duplicate detection: same title-word overlap >= 0.35 within 7 days and shared sectors; keep the richer story
    for a in items:
        for b in items:
            if a is b or 'duplicate_of' in a['signal'] or 'duplicate_of' in b['signal']: continue
            wa, wb = words(a['title'] + ' ' + a['signal']['crux']), words(b['title'] + ' ' + b['signal']['crux'])
            j = len(wa & wb) / max(1, len(wa | wb))
            days = abs((dt.date.fromisoformat(a['signal']['published_date']) - dt.date.fromisoformat(b['signal']['published_date'])).days)
            if j >= 0.3 and days <= 7 and set(a['signal']['affected_sectors']) & set(b['signal']['affected_sectors']):
                r = lambda x: (20 if re.fullmatch(r'[0-9a-f]{24}', x['id']) else 0) + 3 * len(x.get('keyPoints') or []) + len(x.get('sources') or []) + (2 if x.get('stat') else 0)
                keep, drop = (a, b) if r(a) >= r(b) else (b, a)
                drop['signal']['duplicate_of'] = keep['id']
    # related: shared sectors x2 + shared regions + shared topics, excluding duplicates, top 3
    live = [i for i in items if 'duplicate_of' not in i['signal']]
    for i in items:
        s = i['signal']; sc = []
        for o in live:
            if o is i or o['id'] == s.get('duplicate_of'): continue
            v = 2 * len(set(s['affected_sectors']) & set(o['signal']['affected_sectors'])) + len(set(s['affected_regions']) & set(o['signal']['affected_regions'])) + len(set(i['topics']) & set(o['topics']))
            if v >= 3: sc.append((v, o['signal']['impact_score'], o['id']))
        s['related_signals'] = [x[2] for x in sorted(sc, reverse=True)[:3]]
    # topic trends: story counts per topic in the last N days vs the N days before, anchored to feed generation date
    now = dt.datetime.fromisoformat(f['generated'].replace('Z', '+00:00'))
    # the bundle is dense only from its 2nd-oldest week of steady coverage; a window is reliable only if 2N days are covered densely
    dense_from = sorted(dt.datetime.fromisoformat(i['published'].replace('Z', '+00:00')) for i in live)[-min(40, len(live))]
    dense = (now - dense_from).days // 2
    tr = {}
    for t in sorted(set(x for i in live for x in i['topics'])):
        tr[t] = {}
        for n in (7, 30, 90):
            cur = sum(1 for i in live if t in i['topics'] and 0 <= (now - dt.datetime.fromisoformat(i['published'].replace('Z', '+00:00'))).days < n)
            prev = sum(1 for i in live if t in i['topics'] and n <= (now - dt.datetime.fromisoformat(i['published'].replace('Z', '+00:00'))).days < 2 * n)
            tr[t][str(n)] = {'cur': cur, 'prev': prev, 'dir': 'up' if cur > prev * 1.2 else 'down' if cur < prev * 0.8 else 'steady', 'reliable': n <= dense}
    f['signalTrends'] = {'asOf': f['generated'], 'basis': 'story count in the bundled feed, window vs prior window', 'topics': tr}
    return f, tr
if __name__ == '__main__':
    f = json.load(open(P)); items = f['items']; f, tr = apply(f)
    json.dump(f, open(P, 'w'), ensure_ascii=False, indent=1)
    print(len(items), 'signals;', sum(1 for i in items if 'duplicate_of' in i['signal']), 'duplicates:', [(i['id'], i['signal']['duplicate_of']) for i in items if 'duplicate_of' in i['signal']])
    print(json.dumps(tr))
