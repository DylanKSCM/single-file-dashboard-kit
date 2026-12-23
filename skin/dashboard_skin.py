"""Dashboard skin: adds the glass + motion look to an HTML page that already exists.

One shared step that any script writing an HTML report can run on the finished string.
The CSS/JS come from ../assets, so a change there reaches every page on its next build.

    skin(html) -> html          idempotent; re-skinning replaces the previous block
    python dashboard_skin.py FILE [FILE ...]                 skin files in place
    python dashboard_skin.py --adapter NAME FILE [...]       same, with adapters/NAME.css
    python dashboard_skin.py --check FILE [...]              report skinned / lite / size only
    python dashboard_skin.py --preview SRC OUT [ADAPTER]     write a skinned copy, SRC untouched

Call it fail-safe from a builder, so a missing or broken skin can never break a build:

    try:
        import importlib.util as _u
        _s = _u.spec_from_file_location("dashboard_skin", SKIN_PATH); _m = _u.module_from_spec(_s)
        _s.loader.exec_module(_m); html = _m.skin(html)
    except Exception:
        pass

Guardrails:
  * pages over LITE_BYTES get html.dash-lite: no backdrop blur, no drifting light
  * the stretchy highlight only goes on groups that opt in with [data-ink] (active-button
    classes vary from page to page, and a wrong guess could hide the selected state)
  * pages whose dark mode is a .dark / .dark-mode class get data-theme kept in sync
  * pages with their own --brand keep it; others get the tokens in assets/brand.css
  * pages marked <meta name="dashboard-skin" content="off"> are left alone
  * do not run it on an email body: mail clients ignore or break most of this CSS
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
LITE_BYTES = 8 * 1024 * 1024
CSS_ID, JS_ID = "dash-skin", "dash-skin-js"
_RX_OLD = re.compile(r'<style id="dash-skin">.*?</style>\s*|<script id="dash-skin-js">.*?</script>\s*', re.S)
_RX_HEAD_END = re.compile(r"</head>", re.I)
_RX_BODY_END = re.compile(r"</body>", re.I)
_RX_META = re.compile(r"<meta\b[^>]*>", re.I)
_RX_AMBIENT_BODY = re.compile(r"/\* ambient-body:start.*?/\* ambient-body:end \*/\n?", re.S)

# @punch (big pages that should still get the full look): blocks stay hidden until the page has loaded,
# then DashMotion.punch() adds html.dash-ready and reveals them. Pure CSS, no script in <head>.
# Safety: a 9 s CSS reveal if script never runs; never hidden under reduced motion.
PRE_HIDE = ("@media (prefers-reduced-motion: no-preference){html:not(.dash-ready) :is(%s)"
            "{opacity:0;animation:dash-reveal 0s linear 9s forwards}}\n@keyframes dash-reveal{to{opacity:1}}\n")
PUNCH_CSS = """
/* @punch pages: giant table panels keep the colours but skip frosted blur and hover lift */
html.dash-skin .dash-heavy{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
html.dash-skin .dash-heavy:hover{transform:none!important}
/* dense pages: full-width panels and sticky bars keep their tint, not the live blur (see punch() in motion.js) */
html.dash-skin .dash-flat{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
html.dash-skin .dash-lift{transition:transform .45s cubic-bezier(.34,1.56,.64,1),box-shadow .3s ease}
html.dash-skin .dash-lift:hover{transform:translateY(-4px);box-shadow:0 16px 36px rgba(0,0,0,.16)}
html.dash-skin .dash-glassy{-webkit-backdrop-filter:blur(16px) saturate(1.5);backdrop-filter:blur(16px) saturate(1.5)}
"""

EXTRA_CSS = """
/* skin extras: pages not built on this kit's markup */
.dash-skin .hdr{box-shadow:0 10px 30px var(--fx-glow)}
.dash-skin .cd{transition:transform .35s var(--fx-spring),box-shadow .35s var(--fx-ease)}
.dash-skin .cd:hover{transform:translateY(-3px)}
.dash-skin .tw:hover,.dash-skin .fbar:hover{transform:none}
.dash-lite.dash-skin .cd:hover{transform:none}
.dash-noamb .dash-amb{display:none}
/* dark mode: a page's own dark button text can be unreadable on dark glass */
.dash-skin[data-theme=dark] .fbar button:not(.on):not(.active):not(:hover),.dash-skin [data-theme=dark] .fbar button:not(.on):not(.active):not(:hover){color:var(--fx-brand-text)}
"""

BOOT_JS = """
(function(){
  var H=document.documentElement;H.classList.add("dash-skin");
  if(%(lite)s)H.classList.add("dash-lite");
  /* class-based dark modes -> data-theme, so the glass tokens follow the theme */
  if(!%(own)s){
    var sync=function(){var b=document.body,d=(b&&(b.classList.contains("dark")||b.classList.contains("dark-mode")))||H.classList.contains("dark")||H.classList.contains("dark-mode");
      if(d)H.setAttribute("data-theme","dark");else H.removeAttribute("data-theme")};
    sync();new MutationObserver(sync).observe(H,{attributes:true,attributeFilter:["class"],subtree:false});
    if(document.body)new MutationObserver(sync).observe(document.body,{attributes:true,attributeFilter:["class"]});
  }
  var A=%(adapter)s;
  var go=function(){try{
    if(!A){DashMotion.init({inks:"[data-ink]",root:document.querySelector(".ctr")?".ctr":"body"});return}
    if(A.noambient)H.classList.add("dash-noamb");
    var r=(A.root&&document.querySelector(A.root))||document.querySelector(".ctr")||document.body;
    DashMotion.init({inks:"[data-ink]",enter:false,root:"body"});
    if(A.punch)DashMotion.punch(r,{selector:A.blocks||undefined,views:A.views||undefined});
    else DashMotion.enter(r,A.blocks?{selector:A.blocks}:undefined);
  }catch(e){}};
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",go);else go();
})();
"""


def _asset(name):
    with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
        return f.read()


def _adapter(name):
    """adapters/<name>.css: CSS that maps a page's own class names onto the glass look.
    Directives (one per line, anywhere in the file, inside a comment):
        @blocks .panel, .kpi      what enters one after another (default: this kit's blocks)
        @root   main              element the entrance runs inside (default .ctr, else body)
        @noambient                no ambient background light (pages with their own background)
        @punch                    full look even on big pages: wait for load, then reveal
        @views  .tab-panel        with @punch: panels whose children slide in when shown
    A name that is not a plain file name, or has no file, raises, and skin() then returns the page unchanged.
    """
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}", name):
        raise ValueError("bad adapter name")
    with open(os.path.join(HERE, "adapters", name + ".css"), encoding="utf-8") as f:
        css = f.read()
    opts = {}
    for key in ("blocks", "root", "views"):
        m = re.search(r"@" + key + r"[ \t]+([^\n*]+)", css)
        if m:
            opts[key] = m.group(1).strip()
    for key in ("noambient", "punch"):
        opts[key] = bool(re.search(r"^[\s/*]*@" + key + r"\b", css, re.M))
    return css, opts


def _opted_out(html):
    head_end = _RX_HEAD_END.search(html)
    for tag in _RX_META.findall(html[:head_end.start()] if head_end else html[:4000]):
        t = tag.lower().replace("'", '"')
        if 'name="dashboard-skin"' in t and 'content="off"' in t:
            return True
    return False


def skin(html, lite=None, adapter=None):
    """Return html with the glass + motion layer injected (or refreshed). Never raises.
    Anything it cannot handle comes back unchanged: not a string, a fragment without </head>
    and </body>, a page that opted out, an unknown adapter.
    adapter: name of adapters/<name>.css for pages with their own design (see _adapter)."""
    try:
        if not isinstance(html, str):
            return html
        if not _RX_HEAD_END.search(html) or not _RX_BODY_END.search(html) or _opted_out(html):
            return html
        base = _RX_OLD.sub("", html)
        acss, aopt = _adapter(adapter) if adapter else ("", None)
        punch = bool(aopt and aopt["punch"])
        if punch:
            lite = False                     # full glass + blur; punch() guards the giant panels instead
        elif lite is None:
            lite = len(base.encode("utf-8", "ignore")) > LITE_BYTES
        pcss = ""
        if punch:
            pcss = PUNCH_CSS + PRE_HIDE % (aopt.get("blocks") or ".hdr,.fbar,.stit,.cd,.glass,.tw,.tbl-search")
        glass = _asset("glass-motion.css")
        if aopt and aopt["noambient"]:
            # the page has its own background: the ambient rule sets body{background-image},
            # which would replace every image layer the page put there
            glass = _RX_AMBIENT_BODY.sub("", glass)
        brand = "" if re.search(r"--brand\s*:", base) else _asset("brand.css") + "\n"
        css = f'<style id="{CSS_ID}">\n{brand}{glass}\n{EXTRA_CSS}\n{pcss}{acss}</style>\n'
        boot = BOOT_JS % {"lite": "true" if lite else "false",
                          "own": "true" if "data-theme" in base else "false",
                          "adapter": json.dumps(aopt).replace("<", "\\u003c")}
        js = f'<script id="{JS_ID}">\n{_asset("motion.js")}\n{boot}</script>\n'
        i = _RX_HEAD_END.search(base).start()
        base = base[:i] + css + base[i:]
        j = [m.start() for m in _RX_BODY_END.finditer(base)][-1]
        return base[:j] + js + base[j:]
    except Exception:
        return html


def write_in_place(path, text):
    """Overwrite an existing file IN PLACE (same file, truncate + write). Never write a temp file and
    rename it over the live name: cloud-sync clients can treat that as a new item, and links people
    already have then break or follow the old copy. New files are simply created.
    The text is encoded before the file is opened, so an encoding error cannot leave it half written."""
    data = text.encode("utf-8")
    with open(path, "r+b" if os.path.exists(path) else "wb") as f:
        f.write(data)
        f.truncate()


def _read(path):
    with open(path, encoding="utf-8", newline="") as f:      # newline="": keep the page's own line endings
        return f.read()


def skin_file(path, adapter=None):
    t = _read(path)
    out = skin(t, adapter=adapter)
    if out == t:
        return False
    write_in_place(path, out)
    return True


def status(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        t = f.read()
    return {"skinned": f'<style id="{CSS_ID}">' in t, "lite": 'if(true)H.classList.add("dash-lite")' in t,
            "kb": os.path.getsize(path) // 1024}


def preview(src, out, adapter=None):
    """Write a skinned COPY of src to out (src untouched), to review before a builder is hooked up."""
    t = _read(src)
    res = skin(t, adapter=adapter)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    write_in_place(out, res)
    return res != t


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    if args[0] == "--preview":                 # --preview SRC OUT [ADAPTER]
        _, src, out, *rest = args
        print(out, "skinned" if preview(src, out, rest[0] if rest else None) else "unchanged (skin refused this page)")
        sys.exit(0)
    check = "--check" in args
    adapter = None
    if "--adapter" in args:                    # --adapter NAME FILE [...]
        k = args.index("--adapter"); adapter = args[k + 1]; del args[k:k + 2]
    for p in [a for a in args if a != "--check"]:
        print(p, status(p) if check else ("skinned" if skin_file(p, adapter) else "unchanged"))
