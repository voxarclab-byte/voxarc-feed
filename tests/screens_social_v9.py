"""1.2.0 accounts and social screens (demo backend). Usage: screens_social_v9.py OUT [WWW_DIR]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app_social_v9'
import e2e_harness as H
if len(sys.argv) > 2: H.WWW = sys.argv[2]
from playwright.sync_api import sync_playwright
os.makedirs(OUT, exist_ok=True)
def shot(pg, n): pg.evaluate("document.getElementById('toast').classList.remove('show')"); pg.wait_for_timeout(450); p = os.path.join(OUT, n); pg.screenshot(path=p); print(p)
def sx(pg, sel): pg.locator(sel).first.click(); pg.wait_for_timeout(400)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3, 'timezone_id': 'America/Toronto'}, init="localStorage.setItem('vx.tipSignals','1');")
    pg.wait_for_timeout(1200)
    card = pg.locator('#main .card:has([data-repost])').first
    pg.evaluate("var a=document.querySelector('#main .arow'); a.closest('[data-open]').scrollIntoView({block:'start'}); document.getElementById('main').scrollTop-=70"); shot(pg, '01_card_action_row.png'); card = pg.locator('#main .arow').first.locator('xpath=..')
    card.screenshot(path=os.path.join(OUT, '02_card_action_row_closeup.png'))
    pg.evaluate("document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(400); shot(pg, '03_settings_signed_out.png')
    sx(pg, '[data-sx=signin]'); shot(pg, '04_sign_in.png')
    sx(pg, '[data-sx=google]'); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#sxPh') && (document.querySelector('#sxPh').value='ram_voxarc')")
    if pg.locator('[data-sx=saveprofile]').count(): sx(pg, '[data-sx=saveprofile]')
    sx(pg, '.cell[data-sx=profile]'); shot(pg, '05_my_profile.png')
    pg.evaluate("window.__vx.closeSheet(); window.__vx.render()"); pg.wait_for_timeout(300); shot(pg, '06_settings_signed_in.png')
    pg.evaluate("document.querySelector('[data-tab=feed]').click()"); pg.wait_for_timeout(300)
    pg.locator('#main .card .open').first.click(); pg.wait_for_timeout(900)
    pg.evaluate("var s=document.getElementById('rscroll'); s.scrollTop=s.scrollHeight"); pg.wait_for_timeout(300)
    pg.fill('#sxCm', 'The consultation closes soon. Worth a submission from northern operators.'); sx(pg, '[data-sx=post]')
    pg.wait_for_timeout(600); pg.locator('.sx-cm').scroll_into_view_if_needed(); pg.evaluate("document.querySelector('.sx-cm').scrollIntoView({block:'start'})"); shot(pg, '07_comments.png')
    sx(pg, '.sx-c [data-sx=profile][data-id=u1]'); shot(pg, '08_other_profile_follow.png')
    sx(pg, '[data-sx=follow]'); shot(pg, '09_following.png')
    sx(pg, '[data-sx=list][data-k=followers]'); shot(pg, '10_followers_list.png')
    sx(pg, '#sheet [data-sx=profile][data-id=u1]'); sx(pg, '#sheet [data-sx=report]'); shot(pg, '11_report_user.png')
    pg.evaluate("window.__vx.closeSheet()"); sx(pg, '[data-sx=cmenu]'); shot(pg, '12_comment_menu_report_block.png')
    sx(pg, '#sheet [data-sx=block]'); shot(pg, '13_block_confirm.png')
    pg.evaluate("window.__vx.closeSheet()"); pg.locator('#sheet').wait_for(state='hidden')
    pg.evaluate("document.querySelector('[data-repost]').click()"); pg.wait_for_timeout(300); pg.fill('#repc', 'Key read for Arctic shipping.'); shot(pg, '14_repost_sheet.png')
    pg.evaluate("window.__vx.closeSheet(); document.querySelector('[data-back]').click()"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(300); sx(pg, '.cell[data-sx=delete]'); shot(pg, '15_delete_account.png')
    print('errors:', errs); c.close(); b.close()
