"""Tager installationsguidens billeder i en lokal TEST-Home Assistant med opdigtede børn (aldrig rigtige data).
Kør: H tools/guide_billeder.py <url> <login-fil med 'bruger:'/'adgangskode:'> [panel|intra]   → docs/billeder/guide/*.png
"panel" tager kun panelbillederne (PHome Aula henter fremmøde/ferie først 90 s efter opsætningen).
Det, man skal trykke på, får en rød ramme."""
import asyncio
import pathlib
import sys

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

UD = pathlib.Path(__file__).resolve().parents[1] / "docs" / "billeder" / "guide"
UD.mkdir(parents=True, exist_ok=True)
URL = sys.argv[1].rstrip("/")
LOGIN = dict(l.split(": ", 1) for l in pathlib.Path(sys.argv[2]).read_text(encoding="utf-8").splitlines() if ": " in l)
RAMME = 5
KUN_PANEL = sys.argv[3:] == ["panel"]
KUN_INTRA = sys.argv[3:] == ["intra"]  # kun ForældreIntra-trinnet (kræver en opsat PHome Aula)


async def billede(side, navn: str, *mark) -> None:
    """Skærmbillede + rød ramme om hvert markeret element."""
    await side.wait_for_timeout(900)
    sti = UD / f"{navn}.png"
    await side.screenshot(path=str(sti))
    if mark:
        im = Image.open(sti).convert("RGB")
        d = ImageDraw.Draw(im)
        for m in mark:
            b = await m.bounding_box()
            if b:
                d.rounded_rectangle([b["x"] - 6, b["y"] - 6, b["x"] + b["width"] + 6, b["y"] + b["height"] + 6], radius=10,
                                    outline=(230, 30, 30), width=RAMME)
        im.save(sti, optimize=True)
    print("gemt", sti.name)


async def main() -> None:
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True)
        side = await b.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1, locale="da-DK")
        await side.goto(URL + "/")
        await side.fill("input[name=username]", LOGIN["bruger"])
        await side.fill("input[name=password]", LOGIN["adgangskode"])
        await side.keyboard.press("Enter")
        await side.wait_for_url("**/home/**", timeout=30000)

        if KUN_PANEL:
            await panel(side)
            return await b.close()
        if KUN_INTRA:
            await intra(side)
            return await b.close()

        # en tidligere prøve-opsætning fjernes, så guiden starter fra nul (kun i test-HA'en)
        await side.evaluate("""async () => {
            const t = JSON.parse(localStorage.hassTokens).access_token, h = {Authorization: "Bearer " + t};
            const e = await (await fetch("/api/config/config_entries/entry", {headers: h})).json();
            for (const x of e.filter(x => x.domain === "phome_aula"))
                await fetch("/api/config/config_entries/entry/" + x.entry_id, {method: "DELETE", headers: h});
        }""")

        # 1: Indstillinger → Enheder og tjenester → Tilføj integration
        await side.goto(URL + "/config/integrations/dashboard")
        knap = side.get_by_role("button", name="Tilføj integration")
        await knap.wait_for()
        bekraeft = side.get_by_role("button", name="Bekræft")  # test-HA'ens portskift (8124) – vises ikke hos brugerne
        await side.wait_for_timeout(1500)
        if await bekraeft.count():
            await bekraeft.first.click()
            await side.wait_for_timeout(800)
        await billede(side, "01-tilfoej-integration", knap)

        # 2: søg PHome Aula
        await knap.click()
        soeg = side.get_by_placeholder("Søg efter et mærkenavn")
        await soeg.wait_for(timeout=30000)  # listen over integrationer skal være hentet, før der skrives
        await side.wait_for_timeout(1500)
        await soeg.click()
        await side.keyboard.type("PHome Aula", delay=40)
        fund = side.get_by_text("PHome Aula", exact=True).last
        await fund.wait_for()
        await billede(side, "02-soeg-phome-aula", fund)

        # 3–4: opsætningen
        await fund.click()
        await system_trin(side, "02b-skolens-system")
        await side.get_by_text("Funktioner", exact=False).first.wait_for(timeout=30000)
        await billede(side, "03-opsaetning-top")
        await side.mouse.move(640, 400)
        for _ in range(12):
            await side.mouse.wheel(0, 400)
        send = side.get_by_role("button", name="Næste").or_(side.get_by_role("button", name="Indsend")).first
        await billede(side, "04-opsaetning-bund", send)

        # 5: institutionen på kortet
        await send.click()
        await side.get_by_text("Hvor ligger institutionen", exact=False).wait_for(timeout=40000)
        await side.wait_for_timeout(2500)  # kortfliser
        await billede(side, "05-institution-paa-kort")
        for _ in range(8):
            await side.mouse.wheel(0, 400)
        send = side.get_by_role("button", name="Indsend").or_(side.get_by_role("button", name="Næste")).first
        await send.click()
        await side.wait_for_timeout(2500)
        await billede(side, "06-faerdig")
        luk = side.get_by_role("button", name="Afslut").or_(side.get_by_role("button", name="Luk")).first
        if await luk.count():
            await luk.click()

        # 7–8: integrationens side – tandhjulet (Konfigurer) retter alt bagefter
        await side.goto(URL + "/config/integrations/integration/phome_aula")
        tand = side.locator("ha-config-entry-row ha-icon-button[slot=end]").first
        await tand.wait_for()
        await billede(side, "07-konfigurer", tand)
        await tand.click()
        await system_trin(side)
        await side.get_by_text("Funktioner", exact=False).first.wait_for(timeout=30000)
        await billede(side, "08-indstillinger")
        # 11: trinnet Delebørn (videre med Næste/Indsend uden ændringer, til trinnet vises; gemmes ikke)
        for _ in range(4):
            if await side.get_by_text("Delebørn", exact=False).count():
                break
            for _ in range(12):
                await side.mouse.wheel(0, 400)
            await side.get_by_role("button", name="Næste").or_(side.get_by_role("button", name="Indsend")).first.click()
            await side.wait_for_timeout(2500)
        await side.get_by_text("Delebørn", exact=False).first.wait_for(timeout=30000)
        await billede(side, "11-deleboern")
        await side.keyboard.press("Escape")

        await side.wait_for_timeout(95000)  # PHome Aula henter fremmøde/ferie 90 s efter start
        await panel(side)
        await b.close()


