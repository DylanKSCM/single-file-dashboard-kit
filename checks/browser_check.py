"""Optional: open the demo pages from file:// in a real headless browser and use them.

    pip install playwright
    python checks/browser_check.py              checks only
    python checks/browser_check.py --shots      also rewrite screenshots/

Uses the Chrome already installed on the machine (set BROWSER_CHANNEL=msedge for Edge).
Playwright starts its own browser with a temporary profile and closes only that one.
"""
import os, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skin"))
sys.dont_write_bytecode = True
import dashboard_skin as ds
from playwright.sync_api import sync_playwright

SHOTS = "--shots" in sys.argv
failed = 0


def ok(name, cond, detail=""):
    global failed
    failed += not cond
    print(("PASS  " if cond else "FAIL  ") + name + (f"  [{detail}]" if detail != "" and not cond else ""))


def open_page(ctx, path, log):
    page = ctx.new_page()
    page.on("request", lambda r: log["requests"].append(r.url) if not r.url.startswith(("file:", "data:")) else None)
    page.on("console", lambda m: log["errors"].append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: log["errors"].append(str(e)))
    page.goto(Path(path).as_uri())
    return page


# Smallest contrast between each text element's colour and the flat colour behind it, worked out by
# walking up the page and blending every translucent layer. Gradients count at their lightest and darkest stop.
CONTRAST = r"""() => {
  const px=c=>{const x=document.createElement("canvas").getContext("2d",{willReadFrequently:true});x.clearRect(0,0,1,1);x.fillStyle=c;x.fillRect(0,0,1,1);const d=x.getImageData(0,0,1,1).data;return [d[0],d[1],d[2],d[3]/255]};
  const over=(t,b)=>[0,1,2].map(i=>t[i]*t[3]+b[i]*(1-t[3])).concat(1);
  const L=c=>{const f=c.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*f[0]+.7152*f[1]+.0722*f[2]};
  const page=px(getComputedStyle(document.documentElement).getPropertyValue("--bg").trim()||"#fff"),low=[];let n=0;
  for(const el of document.querySelectorAll("body *")){
    if(!el.offsetParent||el.closest("svg,script"))continue;
    if(![...el.childNodes].some(x=>x.nodeType===3&&x.data.trim()))continue;
    const chain=[];let op=1;for(let p=el;p&&p!==document.body;p=p.parentElement){chain.push(p);op*=+getComputedStyle(p).opacity}
    let bgs=[page];
    for(const p of chain.reverse()){const s=getComputedStyle(p),m=s.backgroundImage.includes("gradient")?s.backgroundImage.match(/(?:rgba?|color)\([^)]*\)/g):null;
      const ink=p.parentElement&&p.parentElement._dashInk&&p.matches(".active,.on")?[getComputedStyle(p.parentElement._dashInk).backgroundColor]:null;
      bgs=(ink||m||[s.backgroundColor]).flatMap(c=>bgs.map(b=>over(px(c),b)))}
    const fg=px(getComputedStyle(el).color);n++;
    for(const b of bgs){const f=over([fg[0],fg[1],fg[2],fg[3]*op],b),[x,y]=[L(f),L(b)].sort((a,c)=>c-a),r=(x+.05)/(y+.05);
      if(r<4.5){low.push(el.tagName+"."+el.className+" '"+el.textContent.trim().slice(0,24)+"' "+r.toFixed(2));break}}
  }
  return {n,low:[...new Set(low)]};
}"""


