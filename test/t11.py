import asyncio
from playwright.async_api import async_playwright
FD = "document.getElementById('mainFrame').contentDocument"
SR = FD + ".getElementById('ref-board-root').shadowRoot"
PD = "document.getElementById('popupFrame').contentDocument"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width':1440,'height':1000})
        errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://localhost:8765/dist/reference-board-check.html'); await pg.wait_for_timeout(3000)
        ev = lambda js: pg.evaluate(js)
        print('board icon links:', await ev(f"[...{FD}.querySelectorAll('link[rel~=icon]')].map(l=>l.id+' '+l.type+' '+l.href.slice(0,40))"))
        print('bm button text:', repr(await ev(SR+".querySelector('.rb-b-bm').textContent")), 'label', await ev(SR+".querySelector('.rb-b-bm').getAttribute('aria-label')"), 'w', await ev(SR+".querySelector('.rb-b-bm').getBoundingClientRect().width"))
        bb = await pg.locator('#mainFrame').bounding_box(); await pg.screenshot(path='test/s18-bar.png', clip={'x':bb['x'],'y':bb['y'],'width':900,'height':110})
        await ev(SR+".querySelector('.rb-b-bm').click()"); await pg.wait_for_timeout(300)
        print('bm modal:', await ev(SR+".querySelector('.rb-mhead h3').textContent"))
        await ev(SR+".querySelector('.rb-m-cancel').click()")
        await pg.click('.tab[data-tab=web]'); await pg.wait_for_timeout(300); await pg.click('#bBm'); await pg.wait_for_timeout(2500)
        print('popup icon:', await ev(f"[...{PD}.querySelectorAll('link[rel~=icon]')].map(l=>decodeURIComponent(l.href).includes('circle'))"), await ev(PD+".title"))
        print(errs)
        await b.close()
asyncio.run(main())