async def system_trin(side, navn: str = "") -> None:
    """Første trin: skolens system (Aula, ForældreIntra eller begge) – standard Aula, videre med Næste."""
    await side.get_by_text("Hvilket system bruger skolen", exact=False).first.wait_for(timeout=30000)
    naeste = side.get_by_role("button", name="Næste").or_(side.get_by_role("button", name="Indsend")).first
    if navn:
        await billede(side, navn, naeste)
    await naeste.click()


async def intra(side) -> None:
    """12: ForældreIntra-trinnet (tandhjulet → sæt flueben ved ForældreIntra → Indsend). Intet udfyldes eller gemmes."""
    await side.goto(URL + "/config/integrations/integration/phome_aula")
    tand = side.locator("ha-config-entry-row ha-icon-button[slot=end]").first
    await tand.wait_for()
    await tand.click()
    await side.get_by_text("Hvilket system bruger skolen", exact=False).first.wait_for(timeout=30000)
    fi = side.get_by_text("ForældreIntra (eksperimentel", exact=False).first
    await fi.click()
    await side.get_by_role("button", name="Næste").or_(side.get_by_role("button", name="Indsend")).first.click()
    await side.get_by_text("Skolens adresse", exact=False).first.wait_for(timeout=30000)
    await billede(side, "12-foraeldreintra", side.get_by_role("button", name="Indsend").first)
    await side.keyboard.press("Escape")


async def panel(side) -> None:
    """9–10: sidepanelet Aula."""
    await side.goto(URL + "/phome-aula")
    await side.wait_for_timeout(5000)
    await billede(side, "09-panel-aula", side.locator("ha-sidebar a[href='/phome-aula']").first)
    hoejde = await side.evaluate("""() => { let m = 0; const f = r => { for (const e of r.querySelectorAll('*')) {
        m = Math.max(m, e.getBoundingClientRect().bottom); if (e.shadowRoot) f(e.shadowRoot); } }; f(document); return m; }""")
    await side.set_viewport_size({"width": 1280, "height": int(min(max(hoejde, 800), 3000))})
    await side.wait_for_timeout(1500)
    await billede(side, "10-panel-hele")


asyncio.run(main())
