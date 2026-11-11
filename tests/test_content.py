"""Unit tests for the Week 2 and Week 3 content pipeline: So what, deadlines, quality gate, primary-source parsing, data cards.
Run: python3 tests/test_content.py   (no network: every source is a fixture)"""
import datetime, io, json, os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import vxcontent as V
import ingest_primary as I

BODY = ("€2 billion. That's the fund MEPs want behind a new EU agency.\n\n"
        "On Oct 20, the European Parliament backed changes to the Critical Raw Materials Act, 470 votes to 83. The shift: from faster permits to market tools.\n\n"
        "1. A Critical Raw Materials Centre. A standalone EU agency for stockpiling and joint purchasing.\n\n"
        "Why it matters: Europe is edging toward the US playbook. For miners, recyclers and investors, an EU co-investor could change how projects get financed.\n\n"
        "Caveat: This is Parliament's position, not law. Talks with member states come next, and the lead MEP says the fund alone won't be enough.")


def item(**kw):
    i = {'id': 'x1', 'published': '2026-10-27T15:00:00Z', 'title': 'Europe weighs buying into its own mines', 'summary': 'A' * 80,
         'body': BODY + ' ' + 'word ' * 60, 'topics': ['minerals'], 'primary': 'minerals', 'origin': 'Voxarc Lab on LinkedIn',
         'sources': [{'publisher': 'European Parliament', 'title': 'Press release', 'url': 'https://www.europarl.europa.eu/x'}], 'deadlines': []}
    i.update(kw)
    i['soWhat'] = V.so_what(i) if 'soWhat' not in kw else kw['soWhat']
    return i


class SoWhat(unittest.TestCase):
    def test_three_lines_from_text(self):
        sw = V.so_what(item())
        self.assertEqual(set(sw), {'changed', 'who', 'watch'})
        self.assertIn('European Parliament backed', sw['changed'])
        self.assertEqual(sw['who'], 'Miners, recyclers and investors')
        self.assertIn('Talks with member states come next', sw['watch'])
        for v in sw.values(): self.assertLessEqual(len(v), 160)

    def test_deadline_drives_watch(self):
        i = item(deadlines=[{'type': 'comment', 'label': 'Comments close', 'date': '2026-12-07', 'url': ''}])
        self.assertEqual(V.so_what(i)['watch'], 'Comments close Dec 7, 2026')

    def test_editorial_override_wins(self):
        i = item(soWhat={'changed': 'Edited change line', 'who': 'Edited audience', 'watch': 'Edited watch line'})
        self.assertEqual(V.so_what(i)['who'], 'Edited audience')

    def test_fallbacks_never_empty(self):
        i = item(body='Short essay without dates or roles. ' * 20, primary='arctic', topics=['arctic'])
        sw = V.so_what(i)
        self.assertTrue(all(len(v) >= 8 for v in sw.values()))
        self.assertIn('Arctic', sw['who'])

    def test_anaphoric_lead_is_skipped(self):
        i = item(body="That's the number that matters.\n\nOttawa announced a $2 billion compute fund on Oct 3 for Canadian AI firms.\n\n" + 'more words ' * 40)
        self.assertTrue(V.so_what(i)['changed'].startswith('Ottawa announced'))

    def test_clip_never_cuts_mid_word(self):
        s = V.clip('alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron', 40)
        self.assertTrue(s.endswith('…') and len(s) <= 41 and ' ' in s and not s[:-1].endswith(' '))

    def test_sentences_keep_abbreviations(self):
        self.assertEqual(V.sentences('Guideline No. 29 is out. The U.S. responds.'), ['Guideline No. 29 is out.', 'The U.S. responds.'])


class Deadlines(unittest.TestCase):
    def test_prose_patterns(self):
        t = ('It is a proposal, open for comment until Nov 15, and registration started. The consultation closes on 9 November 2026. '
             'Applications are due December 1, 2026. A call for evidence opened (deadline 20 November 2026).')
        got = V.text_deadlines(t, '2026-10-19T10:00:00Z')
        self.assertEqual([(d['type'], d['date']) for d in got],
                         [('consultation', '2026-11-09'), ('comment', '2026-11-15'), ('consultation', '2026-11-20'), ('funding', '2026-12-01')])
        self.assertEqual(got[0]['label'], 'Consultation closes')

    def test_year_rollover_and_history(self):
        self.assertEqual(V.text_deadlines('Comments are due Jan 10.', '2026-12-20')[0]['date'], '2027-01-10')
        self.assertEqual(V.text_deadlines('Comments closed on 2026-10-01.', '2026-10-20'), [])

    def test_no_false_positive_without_deadline_words(self):
        self.assertEqual(V.text_deadlines('Talks resume in March 2027 and the vote was on Oct 20.', '2026-10-20'), [])

    def test_parse_date_rejects_garbage(self):
        ref = datetime.date(2026, 10, 1)
        self.assertIsNone(V.parse_date('Foo 12', ref)); self.assertIsNone(V.parse_date('Feb 30, 2026', ref))