def main():
    log = {"requests": [], "errors": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.environ.get("BROWSER_CHANNEL", "chrome"), headless=True)
        print("browser", browser.version)
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
        p = open_page(ctx, ROOT / "demo" / "dashboard.html", log)
        p.wait_for_timeout(2600)

        ok("48 rows plus a total row", p.locator("#tb tr").count() == 49, p.locator("#tb tr").count())
        ok("count-ups end on their value", p.eval_on_selector_all(".cv", "e=>e.every(x=>Math.abs(parseFloat(x.textContent.replace(/[$,%]/g,''))-parseFloat(x.dataset.count))<=.5)"))
        ok("KPI tiles keep their group colour", p.eval_on_selector_all(".kc", "e=>new Set(e.map(x=>getComputedStyle(x).borderLeftColor)).size") == 4)
        for theme in ("light", "dark"):
            if theme == "dark":
                p.click("#theme"); p.wait_for_timeout(700)
            p.mouse.move(2, 2); p.wait_for_timeout(500)
            c = p.evaluate(CONTRAST)
            ok(f"text contrast at least 4.5:1 on the demo ({theme}, {c['n']} elements)", c["n"] > 100 and not c["low"], c["low"][:8])
            if SHOTS:
                p.screenshot(path=str(ROOT / "screenshots" / f"dashboard-{theme}.png"))
        p.click("#theme")

        # sort, search and filter: instant, and correct
        def col(i):
            return p.eval_on_selector_all("#tb tr:not(.tr-tot)", f"r=>r.map(x=>+x.cells[{i}].textContent.replace(/[$,%]/g,''))")
        p.click("#tbl th[data-k=goal]")
        ok("sort high to low", col(4) == sorted(col(4), reverse=True))
        p.press("#tbl th[data-k=goal]", "Enter")
        ok("sort low to high from the keyboard", col(4) == sorted(col(4)))
        moving = p.evaluate("""()=>{const s=document.getElementById("fRegion");s.value="North";s.dispatchEvent(new Event("change"));
          return document.getAnimations().filter(a=>!(a instanceof CSSTransition)&&!a.effect.target.closest(".dash-amb")).length}""")
        ok("a filter re-renders with no entrance animation", moving == 0, moving)
        ok("filter narrows the table", p.locator("#tb tr").count() == 13 and p.inner_text("#nLoc") == "12")
        total = int(p.inner_text(".tr-tot td:nth-child(4)").replace("$", "").replace(",", ""))
        ok("total row equals the rows above it", total == sum(col(3)))
        p.fill("#q", "location 005")
        ok("search narrows the table and the count", p.locator("#tb tr").count() == 2 and p.inner_text("#cnt") == "1 of 12", p.inner_text("#cnt"))
        p.fill("#q", "zzz")
        ok("search with no match says so", "No locations match" in p.inner_text("#tb"))
        p.click("#reset")
        ok("reset restores every row", p.locator("#tb tr").count() == 49)

        # rows must not show above the sticky header while scrolling
        gap = p.evaluate("""()=>{const w=document.querySelector(".tw");w.scrollTop=300;
          return document.querySelector("#tbl th").getBoundingClientRect().top-w.getBoundingClientRect().top-w.clientTop}""")
        ok("table header sticks to the top edge of its box", abs(gap) < 1, gap)

        # view changes
        p.click("[data-view=regions]"); p.wait_for_timeout(1900)
        bars = p.eval_on_selector_all("#view .pf", "e=>e.map(x=>[+x.dataset.w,x.getBoundingClientRect().width/x.parentElement.getBoundingClientRect().width*100])")
        ok("view change shows regions with filled bars", len(bars) == 4 and all(abs(a - b) < 1.5 for a, b in bars), bars)
        if SHOTS:
            p.screenshot(path=str(ROOT / "screenshots" / "regions-view.png"))
        p.click("[data-view=trend]"); p.click("[data-view=table]"); p.wait_for_timeout(1200)
        ok("quick double view change lands on the last one", p.locator("#tb tr").count() == 49)

        # motion library on its own
        two = p.evaluate("""async()=>{const mk=()=>{const d=document.createElement("div");d.innerHTML="<p>old</p>";document.body.append(d);return d};
          const a=mk(),b=mk();DashMotion.swap(a,"<p>A</p>");DashMotion.swap(b,"<p>B</p>");await new Promise(r=>setTimeout(r,500));
          const out=[a,b].map(x=>x.textContent+getComputedStyle(x).opacity);a.remove();b.remove();return out}""")
        ok("two containers can swap at the same time", two == ["A1", "B1"], two)
        val = p.evaluate("""async()=>{const d=document.createElement("div");d.innerHTML='<b data-count="500">500</b>';document.body.append(d);
          DashMotion.countUp(d);await new Promise(r=>setTimeout(r,400));d.firstChild.textContent="7";await new Promise(r=>setTimeout(r,1500));
          const v=d.textContent;d.remove();return v}""")
        ok("a value the page writes during a count-up wins", val == "7", val)

        # injected pages
        plain = ROOT / "demo" / "plain_report.html"
        if SHOTS:
            q = open_page(ctx, plain, log); q.set_viewport_size({"width": 1200, "height": 520})
            q.screenshot(path=str(ROOT / "screenshots" / "plain-before.png")); q.close()
        q = open_page(ctx, ROOT / "demo" / "plain_report_styled.html", log)
        q.set_viewport_size({"width": 1200, "height": 520}); q.wait_for_timeout(1500)
        ok("injected page got the look", q.evaluate("getComputedStyle(document.querySelector('.tile')).backdropFilter").startswith("blur"))
        if SHOTS:
            q.screenshot(path=str(ROOT / "screenshots" / "plain-after.png"))
        q.click("text=Dark"); q.wait_for_timeout(300)
        ok("the page's own .dark class drives the theme", q.get_attribute("html", "data-theme") == "dark")
        q.click("text=Open orders")
        ok("the page's own tabs still work", q.is_visible("#orders") and not q.is_visible("#levels"))
        q.close()

        with tempfile.TemporaryDirectory() as d:
            full = Path(d) / "full.html"
            ds.preview(str(plain), str(full), "plain-report-full")
            q = open_page(ctx, full, log); q.wait_for_timeout(3000)
            st = q.evaluate("window.__dashPunch")
            ok("after-load entrance ran", bool(st) and st["blocks"] == 8 and not st["timedOut"], st)
            ok("big numbers end on their exact text", q.eval_on_selector_all(".tile b", "e=>e.map(x=>x.textContent)") == ["4,820", "31", "96.4%", "12"])
            ok("blocks are visible afterwards", q.eval_on_selector_all(".tile", "e=>e.every(x=>getComputedStyle(x).opacity==='1')"))
            q.click("text=Open orders"); q.wait_for_timeout(80)
            ok("@views: a tab's content animates in when shown", q.evaluate("[...document.querySelector('#orders').children].some(x=>x.getAnimations().length>0)"))
            q.close()
            light = Path(d) / "lite.html"
            light.write_text(ds.skin("<html><head></head><body><div class='cd'>x</div></body></html>", lite=True), encoding="utf-8")
            q = open_page(ctx, light, log); q.wait_for_timeout(700)
            st = q.evaluate("[getComputedStyle(document.querySelector('.cd')).backdropFilter,document.querySelectorAll('.dash-amb').length]")
            ok("lite mode: no backdrop blur, no drifting light", st == ["none", 0], st)
            q.close()

        # reduced motion: nothing moves, values are right straight away
        calm = browser.new_context(reduced_motion="reduce")
        q = open_page(calm, ROOT / "demo" / "dashboard.html", log)
        still = q.evaluate("({n:document.getAnimations().length,t:document.querySelector('h1').textContent,w:[...document.querySelectorAll('.pf')].every(p=>p.style.width!=='0px')})")
        ok("reduced motion: no animation, final values shown", still["n"] == 0 and still["t"].startswith("Example Outfitters") and still["w"], still)
        browser.close()

    ok("no network requests on any page", not log["requests"], log["requests"][:3])
    ok("no console errors on any page", not log["errors"], log["errors"][:3])
    print("\n" + (f"FAILED: {failed}" if failed else "All browser checks passed"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
