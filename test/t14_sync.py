import asyncio
from playwright.async_api import async_playwright
SR = "document.getElementById('mainFrame').contentDocument.getElementById('ref-board-root').shadowRoot"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width':1440,'height':1000})
        errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        await pg.goto('http://localhost:8765/dist/reference-board-check.html'); await pg.wait_for_timeout(4000)
        ev = lambda js: pg.evaluate(js)
        cnt = lambda: ev(SR+".querySelector('.rb-count').textContent")
        toast = lambda: ev(SR+".querySelector('.rb-toast').hidden ? '' : "+SR+".querySelector('.rb-toast').textContent")
        info = lambda: ev("document.getElementById('syncInfo').textContent")
        mark = lambda: ev("window.__logMark = document.querySelectorAll('#log li').length")
        since = lambda: ev("[...document.querySelectorAll('#log li')].slice(window.__logMark).map(l=>l.textContent).filter(t=>/ボード/.test(t)).map(t=>t.replace('ボード','')).join(' | ')")
        print('1 first open (migrate):', await cnt(), '|', await toast(), '|', await info())
        print('  foot:', await ev(SR+".querySelector('.rb-foot').textContent"))
        await mark(); await pg.click('#bOpen'); await pg.wait_for_timeout(3000)
        print('2 reopen:', await cnt(), '| requests:', await since())
        await pg.click('#bOther'); await mark(); await pg.click('#bOpen'); await pg.wait_for_timeout(3500)
        print('3 other PC added:', await cnt(), '|', await toast())
        reqs = await since(); print('  requests:', reqs[:300])
        # delete one, then reopen: IDB shows deletion and remote updated
        await ev("(()=>{const s="+SR+";const c=[...s.querySelectorAll('.rb-card')].find(c=>c.getAttribute('aria-label').includes('金属'));c.click();setTimeout(()=>s.querySelector('.rb-lb [data-act=del]').click(),300)})()")
        await pg.wait_for_timeout(900); await ev(SR+".querySelector('.rb-m-ok').click()"); await pg.wait_for_timeout(2500)
        print('4 after delete:', await cnt(), '| foot', await ev(SR+".querySelector('.rb-foot').textContent"))
        await mark(); await pg.click('#bOpen'); await pg.wait_for_timeout(3000)
        print('  reopen:', await cnt(), '| requests:', await since())
        # new PC
        await pg.click('#bClearIdb'); await pg.wait_for_timeout(500); await mark(); await pg.click('#bOpen'); await pg.wait_for_timeout(1000)
        print('5 new PC status:', await ev(SR+".querySelector('.rb-status').textContent"))
        await pg.wait_for_timeout(3000); print('  after:', await cnt())
        # conflict: other PC adds while this PC deletes without having refreshed
        await pg.click('#bOther')
        await ev("(()=>{const s="+SR+";const c=[...s.querySelectorAll('.rb-card')].find(c=>c.getAttribute('aria-label').includes('ガラス'));c.click();setTimeout(()=>s.querySelector('.rb-lb [data-act=del]').click(),300)})()")
        await pg.wait_for_timeout(900); await ev(SR+".querySelector('.rb-m-ok').click()"); await pg.wait_for_timeout(3500)
        print('6 conflict merge:', await cnt(), '| has other2', await ev("[..."+SR+".querySelectorAll('.rb-card')].some(c=>c.getAttribute('aria-label').includes('別の PC で追加 2'))"), '| has glass', await ev("[..."+SR+".querySelectorAll('.rb-card')].some(c=>c.getAttribute('aria-label').includes('ガラス'))"))
        await pg.click('#bClearIdb'); await pg.wait_for_timeout(300); await pg.click('#bOpen'); await pg.wait_for_timeout(4000)
        print('  remote truth:', await cnt(), '| other2', await ev("[..."+SR+".querySelectorAll('.rb-card')].some(c=>c.getAttribute('aria-label').includes('別の PC で追加 2'))"), '| glass', await ev("[..."+SR+".querySelectorAll('.rb-card')].some(c=>c.getAttribute('aria-label').includes('ガラス'))"))
        # legacy cleanup
        await pg.frame_locator('#mainFrame').locator('.rb-b-opt').click(); await pg.wait_for_timeout(200)
        print('7 legacy menu visible:', not await ev(SR+".querySelector('[data-opt=legacy]').hidden"))
        await ev(SR+".querySelector('[data-opt=legacy]').click()"); await pg.wait_for_timeout(300)
        await ev(SR+".querySelector('.rb-m-ok').click()"); await pg.wait_for_timeout(2000)
        print('  ', await toast(), '|', await info())
        await pg.click('#bOpen'); await pg.wait_for_timeout(3000)
        print('  after cleanup reopen:', await cnt(), '| menu hidden', await ev(SR+".querySelector('[data-opt=legacy]').hidden"))
        # viewer
        await pg.select_option('#selUser','someone'); await pg.wait_for_timeout(3000)
        print('8 viewer:', await cnt())
        print(errs[:5])
        await b.close()
asyncio.run(main())