class QualityGate(unittest.TestCase):
    def test_passes_good_item(self):
        self.assertEqual(V.check_item(item()), [])

    def test_requires_source_link(self):
        bad = item(sources=[{'publisher': 'X', 'title': 'No link', 'url': ''}])
        self.assertIn('no source link', V.check_item(bad))
        self.assertIn('no source link', V.check_item(item(sources=[{'publisher': 'X', 'title': 'http', 'url': 'http://insecure.example'}])))

    def test_thin_and_short(self):
        p = V.check_item(item(body='Too short to publish.', summary='tiny', title='Short'))
        self.assertTrue(any(x.startswith('thin') for x in p)); self.assertIn('summary too short', p); self.assertIn('title too short', p)

    def test_placeholder_and_missing_so_what(self):
        p = V.check_item(item(body=BODY + ' TODO add figure ' + 'word ' * 60, soWhat={'changed': '', 'who': 'x', 'watch': 'y'}))
        self.assertIn('placeholder or forbidden text', p); self.assertIn('missing So what', p)

    def test_bad_deadline_and_date(self):
        p = V.check_item(item(published='yesterday', deadlines=[{'type': 'comment', 'label': 'x', 'date': 'soon'}]))
        self.assertIn('bad date', p); self.assertIn('bad deadline', p)

    def test_gate_drops_dedupes_and_flags_back_catalogue(self):
        good = item(id='a')
        dup_title = item(id='b', title='Europe weighs buying into its own mines!', sources=[])
        same_id = item(id='a', body=BODY)
        thin = item(id='c', title='A thin item about nothing', body='Not enough words here.')
        legacy = item(id='d', title='An older analysis without links', sources=[])
        kept, rep = V.quality_gate([good, dup_title, same_id, thin, legacy], grandfathered={'d', 'b'})
        self.assertEqual(sorted(k['id'] for k in kept), ['a', 'd'])
        self.assertEqual([d['id'] for d in rep['dropped']], ['c'])
        self.assertEqual(len(rep['duplicates']), 2)
        self.assertEqual([f['id'] for f in rep['flagged']], ['d'])
        self.assertEqual(rep['published'], 2)
        self.assertEqual(kept[0]['body'], good['body'])  # the richer copy of a duplicate wins

    def test_primary_duplicates_by_url(self):
        a = item(id='fr-1', primarySource={'name': 'Federal Register'}, origin='Federal Register', title='Rule on gallium exports and licensing')
        b = item(id='fr-2', primarySource={'name': 'Federal Register'}, origin='Federal Register', title='Completely different words here today')
        kept, rep = V.quality_gate([a, b])
        self.assertEqual(len(kept), 1); self.assertEqual(rep['duplicates'][0]['kept'], kept[0]['id'])

    def test_published_feed_passes_gate(self):
        feed = json.load(open(os.path.join(ROOT, 'www', 'data', 'feed.json')))
        ids = [i['id'] for i in feed['items']]
        self.assertEqual(len(ids), len(set(ids)))
        for i in feed['items']:
            # Sprint W3: strict for everything, back catalogue included
            self.assertEqual(V.check_item(i, require_link=True), [], i['id'])
            self.assertTrue(V.has_source_link(i), i['id'])


FR_DOC = {'title': 'Export Administration Regulations: Additions to the Entity List; Revisions for Advanced Computing Items', 'type': 'Proposed Rule',
          'abstract': 'The Bureau of Industry and Security proposes to revise the Export Administration Regulations for advanced computing items. '
                      'The proposed rule would require exporters of certain semiconductors to obtain a license for shipments to countries of concern. '
                      'BIS seeks comments on the scope of the controls and the effect on industry.',
          'document_number': '2026-99999', 'html_url': 'https://www.federalregister.gov/documents/2026/10/26/2026-99999/x', 'publication_date': '2026-10-26',
          'agencies': [{'name': 'Commerce Department'}, {'name': 'Industry and Security Bureau'}], 'comments_close_on': '2026-12-07', 'effective_on': None,
          'docket_ids': ['BIS-2026-0042'], 'dates': 'Comments must be received by December 7, 2026.'}


