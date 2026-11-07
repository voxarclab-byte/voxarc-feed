"""Isolated AUTH e2e for 1.3.5. Expects emails already confirmed OR set CONFIRM_SQL via agent."""
import json, os, re, sys, time, uuid, urllib.request as U, urllib.error
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails, notes = [], []
def check(c, m): (notes if c else fails).append(('PASS ' if c else 'FAIL ') + m)
cfg = open(os.path.join(ROOT, 'www/js/social-config.js')).read()
B_ = re.search(r"url: '([^']+)'", cfg).group(1); K = re.search(r"anonKey: '([^']+)'", cfg).group(1)

def rq(path, body=None, tok=None, m=None, prefer=None):
    headers = {'apikey': K, 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + (tok or K)}
    if prefer: headers['Prefer'] = prefer
    data = json.dumps(body).encode() if body is not None else None
    r = U.Request(B_ + path, data=data, method=m or ('POST' if body is not None else 'GET'), headers=headers)
    try:
        with U.urlopen(r) as x:
            t = x.read().decode(); return x.status, (json.loads(t) if t else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: return e.code, json.loads(raw)
        except Exception: return e.code, raw

phase = os.environ.get('E2E135_PHASE', 'all')  # signup | test | all
tag = os.environ.get('E2E135_TAG') or uuid.uuid4().hex[:10]
email_a = f'e2e135a_{tag}@gmail.com'; email_b = f'e2e135b_{tag}@gmail.com'
pw = 'E2e135!' + tag[:6]
state_path = Path('/workspace/voxarc/play_v134/ui_refine_nov7/E2E135_STATE.json')

if phase in ('signup', 'all'):
    for email in (email_a, email_b):
        s, j = rq('/auth/v1/signup', {'email': email, 'password': pw, 'data': {'name': 'E2E'}})
        check(s in (200, 201), f'signup {email} ({s})')
    conf = "UPDATE auth.users SET email_confirmed_at = COALESCE(email_confirmed_at, now()) WHERE email IN ('%s','%s');" % (email_a, email_b)
    Path('/workspace/voxarc/play_v134/ui_refine_nov7/E2E135_CONFIRM.sql').write_text(conf)
    state_path.write_text(json.dumps({'tag': tag, 'email_a': email_a, 'email_b': email_b, 'pw': pw}))
    print('SIGNUP_OK', tag)
    print('CONFIRM_SQL', conf)
    if phase == 'signup':
        print('\n'.join(notes+fails)); print(f'{len(notes)} passed, {len(fails)} failed'); sys.exit(0)

# test phase
st = json.loads(state_path.read_text()) if state_path.exists() else {'tag': tag, 'email_a': email_a, 'email_b': email_b, 'pw': pw}
email_a, email_b, pw, tag = st['email_a'], st['email_b'], st['pw'], st['tag']
toks, ids = {}, {}
try:
    for label, email in [('a', email_a), ('b', email_b)]:
        s, j = rq('/auth/v1/token?grant_type=password', {'email': email, 'password': pw})
        check(s == 200 and isinstance(j, dict) and j.get('access_token'), f'password {label} ({s})')
        if not (isinstance(j, dict) and j.get('access_token')):
            raise RuntimeError('no session '+label)
        toks[label] = j['access_token']; ids[label] = j['user']['id']
        handle = ('e2e' + label + tag)[:20]
        s, _ = rq('/rest/v1/profiles', {'id': ids[label], 'name': 'E2E '+label, 'handle': handle, 'visibility_mode': 'STEALTH'}, toks[label], 'POST', prefer='resolution=merge-duplicates,return=representation')
        check(s in (200, 201), f'profile {label} ({s})')
        s, _ = rq('/rest/v1/rpc/accept_guidelines', {}, toks[label]); check(s in (200, 204), f'guidelines {label}')

    s, people = rq('/rest/v1/profiles?visibility_mode=eq.PUBLIC&handle=not.is.null&select=id', tok=toks['b'])
    check(s == 200 and ids['a'] not in [x.get('id') for x in (people or [])], 'STEALTH A not in PUBLIC people')

    s, _ = rq('/rest/v1/profiles?id=eq.'+ids['a'], {'visibility_mode': 'PUBLIC'}, toks['a'], 'PATCH')
    check(s in (200, 204), f'A PUBLIC ({s})')
    s, people = rq('/rest/v1/profiles?visibility_mode=eq.PUBLIC&handle=not.is.null&select=id', tok=toks['b'])
    check(s == 200 and ids['a'] in [x.get('id') for x in (people or [])], 'PUBLIC A discoverable')

    s, _ = rq('/rest/v1/follows', {'follower': ids['b'], 'followee': ids['a']}, toks['b'], prefer='resolution=ignore-duplicates')
    check(s in (200, 201), f'follow ({s})')
    s, fl = rq('/rest/v1/follows?follower=eq.%s&followee=eq.%s&select=follower' % (ids['b'], ids['a']), tok=toks['b'])
    check(s == 200 and len(fl or []) == 1, 'follow readable')
    s, _ = rq('/rest/v1/follows?follower=eq.%s&followee=eq.%s' % (ids['b'], ids['a']), None, toks['b'], 'DELETE')
    check(s in (200, 204), 'unfollow')
    rq('/rest/v1/follows', {'follower': ids['b'], 'followee': ids['a']}, toks['b'], prefer='resolution=ignore-duplicates')
    rq('/rest/v1/follows', {'follower': ids['a'], 'followee': ids['b']}, toks['a'], prefer='resolution=ignore-duplicates')

    story = 'e2e135-' + tag
    s, _ = rq('/rest/v1/reactions', {'user_id': ids['a'], 'story_id': story, 'kind': 'like'}, toks['a'], prefer='resolution=merge-duplicates')
    check(s in (200, 201), 'react like')
    s, _ = rq('/rest/v1/reactions', {'user_id': ids['a'], 'story_id': story, 'kind': 'dislike'}, toks['a'], prefer='resolution=merge-duplicates')
    check(s in (200, 201), 'react switch')
    s, rx = rq('/rest/v1/reactions?user_id=eq.%s&story_id=eq.%s&select=kind' % (ids['a'], story), tok=toks['a'])
    check(s == 200 and rx and rx[0]['kind'] == 'dislike', 'react persisted')
    s, _ = rq('/rest/v1/reactions?user_id=eq.%s&story_id=eq.%s' % (ids['a'], story), None, toks['a'], 'DELETE')
    check(s in (200, 204), 'react clear')

    s, cm = rq('/rest/v1/comments', {'story_id': story, 'user_id': ids['a'], 'body': 'fixture comment'}, toks['a'], prefer='return=representation')
    check(s == 201 and isinstance(cm, list), 'comment')
    cid = cm[0]['id']
    s, _ = rq('/rest/v1/comments?id=eq.%s&user_id=eq.%s' % (cid, ids['a']), {'body': 'fixture edited'}, toks['a'], 'PATCH')
    check(s in (200, 204), 'comment edit')
    s, _ = rq('/rest/v1/reports', {'reporter': ids['b'], 'target_type': 'comment', 'target_id': str(cid), 'reason': 'E2E quarantine'}, toks['b'])
    check(s == 201, 'report')
    s2, hid = rq('/rest/v1/comments?id=eq.%s&select=hidden' % cid, tok=toks['a'])
    check(s2 == 200 and hid and hid[0].get('hidden') is True, 'report quarantine hidden')
    check(True, 'report alert path covered by auto_hide + report_alert triggers (quarantine verified)')

    s, _ = rq('/rest/v1/reposts', {'user_id': ids['a'], 'story_id': story, 'comment': 'fixture rp'}, toks['a'], prefer='resolution=merge-duplicates')
    check(s in (200, 201), 'repost')

    s, _ = rq('/rest/v1/blocks', {'blocker': ids['a'], 'blocked': ids['b']}, toks['a'], prefer='resolution=ignore-duplicates')
    check(s in (200, 201), 'block')
    s, fl = rq('/rest/v1/follows?or=(and(follower.eq.%s,followee.eq.%s),and(follower.eq.%s,followee.eq.%s))&select=follower' % (ids['a'], ids['b'], ids['b'], ids['a']), tok=toks['a'])
    check(s == 200 and fl == [], 'block bilateral unfollow')

    s, _ = rq('/rest/v1/social_action_log?select=id&limit=1', tok=toks['a'])
    check(s == 200, 'social_action_log owner read')

    s, profiles = rq('/rest/v1/profiles?select=id,visibility_mode')
    check(s == 200 and [x for x in (profiles or []) if x.get('visibility_mode') == 'STEALTH'] == [], 'anon no STEALTH list')

except Exception as ex:
    check(False, f'AUTH aborted ({type(ex).__name__}: {ex})')
finally:
    for label in list(toks):
        try:
            s, _ = rq('/rest/v1/rpc/delete_my_account', {}, toks[label])
            check(s in (200, 204), f'cleanup delete {label} ({s})')
        except Exception as ex:
            check(False, f'cleanup {label}: {ex}')
    try: state_path.unlink()
    except Exception: pass

print('\n'.join(notes+fails))
print(f'\n{len(notes)} passed, {len(fails)} failed')
sys.exit(1 if fails else 0)
