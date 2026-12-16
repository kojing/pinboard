import asyncio
from playwright.async_api import async_playwright
PR = "document.getElementById('popupFrame').contentDocument.getElementById('ref-board-root').shadowRoot"
SR = "document.getElementById('mainFrame').contentDocument.getElementById('ref-board-root').shadowRoot"
async def run(pg, coop):
    ev = lambda js: pg.evaluate(js)
    await pg.click('.tab[data-tab=web]'); await pg.wait_for_timeout(300)
    if coop: await pg.check('#coop')
    else: await pg.uncheck('#coop')
    await pg.click('#bBm'); await pg.wait_for_timeout(2500)
    src = await ev(PR+".querySelector('.rb-qa-src').textContent")
    title = await ev(PR+".querySelector('.rb-in-title').value")
    n = await ev(PR+".querySelectorAll('.rb-qa-c').length"); sel = await ev(PR+".querySelectorAll('.rb-qa-c.is-on').length")
    hint = await ev(PR+".querySelector('.rb-qa-hint').textContent")
    print(('COOP ' if coop else 'opener ') + f'| src: {src[:60]} | title: {title[:30]} | cands {n} sel {sel} | {hint[:40]}')
    return sel
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width':1440,'height':1100})
        errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://localhost:8765/dist/reference-board-check.html'); await pg.wait_for_timeout(3500)
        print('patched:', await pg.evaluate("JS_PATCHED.includes('window.__RB_HASH || location.hash')") if False else '')
        await run(pg, False)
        await run(pg, True)
        ev = lambda js: pg.evaluate(js)
        await ev(PR+".querySelector('.rb-in-copy').click()")
        before = await ev(SR+".querySelector('.rb-count').textContent")
        await ev(PR+".querySelector('.rb-qa-save').click()"); await pg.wait_for_timeout(6000)
        st = await ev("(()=>{try{return "+PR+".querySelector('.rb-qa-status').textContent}catch(e){return 'closed'}})()")
        await pg.wait_for_timeout(1500)
        print('COOP save:', st, '| board', before, '->', await ev(SR+".querySelector('.rb-count').textContent"))
        print(errs)
        await b.close()
asyncio.run(main())