class FederalRegister(unittest.TestCase):
    def test_normalize(self):
        i = I.normalize_fr(FR_DOC)
        self.assertEqual(i['id'], 'fr-2026-99999'); self.assertEqual(i['origin'], 'Federal Register')
        self.assertIn('Federal Register', i['kicker']); self.assertTrue(V.has_source_link(i))
        self.assertEqual(i['deadlines'][0], {'type': 'comment', 'label': 'Comments close', 'date': '2026-12-07', 'url': FR_DOC['html_url']})
        self.assertEqual(len(i['deadlines']), 1)  # the same date in the "dates" text is not repeated
        self.assertTrue(i['soWhat']['changed'].startswith("The Commerce Department's Bureau of Industry and Security (BIS) proposed a rule"))
        self.assertIn('would require exporters', i['soWhat']['who'])
        self.assertEqual(i['soWhat']['watch'], 'Comments close Dec 7, 2026 on federalregister.gov')
        self.assertIn('ai', i['topics'])
        self.assertEqual(V.check_item(i), [])

    def test_skips_off_topic_and_admin(self):
        self.assertIsNone(I.normalize_fr(dict(FR_DOC, title='Supplemental Nutrition Assistance Program: EBT chip cards', abstract='Food benefits security rules.')))
        self.assertIsNone(I.normalize_fr(dict(FR_DOC, title='Advisory Committee on Critical Minerals; Meeting')))
        self.assertIsNone(I.normalize_fr(dict(FR_DOC, title='Agency Information Collection Activities: Rare earth survey')))

    def test_application_deadline_label(self):
        d = dict(FR_DOC, title='Opportunity To Apply for the Resources Management Industry Listing', dates='Companies should submit a complete application by December 11, 2026.',
                 comments_close_on='2026-12-11', type='Notice')
        self.assertEqual(I.normalize_fr(d)['deadlines'][0]['label'], 'Applications due')

    def test_query_url_is_keyless(self):
        u = I.fr_url({'conditions[term]': '"rare earth"'}, 30)
        self.assertTrue(u.startswith('https://www.federalregister.gov/api/v1/documents.json?'))
        self.assertNotIn('api_key', u)


GAZ_RSS = '''<?xml version="1.0"?><rss><channel><title>Canada Gazette - Part I</title>
<item><title>Part I, October 24, 2026</title><link>https://gazette.gc.ca/rp-pr/p1/2026/2026-10-24/html/index-eng.html</link></item>
<item><title>Part I, October 17, 2026</title><link>https://gazette.gc.ca/rp-pr/p1/2026/2026-10-17/html/index-eng.html</link></item>
<item><title>Index</title><link>https://gazette.gc.ca/rp-pr/p1/2026/index-eng.html</link></item></channel></rss>'''
GAZ_INDEX = '<h2>Proposed Regulations</h2><ul><li><a href="./reg1-eng.html">Critical Minerals Export Regulations</a></li><li><a href="./notice-avis-eng.html#ne1">Other</a></li></ul>'
GAZ_REG = ('<html><head><title>Canada Gazette, Part 1, Volume 160, Number 43:&nbsp;Critical Minerals Export Regulations</title></head><body>'
           '<p>Sponsoring department Department of Natural Resources</p><h2>REGULATORY IMPACT ANALYSIS STATEMENT</h2><p>(This statement is not part of the Regulations.)</p>'
           '<h3>Issues</h3><p>Canada exports most of its critical mineral concentrate unprocessed. Rare earth and graphite supply chains are concentrated abroad.</p>'
           '<h3>Background</h3><p>History.</p><h3>Description</h3><p>The proposed Regulations would apply to exporters of rare earth concentrate and require a permit.</p>'
           '<h3>Regulatory development</h3><p>Consultation.</p><p>Interested persons may make representations concerning the proposed Regulations within 30 days after the date of publication of this notice. '
           'Contact: Jane Doe, jane.doe@example.gc.ca</p></body></html>')


class CanadaGazette(unittest.TestCase):
    def test_issues_from_rss(self):
        iss = I.gazette_issues(GAZ_RSS, 5)
        self.assertEqual([d for d, _ in iss], ['2026-10-24', '2026-10-17'])

    def test_reg_links(self):
        self.assertEqual(I.gazette_reg_links(GAZ_INDEX, 'https://gazette.gc.ca/rp-pr/p1/2026/2026-10-24/html/index-eng.html'),
                         [('https://gazette.gc.ca/rp-pr/p1/2026/2026-10-24/html/reg1-eng.html', 'Critical Minerals Export Regulations')])

    def test_parse_regulation(self):
        url = 'https://gazette.gc.ca/rp-pr/p1/2026/2026-10-24/html/reg1-eng.html'
        i = I.parse_gazette_reg(GAZ_REG, '2026-10-24', url)
        self.assertEqual(i['title'], 'Proposed: Critical Minerals Export Regulations')
        self.assertEqual(i['deadlines'], [{'type': 'comment', 'label': 'Comments close', 'date': '2026-11-23', 'url': url}])
        self.assertEqual(i['primary'], 'minerals'); self.assertIn('Canada Gazette', i['kicker'])
        self.assertIn('would apply to exporters', i['soWhat']['who'])
        self.assertTrue(i['soWhat']['watch'].startswith('Comments close Nov 23, 2026'))
        self.assertNotIn('jane.doe', json.dumps(i))  # no personal contact details are copied
        self.assertEqual(V.check_item(i), [])

    def test_off_topic_regulation_skipped(self):
        off = GAZ_REG.replace('Critical Minerals Export', 'First Aid Kit').replace('critical mineral concentrate', 'first aid kits').replace('Rare earth and graphite supply chains', 'Kits').replace('rare earth concentrate', 'kits')
        self.assertIsNone(I.parse_gazette_reg(off, '2026-10-24', 'https://gazette.gc.ca/a/reg1-eng.html'))


