import asyncio, sys
from playwright.async_api import async_playwright
SR = "document.getElementById('mainFrame').contentDocument.getElementById('ref-board-root').shadowRoot"
async def main(w, out):
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width':1440,'height':1000})
        await pg.goto('http://localhost:8765/dist/reference-board-check.html'); await pg.wait_for_timeout(3000)
        await pg.evaluate(f"document.getElementById('mainFrame').style.width='{w}px'"); await pg.wait_for_timeout(500)
        fr = pg.frame_locator('#mainFrame')
        for btn in ['.rb-b-opt', '.rb-b-add']:
            await fr.locator(btn).click(); await pg.wait_for_timeout(300)
            r = await pg.evaluate(f"(()=>{{const s={SR};const m=[...s.querySelectorAll('.rb-menu')].find(x=>!x.hidden).getBoundingClientRect();const a=s.querySelector('.rb-app').getBoundingClientRect();return [Math.round(m.left),Math.round(m.right),Math.round(a.left),Math.round(a.right)]}})()")
            print(w, btn, 'menu L/R', r[:2], 'board L/R', r[2:])
            bb = await pg.locator('#mainFrame').bounding_box()
            await pg.screenshot(path=f'{out}-{btn[6:]}.png', clip={'x':bb['x'],'y':bb['y'],'width':min(w,700),'height':330})
            await fr.locator(btn).click(); await pg.wait_for_timeout(200)
        await b.close()
asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 390, sys.argv[2] if len(sys.argv) > 2 else 'test/s21-menu'))
