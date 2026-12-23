"""Fast checks for the kit. Standard library only, no browser.

    python checks/check.py                     everything below
    python checks/check.py --deny FILE         also fail on any term listed in FILE (one per line),
                                               e.g. your company, site or product names. Keep that
                                               file outside the repo.
"""
import os, re, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "skin"), os.path.join(ROOT, "demo")]
sys.dont_write_bytecode = True
import build_demo
import dashboard_skin as ds

PAGE = ('<!DOCTYPE html><html><head><title>t</title>%s</head><body><div class="ctr"><div class="cd">x</div>'
        '%s</div></body></html>')
OFF = '<meta name="dashboard-skin" content="off">'
LITE = 'if(true)H.classList.add("dash-lite")'
failed = 0
started = time.perf_counter()


def ok(name, cond, detail=""):
    global failed
    failed += not cond
    print(("PASS  " if cond else "FAIL  ") + name + (f"  [{detail}]" if detail and not cond else ""))


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8", newline="") as f:
        return f.read()


# --- injector ----------------------------------------------------------------
page = PAGE % ("", "")
once = ds.skin(page)
ok("injector adds one style and one script block",
   once.count('<style id="dash-skin">') == 1 and once.count('<script id="dash-skin-js">') == 1)
ok("page content is untouched outside the two blocks", ds._RX_OLD.sub("", once) == page)
for a in (None, "plain-report", "plain-report-full"):
    first = ds.skin(page, adapter=a)
    ok(f"idempotent (adapter: {a})", first != page and ds.skin(first, adapter=a) == first)
ok("changing adapter replaces the old block", ds.skin(ds.skin(page, adapter="plain-report-full")) == once)
for name, bad in (("None", None), ("bytes", b"<html></html>"), ("empty", ""), ("fragment", "<div>x</div>"),
                  ("no </body>", "<html><head></head><body>x")):
    ok(f"unsupported input comes back unchanged: {name}", ds.skin(bad) == bad)
ok("unknown adapter leaves the page unchanged", ds.skin(page, adapter="missing") == page)
ok("adapter name cannot leave the adapters folder", ds.skin(page, adapter="../plain-report") == page)
for tag in (OFF, "<META content='off' name='dashboard-skin' />"):
    p = PAGE % (tag, "")
    ok(f"opt-out honoured: {tag}", ds.skin(p) == p)
p = PAGE % ("", "\u0130" * 50)
out = ds.skin("<!-- " + "\u0130" * 50 + " -->" + p)
ok("insertion point survives letters that change length in lower case", "</style>\n</head>" in out and "</script>\n</body>" in out)
ok("small page is not lite", LITE not in once)
ok("page over the size limit goes lite", LITE in ds.skin(PAGE % ("", "x" * (ds.LITE_BYTES + 1))))
ok("@punch adapter keeps the full look on a big page",
   LITE not in ds.skin(PAGE % ("", "x" * (ds.LITE_BYTES + 1)), adapter="plain-report-full"))
ok("a page's own --brand is kept", "--brand:#3b5bdb" not in ds.skin(PAGE % ("<style>:root{--brand:#a21caf}</style>", "")))
ok("@noambient drops the body background rule",
   "background-attachment:fixed" in once and "background-attachment:fixed" not in ds.skin(page, adapter="plain-report-full"))

# --- writing in place --------------------------------------------------------
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "page.html")
    crlf = page.replace("<body>", "<body>\r\n") + "\r\n"
    with open(f, "wb") as h:
        h.write(crlf.encode())
    before = os.stat(f).st_ino
    ok("skin_file reports a change, then none", ds.skin_file(f) is True and ds.skin_file(f) is False)
    ok("same file after the write, nothing left beside it", os.stat(f).st_ino == before and os.listdir(d) == ["page.html"])
    ok("the page's own line endings are kept", ds._RX_OLD.sub("", ds._read(f)) == crlf)
    ds.write_in_place(f, "short")
    ok("a shorter write leaves no old tail", ds._read(f) == "short")
    try:
        ds.write_in_place(f, "bad \ud800")
    except UnicodeEncodeError:
        pass
    ok("text that cannot be encoded does not damage the file", ds._read(f) == "short")