class DataCards(unittest.TestCase):
    def test_world_bank_cards(self):
        import openpyxl
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Monthly Prices'
        ws.append(['World Bank Commodity Price Data (The Pink Sheet)']); ws.append([None, 'Aluminum', 'Copper', 'Nickel']); ws.append([None, '($/mt)', '($/mt)', '($/mt)'])
        for k in range(14):
            y, m = (2024, 11 + k) if k < 2 else (2025, k - 1)
            ws.append(['%dM%02d' % (y, m), 2500 + k, 9000 + 10 * k, 15000 + 100 * k])
        buf = io.BytesIO(); wb.save(buf)
        cards = {c['id']: c for c in I.wb_cards(buf.getvalue())}
        self.assertEqual(set(cards), {'wb-nickel', 'wb-copper', 'wb-aluminum'})
        n = cards['wb-nickel']
        self.assertEqual(n['value'], '$16,300'); self.assertEqual(n['unit'], 'per tonne'); self.assertEqual(len(n['series']), 13)
        self.assertEqual(n['asOf'], '2025-12'); self.assertEqual(n['asOfLabel'], 'Dec 2025'); self.assertEqual(n['license'], 'CC BY 4.0')
        self.assertTrue(n['change'].startswith('+') and n['url'].startswith('https://'))

    def test_bis_card_counts(self):
        res = [{'publication_date': '2026-10-02'}, {'publication_date': '2026-10-20'}, {'publication_date': '2026-01-05'}, {'publication_date': '2025-12-01'}, {'publication_date': '2024-01-01'}]
        c = I.bis_card(res, today=datetime.date(2026, 10, 30))
        self.assertEqual(c['value'], '3'); self.assertEqual(c['series'][-1], 2); self.assertEqual(len(c['series']), 12)
        self.assertEqual(c['change'], '4 in the last 12 months'); self.assertEqual(c['kind'], 'count')

    def test_nsidc_card(self):
        rows = ['Year, Month, Day, Extent, Missing, Source', 'YYYY, MM, DD, 10^6 sq km, 10^6 sq km, Source data']
        for y in range(1981, 2011): rows.append('%d, 10, 29, 8.000, 0.000, x' % y)
        d = datetime.date(2026, 9, 1)
        for k in range(59): rows.append('%d, %d, %d, %.3f, 0.000, x' % (d.year, d.month, d.day, 4 + k * 0.05)); d += datetime.timedelta(days=1)
        rows.append('2026, 10, 29, 7.743, 0.000, x')
        c = I.nsidc_card('\n'.join(rows))
        self.assertEqual(c['value'], '7.74M km\u00B2'); self.assertEqual(c['asOf'], '2026-10-29'); self.assertEqual(len(c['series']), 30)
        self.assertIn('-0.26M km\u00B2 vs the 1981\u20132010 average', c['change'])

    def test_attach_rules(self):
        cards = [{'id': 'bis-rules'}, {'id': 'wb-nickel'}, {'id': 'nsidc-ice'}]
        today = datetime.date(2026, 10, 30)
        self.assertEqual(V.attach_card(item(body='New export controls on chips. ' * 20, topics=['ai']), cards, today)['id'], 'bis-rules')
        self.assertEqual(V.attach_card(item(body='Nickel prices fell. ' * 20), cards, today)['id'], 'wb-nickel')
        self.assertIsNone(V.attach_card(item(body='Nickel prices fell. ' * 20, topics=['ai']), cards, today))  # topic must match too
        self.assertEqual(V.attach_card(item(body='Shipping on the Northern Sea Route. ' * 20, topics=['arctic']), cards, today)['id'], 'nsidc-ice')
        self.assertIsNone(V.attach_card(item(body='Nickel prices fell. ' * 20, published='2026-04-01T00:00:00Z'), cards, today))  # too old

    def test_published_cards_cite_source_and_date(self):
        feed = json.load(open(os.path.join(ROOT, 'www', 'data', 'feed.json')))
        cards = [i['dataCard'] for i in feed['items'] if i.get('dataCard')]
        self.assertTrue(cards)
        for c in cards:
            for k in ('title', 'value', 'source', 'license', 'asOf', 'asOfLabel', 'url'): self.assertTrue(c.get(k), (c['id'], k))
            self.assertTrue(c['url'].startswith('https://')); self.assertTrue(all(isinstance(v, (int, float)) for v in c['series']))


