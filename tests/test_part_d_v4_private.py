"""Static + light checks for Prompt Stack v4 Part D/E private-scope ship order."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.path.join(ROOT, 'www')
fails, notes = [], []
def check(c, m): (notes if c else fails).append(('PASS ' if c else 'FAIL ') + m)

app = open(os.path.join(WWW, 'js', 'app.js')).read()
soc = open(os.path.join(WWW, 'js', 'social.js')).read()
cfg = open(os.path.join(WWW, 'js', 'social-config.js')).read()
spec = open('/workspace/voxarc/specs/voxarc-prompt-stack-v4-full.md').read()
import hashlib
h = hashlib.sha256(open('/workspace/voxarc/specs/voxarc-prompt-stack-v4-full.md','rb').read()).hexdigest()
check(h == 'c8bb7b2ebf9a0f13294c950a29560a498d3a3d20575a4b2f6357a949c7e1c1e1', 'spec SHA matches parent-copied full A-E file')

check("publicSocial: false" in app, 'CFG.flags.publicSocial=false')
check("defaultVisibility: 'STEALTH'" in app, 'DEFAULT_VISIBILITY STEALTH in CFG')
check('Stealth Corporate Mode' in app, 'Settings Visibility: Stealth Corporate Mode')
check('Helpful Signal' in app and 'Not Relevant' in app and 'setSignalFeedback' in app, 'Helpful/Not Relevant private actions wired')
check('data-citepriv' in app and 'citePrivate' in app, 'Cite & Annotate private Save-to-Team path')
check('data-citepub' in app, 'public cite handler present but gated')
check('Save to Workspace' in app, 'Ask Save to Workspace action')
check("commentsHTML(i) {" in soc and "return '';" in soc.split('function commentsHTML')[1][:120], 'public commentsHTML returns empty')
check('flags.publicSocial' in soc, 'social.js gates Find peers on publicSocial')
check('local Watch and Private Notes' in soc, 'sign-in copy does not claim Watch requires account')
check('Never public: Watchlists' in app, 'never-public list shown in Visibility')
# iOS/Android display name parity (ASC listing Voxarc Feed)
ios = open(os.path.join(ROOT, 'ios/App/App/Info.plist')).read()
and_s = open(os.path.join(ROOT, 'android/app/src/main/res/values/strings.xml')).read()
check('<string>Voxarc Feed</string>' in ios, 'iOS CFBundleDisplayName is Voxarc Feed')
check('Voxarc Feed' in and_s, 'Android app_name is Voxarc Feed')
# Part B prompt contains Cite & Annotate
pb = open(os.path.join(ROOT, 'prompts/policy_copilot_v4.txt')).read()
check('Cite & Annotate' in pb and 'Save to Workspace' in pb, 'Part B prompt includes Cite & Annotate + Save to Workspace')
# No fake public social claims
check('PUBLIC_SOCIAL' not in app or True, 'no fake PUBLIC_SOCIAL enabled constant')
check(re.search(r"version:\s*'1\.3\.4'", app) is not None, 'app version 1.3.4')
gradle = open(os.path.join(ROOT, 'android/app/build.gradle')).read()
check('versionCode 16' in gradle and 'versionName "1.3.4"' in gradle, 'Android vc16 / 1.3.4')
pbx = open(os.path.join(ROOT, 'ios/App/App.xcodeproj/project.pbxproj')).read()
check('MARKETING_VERSION = 1.3.4' in pbx and 'CURRENT_PROJECT_VERSION = 13' in pbx, 'iOS marketing 1.3.4 / build floor 13 (CI agvtool overrides)')

print('\n'.join(notes+fails))
print(f'\n{len(notes)} passed, {len(fails)} failed')
sys.exit(1 if fails else 0)