# --- built pages -------------------------------------------------------------
demo = build_demo.build()
ok("demo/dashboard.html is up to date", read("demo", "dashboard.html") == demo, "run demo/build_demo.py")
styled = ds.skin(read("demo", "plain_report.html"), adapter="plain-report")
ok("demo/plain_report_styled.html is up to date", read("demo", "plain_report_styled.html") == styled, "run demo/build_demo.py")
ok("injector leaves the kit's own demo alone", ds.skin(demo) == demo)
NS = "http://www.w3.org/2000/svg"               # an XML namespace name, never fetched
for name, h in (("dashboard.html", demo), ("plain_report_styled.html", styled)):
    t = h.replace(NS, "")
    hits = re.findall(r"(?:https?:)?//[a-z0-9-]+\.[a-z]{2,}[^\s\"')]*|<link\b[^>]*>|<(?:script|img|iframe)\b[^>]*\bsrc=[^>]*>"
                      r"|@import[^;]*;|\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon)\b", t, re.I)
    ok(f"no external URLs or network calls: {name}", not hits, str(hits[:3]))

# --- naming and tokens -------------------------------------------------------
css = read("assets", "brand.css") + read("assets", "dashboard.css") + read("assets", "glass-motion.css")
js = read("assets", "motion.js")
defined = set(re.findall(r"(--[\w-]+)\s*:", css)) | set(re.findall(r"@property (--[\w-]+)", css))
ok("every CSS variable used without a fallback is defined",
   not (missing := set(re.findall(r"var\((--[\w-]+)\)", css)) - defined), str(missing))
ok("brand colours appear only in brand.css", not [h for h in re.findall(r"#[0-9a-f]{6}", read("assets", "brand.css"))
   if h in read("assets", "dashboard.css")])
status = " ".join(re.findall(r"^\s*--(?:ok|near|bad).*$|^\.p[gar]2?\{.*$", read("assets", "dashboard.css"), re.M))
ok("status colours do not use the brand", bool(status) and "--brand" not in status)
names = set(re.findall(r"window\.(\w+)\s*=", js)) | set(re.findall(r"\._[a-z]+[A-Z]\w*", js))
ok("script globals and element properties use the kit's prefix",
   names and all(re.match(r"DashMotion$|__dash|\._dash", n) for n in names), str(names))


# --- text contrast (WCAG AA for normal text: 4.5) -----------------------------
def tokens(theme_css):
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{3,6})\b", theme_css))


def lum(h):
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


base = read("assets", "brand.css") + read("assets", "dashboard.css")
light, dark = {}, {}
for sel, body in re.findall(r"^(:root|\[data-theme=dark\])\{(.*?)^\}", base, re.S | re.M):
    (light if sel == ":root" else dark).update(tokens(body))
PAIRS = [("#ffffff", "--brand"), ("#ffffff", "--brand-dark"), ("#ffffff", "--brand-mid"), ("--brand-text", "--card"),
         ("--brand-text", "--bg"), ("--brand-text", "--brand-soft"), ("--txt", "--card"), ("--txt", "--brand-soft"),
         ("--txt2", "--card"), ("--txt2", "--bg"), ("--ok-txt", "--ok-bg"), ("--near-txt", "--near-bg"), ("--bad-txt", "--bad-bg")]
for theme, t in (("light", light), ("dark", {**light, **dark})):
    low = []
    for fg, bg in PAIRS:
        a, b = sorted((lum(t.get(fg, fg)), lum(t.get(bg, bg))), reverse=True)
        if (a + .05) / (b + .05) < 4.5:
            low.append(f"{fg} on {bg} = {(a + .05) / (b + .05):.2f}")
    ok(f"text contrast is at least 4.5:1 for {len(PAIRS)} token pairs ({theme})", not low, "; ".join(low))

# --- optional deny list -------------------------------------------------------
if "--deny" in sys.argv:
    with open(sys.argv[sys.argv.index("--deny") + 1], encoding="utf-8") as f:
        terms = [x.strip().lower() for x in f if x.strip()]
    hits = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in (".git", "__pycache__")]
        for n in files:
            if n.endswith(".png"):
                continue
            with open(os.path.join(folder, n), encoding="utf-8", errors="ignore") as f:
                text = (n + "\n" + f.read()).lower()
            hits += [f"{n}: {t}" for t in terms if t in text]
    ok(f"none of the {len(terms)} denied terms appear", bool(terms) and not hits, str(hits[:5]))

print(f"\n{'FAILED: ' + str(failed) if failed else 'All checks passed'} in {time.perf_counter() - started:.1f}s")
sys.exit(1 if failed else 0)