class Feed(unittest.TestCase):
    def test_every_briefing_has_so_what(self):
        feed = json.load(open(os.path.join(ROOT, 'www', 'data', 'feed.json')))
        for i in feed['items']:
            self.assertTrue(all(isinstance(i['soWhat'][k], str) and i['soWhat'][k] for k in ('changed', 'who', 'watch')), i['id'])

    def test_market_odds_stay_off_and_light_palette(self):
        js = open(os.path.join(ROOT, 'www', 'js', 'app.js')).read()
        self.assertIn('flags: { marketOdds: false, marketLinkOut: false, publicSocial: true }', js)
        self.assertNotIn('marketOdds: true', js)
        css = open(os.path.join(ROOT, 'www', 'css', 'app.css')).read()
        for tok in ('--bg:#F4F5F7', '--orange:#E0541A', '--orange2:#C44712', '--panel:#FFFFFF', '--text:#141210'): self.assertIn(tok, css)
        import re
        w2 = css.split('/* Week 2:')[1].split('/* Week 4:')[0]
        self.assertEqual(re.findall(r'#[0-9A-Fa-f]{3,8}\b', w2), [], 'Week 2 styles use only the existing color tokens')

    def test_no_secrets_in_content(self):
        import re
        for f in ('content/primary_items.json', 'content/datacards.json', 'www/data/feed.json'):
            s = open(os.path.join(ROOT, f)).read()
            self.assertIsNone(re.search(r'(?i)api[_-]?key=|BEGIN (?:EC |RSA )?PRIVATE KEY|ghp_[A-Za-z0-9]{20}|sk-[A-Za-z0-9]{20}', s), f)


# ---------------------------------------------------------------- Week 3
EURLEX_XML = """<rss><channel>
<item><title>CELEX:32026D2372: Council Decision (CFSP) 2026/2372 of 26 October 2026 amending Decision 2010/788/CFSP concerning restrictive measures in view of the situation in the Democratic Republic of the Congo</title>
<link>https://eur-lex.europa.eu/./legal-content/AUTO/?uri=CELEX:32026D2372</link><pubDate>Tue, 27 Oct 2026 00:00:00 +0100</pubDate></item>
<item><title>CELEX:32026R2374: Council Regulation (EU) 2026/2374 of 26 October 2026 amending Regulation (EC) No 1183/2005 concerning restrictive measures in view of the situation in the Democratic Republic of the Congo</title>
<link>x</link><pubDate>Tue, 27 Oct 2026 00:00:00 +0100</pubDate></item>
<item><title>CELEX:32026R2390: Commission Implementing Regulation (EU) 2026/2390 making imports of acetylsalicylic acid originating in China subject to registration</title><pubDate>Thu, 29 Oct 2026 00:00:00 +0100</pubDate></item>
<item><title>CELEX:32026R2466: Commission Implementing Regulation (EU) 2026/2466 amending Annexes V and XIV as regards the entries for Canada in the lists of third countries, territories</title><pubDate>Thu, 29 Oct 2026 00:00:00 +0100</pubDate></item>
<item><title>CELEX:32026R0100: Commission Regulation (EU) 2026/100 of 1 October 2026 on the benchmarks for strategic raw materials</title><pubDate>Fri, 02 Oct 2026 00:00:00 +0100</pubDate></item>
</channel></rss>"""

NRCAN_XML = """<feed><entry><title>Canada invests to unlock lithium potential in northern Quebec</title><summary type="html">Today, the Honourable Tim Hodgson, Minister of Energy and Natural Resources, announced a federal investment of over $1.2 million through Natural Resources Canada&#8217;s First and Last Mile Fund to improve access to a lithium project.</summary>
<updated>2026-10-28T13:00:32-04:00</updated><link href="https://www.canada.ca/en/natural-resources-canada/news/2026/10/canada-invests-lithium.html"/></entry>
<entry><title>Minister Hodgson promotes Canadian energy and mining in London</title><summary>Today the minister visited LME Week.</summary><updated>2026-10-21T10:00:00-04:00</updated><link href="https://www.canada.ca/en/natural-resources-canada/news/2026/10/london.html"/></entry>
<entry><title>Canada invests in forest sector technology</title><summary>Money for sawmills.</summary><updated>2026-10-14T10:00:00-04:00</updated><link href="https://www.canada.ca/en/natural-resources-canada/news/2026/10/forest.html"/></entry></feed>"""

