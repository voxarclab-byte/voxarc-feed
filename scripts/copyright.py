"""Reduce copyright exposure in the published feed (applied by build_signals.apply, so the pipeline gets it too).
- News (non-official) sources: drop the outlet's headline; keep outlet, date and link ('News report' placeholder so
  shipped apps that print 'publisher · title' still render cleanly).
- Official sources (government, EU, intergovernmental) go first, so they become the primary source.
- Sentences flagged by signal_pipeline/audit/overlap.py (8-word overlap with the news article) are rewritten in our words.
"""
import re
OFFICIAL = re.compile(r'(\.gov(\.[a-z]{2})?/|\.gov$|europa\.eu|\.gc\.ca|canada\.ca|gov\.cn|iea\.org|nerc\.com|hkma\.gov|ico\.org\.uk|ofgem|federalregister|eur-lex|grants\.gov|\.int/|parliament|gouv|regjeringen|\.mil|statcan|nato\.int|un\.org|worldbank|imf\.org|oecd|usgs|nsidc|noaa)', re.I)
REWRITE = {
 'Wood Mackenzie tracks more than 250 GW of data centre projects worldwide, over three times the pipeline a year ago.': 'Wood Mackenzie counts over 250 GW of data-centre projects in the pipeline, more than triple a year earlier.',
 'The grids, substations and power plants behind them can need three to four times more metal than the data centres themselves.': 'The power infrastructure that feeds those sites can use several times more metal than the buildings do.',
 'Companies are encouraged to explore an "unemployment buffer period": advance notice for affected workers plus help moving into new roles.': 'Employers are asked to consider a transition period for affected staff, with early notice and support to move into other jobs.',
 'The EU has already earmarked €107 million for connectivity projects involving Greenland, but there is no final route, budget or timeline yet.': 'Brussels has set aside €107 million for Greenland connectivity work; route, budget and timing for the cable are not fixed.',
 "On Oct 16, China's Ministry of Commerce and Ministry of Science and Technology published a draft adding 40 technologies to the national export-control catalogue.": 'A joint MOFCOM and MOST draft dated Oct 16 would put 40 more technologies on China\'s export-control list.',
 "On Oct 16, China's Ministry of Commerce and Ministry of Science and Technology published a draft adding 40 technologies to the national\u2026": 'A joint MOFCOM and MOST draft dated Oct 16 would put 40 more technologies on China\'s export-control list.',
 'The governing Demokraatit, Inuit Ataqatigiit and Atassut backed it as it stands; Siumut and Naleraq wanted committee scrutiny.': 'The three governing parties supported the text unchanged; two opposition parties asked for committee review.',
 'On 9 October 2026 the European Commission selected 46 new Strategic Projects under the Critical Raw Materials Act \u2014 across 16 Member States.': 'The Commission added 46 Strategic Projects in 16 Member States on 9 October 2026.',
 'Oct 8\u20139, Beijing: After talks between Trade Commissioner Maro\u0161 \u0160ef\u010dovi\u010d and Commerce Minister Wang Wentao, China said it will continue facilitating export-licence approvals for rare earths and permanent magnets destined for the EU via the existing fast-track channel.': 'Oct 8 to 9, Beijing: after EU and Chinese trade ministers met, China said EU-bound rare earth and magnet licences would keep using the fast-track route.',
}
def clean(i):
    for k in ('summary', 'body'):
        t = i.get(k) or ''
        for a, b in REWRITE.items(): t = t.replace(a, b)
        i[k] = t
    sw = i.get('soWhat')
    if isinstance(sw, dict):
        for kk, v in list(sw.items()):
            if isinstance(v, str):
                for a, b in REWRITE.items(): v = v.replace(a, b)
                sw[kk] = v
    src = i.get('sources') or []
    for s in src:
        if s.get('url') and not OFFICIAL.search(s['url']) or (not s.get('url') and s.get('publisher')):
            if not OFFICIAL.search(s.get('url') or ''): s['title'] = 'News report'; s['kind'] = 'news'
        if OFFICIAL.search(s.get('url') or ''): s['kind'] = 'official'
    i['sources'] = sorted(src, key=lambda s: 0 if s.get('kind') == 'official' else 1)
    return i
