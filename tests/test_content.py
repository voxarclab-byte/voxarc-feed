"""Unit tests for the Week 2 content pipeline: So what, deadlines, quality gate, primary-source parsing, data cards.
Run: python3 tests/test_content.py   (no network: every source is a fixture)"""
import datetime, io, json, os, sys, unittest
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
            legacy = not i.get('primarySource')
            self.assertEqual(V.check_item(i, require_link=not legacy), [], i['id'])
            if i.get('primarySource'): self.assertTrue(V.has_source_link(i), i['id'])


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

    def test_market_odds_stay_off_and_colors_unchanged(self):
        js = open(os.path.join(ROOT, 'www', 'js', 'app.js')).read()
        self.assertIn('flags: { marketOdds: false, marketLinkOut: false }', js)
        css = open(os.path.join(ROOT, 'www', 'css', 'app.css')).read()
        for tok in ('--bg:#0A0A0A', '--orange:#FF6B35', '--orange2:#F86812', '--panel:#151515', '--text:#F8F8F7'): self.assertIn(tok, css)
        import re
        w2 = css.split('/* Week 2:')[1]
        self.assertEqual(re.findall(r'#[0-9A-Fa-f]{3,8}\b', w2), [], 'Week 2 styles use only the existing color tokens')

    def test_no_secrets_in_content(self):
        import re
        for f in ('content/primary_items.json', 'content/datacards.json', 'www/data/feed.json'):
            s = open(os.path.join(ROOT, f)).read()
            self.assertIsNone(re.search(r'(?i)api[_-]?key=|BEGIN (?:EC |RSA )?PRIVATE KEY|ghp_[A-Za-z0-9]{20}|sk-[A-Za-z0-9]{20}', s), f)


if __name__ == '__main__':
    unittest.main(verbosity=1)