GG_HITS = [
    {'id': '1', 'number': 'DE-FOA-1', 'title': 'Critical Minerals and Materials Accelerator:', 'agency': 'DOE', 'openDate': '10/01/2026', 'closeDate': '12/01/2026', 'oppStatus': 'posted'},
    {'id': '2', 'number': 'NIH-1', 'title': 'Rare Cancers Idea Award', 'agency': 'NIH', 'openDate': '10/01/2026', 'closeDate': '12/01/2026', 'oppStatus': 'posted'},
    {'id': '3', 'number': 'NSF-1', 'title': 'Arctic Research Opportunities', 'agency': 'NSF', 'openDate': '08/02/2023', 'closeDate': '01/15/2027', 'oppStatus': 'posted'},
    {'id': '4', 'number': 'NSF-2', 'title': 'AI Datasets', 'agency': 'NSF', 'openDate': '09/01/2026', 'closeDate': '10/01/2026', 'oppStatus': 'posted'},
    {'id': '5', 'number': 'NSF-3', 'title': 'Arctic Data Hubs', 'agency': 'NSF', 'openDate': '09/01/2026', 'closeDate': '', 'oppStatus': 'posted'},
]
GG_OPP = {'synopsis': {'agencyName': 'Golden Field Office', 'synopsisDesc': '<p>This program funds pilot plants that separate critical minerals from mine waste. Contact jane.doe@example.gov or 202-555-0100 for help. Projects must include cost share.</p>',
                       'estimatedFunding': '45000000', 'estimatedFundingFormatted': '45,000,000', 'awardCeiling': '5000000', 'awardCeilingFormatted': '5,000,000', 'numberOfAwards': '12',
                       'applicantEligibilityDesc': 'See Section II.A. of the NOFO.', 'agencyContactEmail': 'jane.doe@example.gov', 'agencyContactPhone': '2025550100'},
          'topAgencyDetails': {'agencyName': 'Department of Energy'}}


class SourceBackfill(unittest.TestCase):
    BF = json.load(open(os.path.join(ROOT, 'content', 'source_backfill.json')))
    FEED = json.load(open(os.path.join(ROOT, 'www', 'data', 'feed.json')))['items']

    def test_backfilled_links_are_https_and_described(self):
        self.assertGreaterEqual(len(self.BF['sources']), 20)
        for k, srcs in self.BF['sources'].items():
            self.assertTrue(srcs, k)
            for x in srcs:
                self.assertTrue(x['url'].startswith('https://'), x['url'])
                self.assertTrue(x.get('publisher') and x.get('title') and x.get('check'), (k, x))

    def test_dropped_items_are_gone_and_linked_items_use_their_links(self):
        ids = {i['id']: i for i in self.FEED}
        for k in self.BF['dropped']: self.assertNotIn(k, ids)
        for k, srcs in self.BF['sources'].items():
            self.assertIn(k, ids)
            urls = [s.get('url') for s in ids[k]['sources']]
            for x in srcs: self.assertIn(x['url'], urls)
            self.assertFalse(any('check' in s for s in ids[k]['sources']))

    def test_every_published_item_has_a_secure_link(self):
        for i in self.FEED:
            self.assertTrue(any((s.get('url') or '').startswith('https://') for s in i['sources']), i['id'])

    def test_gate_has_no_grandfathering_left(self):
        src = open(os.path.join(ROOT, 'scripts', 'build_content.py')).read()
        self.assertIn('legacy_ids = set()', src)
        bad = item(sources=[{'publisher': 'Source', 'title': 'A report', 'url': ''}])
        kept, rep = V.quality_gate([bad], grandfathered=set())
        self.assertEqual(kept, []); self.assertEqual(rep['dropped'][0]['id'], 'x1')

    def test_body_corrections_applied(self):
        ids = {i['id']: i for i in self.FEED}
        hz = ids['6ac8edbd6722b5b4db1fbb20']['body']
        self.assertIn('about 20 million barrels', hz); self.assertNotIn('~21 million', hz); self.assertNotIn('Iraq routes 98%', hz)
        self.assertIn('$705M', ids['6ac8edbd6722b5b4db1fbb12']['body']); self.assertNotIn('$680M', ids['6ac8edbd6722b5b4db1fbb12']['body'])
        self.assertIn('$161M', ids['6ac8edbc6722b5b4db1fbae6']['body'])


class EditorialSoWhat(unittest.TestCase):
    OV = json.load(open(os.path.join(ROOT, 'content', 'overrides.json')))
    FEED = {i['id']: i for i in json.load(open(os.path.join(ROOT, 'www', 'data', 'feed.json')))['items']}

    def test_overrides_are_used_verbatim(self):
        self.assertGreaterEqual(len(self.OV['so_what']), 15)
        for k, sw in self.OV['so_what'].items():
            if k in self.FEED: self.assertEqual(self.FEED[k]['soWhat'], sw, k)

    def test_no_generic_fallbacks_left_in_back_catalogue(self):
        for i in self.FEED.values():
            if i.get('primarySource'): continue
            self.assertNotIn('No dated next step yet', i['soWhat']['watch'], i['id'])
            self.assertNotIn(i['soWhat']['who'], ('Canada', 'Children', 'Continuing non-compliance', 'AI infrastructure'), i['id'])
            self.assertFalse(re.search(r'(?i)^(imagine|everyone|the \\$2 billion bet|the global energy debate)', i['soWhat']['changed']), i['id'])

    def test_override_numbers_appear_in_body_or_sources(self):
        # Every figure in a hand-written line must come from the briefing text or its source titles (no invented facts).
        for k, sw in self.OV['so_what'].items():
            if k not in self.FEED: continue
            it = self.FEED[k]
            hay = re.sub(r'[,\\s]', '', it['body'] + ' '.join(s.get('title', '') for s in it['sources']) + it['title'] + (it.get('summary') or ''))
            for n in re.findall(r'\\d[\\d,.]*', ' '.join(sw.values())):
                n = n.rstrip('.,').replace(',', '')
                if len(n) < 2 or n in ('2024', '2025', '2026', '2027', '2028', '2030', '2031'): continue
                self.assertIn(n, hay, (k, n))


