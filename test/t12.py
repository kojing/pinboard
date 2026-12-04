import asyncio
from playwright.async_api import async_playwright
SR = "document.getElementById('mainFrame').contentDocument.getElementById('ref-board-root').shadowRoot"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width':1440,'height':1000})
        errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://localhost:8765/dist/reference-board-check.html'); await pg.wait_for_timeout(3000)
        ev = lambda js: pg.evaluate(js)
        fr = pg.frame_locator('#mainFrame')
        await fr.locator('.rb-b-opt').click(); await pg.wait_for_timeout(300)
        print('menu items:', await ev("[..."+SR+".querySelectorAll('.rb-opt-menu button')].filter(b=>!b.hidden).map(b=>b.textContent)"))
        bb = await pg.locator('#mainFrame').bounding_box(); await pg.screenshot(path='test/s19-opt.png', clip={'x':bb['x']+400,'y':bb['y'],'width':520,'height':300})
        await fr.locator('.rb-b-add').click(); await pg.wait_for_timeout(200)
        print('after add click: opt hidden', await ev(SR+".querySelector('.rb-opt-menu').hidden"), 'add hidden', await ev(SR+".querySelector('.rb-menu:not(.rb-opt-menu)').hidden"))
        await fr.locator('.rb-b-opt').click(); await pg.wait_for_timeout(200)
        await fr.locator('[data-opt=import]').click(); await pg.wait_for_timeout(300)
        print('import modal:', await ev(SR+".querySelector('.rb-mhead h3').textContent"), 'menu hidden', await ev(SR+".querySelector('.rb-opt-menu').hidden"))
        await ev(SR+".querySelector('.rb-m-cancel').click()")
        await fr.locator('.rb-b-opt').click(); await fr.locator('[data-opt=pin]').click(); await pg.wait_for_timeout(300)
        await ev(f"(()=>{{const s={SR};s.querySelector('.rb-pin-token').value='github_pat_bad_xxxxxxxxxxxxxxxxxxxxxx';s.querySelector('.rb-m-save').click()}})()"); await pg.wait_for_timeout(2500)
        await ev(SR+".querySelector('.rb-m-cancel').click()")
        print('err badge shown', not await ev(SR+".querySelector('.rb-opt-badge').hidden"), '| sub', await ev(SR+".querySelector('.rb-pin-sub').textContent"))
        await pg.screenshot(path='test/s20-badge.png', clip={'x':bb['x']+400,'y':bb['y'],'width':520,'height':120})
        print(errs)
        await b.close()
asyncio.run(main())
