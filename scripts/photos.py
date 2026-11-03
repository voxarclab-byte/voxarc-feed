"""Assign a bundled real photo (www/img/photos, credits.json) to each story by keyword, then topic. Used by build_signals.apply."""
import json, os, re
CRED = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'www', 'img', 'photos', 'credits.json')))['photos']
RULES = [(r'polar bear|walrus', 'arctic-polar-bear'), (r'seabed|offshore mineral|lease sale|nodule|american samoa', 'minerals-seabed'),
 (r'greenland', 'arctic-greenland'), (r'nunavut|iqaluit|cruise|housing|food insecur', 'arctic-nunavut'), (r'alaska|north slope|prudhoe', 'arctic-port'),
 (r'icebreaker|northern sea route|arctic route|strait|passage|vanguard|arctic security', 'arctic-icebreaker'),
 (r'lithium', 'minerals-lithium'), (r'rare earth|yttrium|gallium|germanium|magnet|antimony', 'minerals-rare-earth'), (r'nickel|thompson', 'minerals-nickel'),
 (r'hormuz|\boil\b|lng|gas storage|commodity war', 'geo-tanker'), (r'grid|power demand|electricity|ofgem|nerc', 'grid-power'),
 (r'supercomput|compute|sovereign', 'ai-supercomputer'), (r'data cent|waste heat|kilowatt', 'ai-datacenter'),
 (r'semiconductor|chip|export control|technolog|helium|outbound investment', 'ai-chip'),
 (r'copper|tariff|import|uflpa|forced labor|trade', 'geo-port'), (r'mine|mining|mineral|raw material|midstream|fund', 'minerals-openpit'),
 (r'\beu\b|european|brussels|council (decision|regulation)', 'geo-eu'), (r'congress|federal|washington|u\.s\.|us states|states pass', 'geo-capitol')]
TOPIC = {'arctic': 'arctic-sea-ice', 'ai': 'ai-datacenter', 'minerals': 'minerals-openpit', 'geo': 'geo-capitol'}
def photo_for(i):
    t = ' '.join([i.get('title', ''), i.get('summary', ''), i.get('kicker', '')]).lower()
    k = next((k for rx, k in RULES if re.search(rx, t) and k in CRED), None) or TOPIC.get((i.get('topics') or ['geo'])[0], 'geo-capitol')
    c = CRED[k]
    return {'src': c['file'], 'credit': 'Photo: ' + (c['author'] or 'Wikimedia Commons') + ', ' + c['license'], 'url': c['sourceUrl'], 'key': k}