class EurLex(unittest.TestCase):
    def test_filters_and_dedupes(self):
        out = I.parse_eurlex(EURLEX_XML, limit=5)
        ids = [x['id'] for x in out]
        self.assertEqual(ids, ['eu-32026d2372', 'eu-32026r0100'])  # twin DRC regulation, registration and animal-health acts skipped
        a = out[0]
        self.assertEqual(a['sources'][0]['url'], 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026D2372')
        self.assertEqual(a['published'][:10], '2026-10-27')
        self.assertIn('European Union', a['primarySource']['terms'])
        self.assertEqual(V.check_item(a, require_link=True), [])
        self.assertIn('minerals', out[1]['topics'])


class NRCan(unittest.TestCase):
    def test_parse(self):
        out = I.parse_nrcan(NRCAN_XML, limit=5)
        self.assertEqual(len(out), 1)  # visit skipped, off-topic forestry skipped
        n = out[0]
        self.assertTrue(n['body'].startswith('On Oct 28, 2026, the Honourable'))
        self.assertEqual(n['stat']['value'], '$1.2 million')
        self.assertEqual(n['sources'][0]['publisher'], 'Natural Resources Canada')
        self.assertIn('minerals', n['topics'])
        self.assertEqual(V.check_item(n, require_link=True), [])


class GrantsGov(unittest.TestCase):
    def test_candidates(self):
        c = I.grants_candidates(GG_HITS, today=datetime.date(2026, 10, 30))
        self.assertEqual([h['id'] for h in c], ['1'])  # off-topic, too old, closed and undated calls skipped

    def test_normalize_feeds_deadlines_without_contact_details(self):
        h = I.grants_candidates(GG_HITS, today=datetime.date(2026, 10, 30))[0]
        g = I.normalize_grant(h, GG_OPP)
        self.assertEqual(g['deadlines'], [{'type': 'funding', 'label': 'Applications due', 'date': '2026-12-01', 'url': 'https://www.grants.gov/search-results-detail/1'}])
        self.assertEqual(g['title'], 'Funding call: Critical Minerals and Materials Accelerator')
        self.assertEqual(g['stat']['value'], '$45,000,000')
        blob = json.dumps(g)
        self.assertNotIn('jane.doe', blob); self.assertNotIn('555', blob)
        self.assertEqual(g['soWhat']['watch'], 'Applications due Dec 1, 2026 on Grants.gov')
        self.assertEqual(V.check_item(g, require_link=True), [])

    def test_funding_deadline_shows_in_upcoming(self):
        js = open(os.path.join(ROOT, 'www', 'js', 'app.js')).read()
        self.assertRegex(js, r"DL_TYPES\s*=\s*\{[^}]*funding")


class USGS(unittest.TestCase):
    def test_rare_earths(self):
        p = I.parse_mcs(open(os.path.join(ROOT, 'tests', 'fixtures', 'mcs2026-rare-earths.txt')).read(), 'Rare earths', I.USGS_MINERALS[2][3])
        self.assertEqual((p['world2024'], p['world2025']), (380000, 390000))
        self.assertEqual(p['top'], ('China', 270000))
        self.assertEqual(p['price'], [92, 124, 75, 55, 69])
        c = I.usgs_card('rare-earths', 'usgs-ree', 'Rare earths', p, I.USGS_MINERALS[2][4])
        self.assertEqual(c['value'], '390,000 t'); self.assertIn('China 69%', c['change'])
        self.assertEqual(c['license'], 'Public domain (US government work)')

    def test_lithium(self):
        p = I.parse_mcs(open(os.path.join(ROOT, 'tests', 'fixtures', 'mcs2026-lithium.txt')).read(), 'Lithium', I.USGS_MINERALS[0][3])
        self.assertEqual(p['world2025'], 290000); self.assertEqual(p['top'], ('Australia', 92000))
        self.assertEqual(p['price'], [11700, 63700, 39000, 11800, 9000])

    def test_card_rules_prefer_headline(self):
        cards = [{'id': 'usgs-ree'}, {'id': 'wb-nickel'}, {'id': 'usgs-lithium'}]
        it = item(title='Canada backs a lithium mine road', summary='Lithium access road funding' + 'x' * 60, body='Nickel and rare earth deposits nearby. ' + BODY)
        self.assertEqual(V.attach_card(it, cards, today=datetime.date(2026, 10, 30))['id'], 'usgs-lithium')


class TopicDesks(unittest.TestCase):
    """Week 4: each topic desk leads with real official data, and the redesign adds no colors, network calls or SDKs."""
    CARDS = json.load(open(os.path.join(ROOT, 'content', 'datacards.json')))['cards']
    FEED = json.load(open(os.path.join(ROOT, 'www', 'data', 'feed.json')))
    JS = open(os.path.join(ROOT, 'www', 'js', 'app.js')).read()

    def test_desk_cards_mapping(self):
        out = {c['id']: c['desks'] for c in V.desk_cards(self.CARDS)}
        self.assertEqual(out, {'nsidc-ice': ['arctic'], 'wb-copper': ['minerals'], 'wb-nickel': ['minerals'], 'wb-aluminum': ['minerals'], 'bis-rules': ['ai', 'geo']})

    def test_desk_cards_drop_unsourced_and_insecure(self):
        good = dict(self.CARDS[0])
        cards = [dict(good, source=''), dict(good, id='wb-copper', asOfLabel=''), dict(good, id='bis-rules', url='http://x.example'), 'junk', None]
        self.assertEqual(V.desk_cards(cards), [])
        self.assertEqual(V.desk_cards([]), [])

    def test_published_desk_cards_cite_source_and_date(self):
        dc = self.FEED['dataCards']
        for c in dc:
            for k in ('title', 'value', 'source', 'asOfLabel'): self.assertTrue(str(c.get(k) or '').strip(), (c['id'], k))
            self.assertRegex(c['url'], r'^https://')
        for t in ('arctic', 'minerals', 'ai'): self.assertTrue(any(t in c['desks'] for c in dc), t)

    def test_desk_card_values_come_from_the_official_pull(self):
        by = {c['id']: c for c in self.CARDS}
        for c in self.FEED['dataCards']:
            for k in ('value', 'unit', 'change', 'series', 'asOfLabel', 'source', 'license', 'url'): self.assertEqual(c.get(k), by[c['id']].get(k), (c['id'], k))

    def test_app_mapping_matches_pipeline(self):
        m = re.search(r"var DESK_FALLBACK = (\{.*?\});", self.JS).group(1)
        app = json.loads(re.sub(r"(\w+):", r'"\1":', m.replace("'", '"')))
        self.assertEqual(app, V.DESK_CARDS)

    def test_focus_lines_are_short_and_have_no_em_dash(self):
        m = re.search(r"var DESK_FOCUS = \{(.*?)\};", self.JS, re.S).group(1)
        lines = dict(re.findall(r"(\w+): '([^']+)'", m))
        self.assertEqual(set(lines), {'arctic', 'ai', 'minerals', 'geo'})
        for v in lines.values(): self.assertLessEqual(len(v), 60); self.assertNotIn('\u2014', v)
        self.assertEqual(lines['arctic'], 'Sovereignty, shipping and subsea infrastructure')

    def test_no_em_dash_in_app_copy(self):
        for f in ('www/js/app.js', 'www/index.html'):
            t = open(os.path.join(ROOT, f)).read()
            self.assertNotIn('\u2014', t, f); self.assertNotIn('\\u2014', t, f)

    def test_for_you_label_replaces_all(self):
        self.assertIn("{ id: 'all', label: 'For you'", self.JS)
        self.assertNotIn("label: 'All' }", self.JS)

    def test_week4_css_adds_no_colors(self):
        css = open(os.path.join(ROOT, 'www', 'css', 'app.css')).read()
        w4 = css.split('/* Week 4:')[1]
        self.assertEqual(re.findall(r'#[0-9A-Fa-f]{3,8}\b', w4), [])
        self.assertEqual(re.findall(r'(?i)\b(rgba?|hsla?)\(', w4), [])
        self.assertEqual(re.findall(r'(?i):\s*(white|black|red|green|blue|orange|yellow|gray|grey)\b', w4), [])
        self.assertEqual(sorted(set(re.findall(r'#[0-9A-Fa-f]{3,8}\b', css))), sorted(set(re.findall(r'#[0-9A-Fa-f]{3,8}\b', css.split('/* Week 4:')[0]))))

    def test_no_new_network_calls_permissions_or_sdks(self):
        self.assertEqual(len(re.findall(r'\bfetch\(', self.JS)), 2)  # the bundled feed and the existing remote feed only
        self.assertNotRegex(self.JS, r'XMLHttpRequest|sendBeacon|WebSocket|analytics|gtag|firebase|mixpanel|segment\.io')
        pkg = json.load(open(os.path.join(ROOT, 'package.json')))
        self.assertEqual(sorted(pkg['dependencies']), ['@capacitor/android', '@capacitor/app', '@capacitor/browser', '@capacitor/core', '@capacitor/haptics', '@capacitor/ios',
                         '@capacitor/local-notifications', '@capacitor/network', '@capacitor/preferences', '@capacitor/share', '@capacitor/splash-screen', '@capacitor/status-bar'])
        self.assertIn("store.set('vx.follow'", self.JS)  # followed topics are stored on the device


if __name__ == '__main__':
    unittest.main(verbosity=1)
