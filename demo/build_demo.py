"""Build the demo: one self-contained HTML file from the kit's assets and synthetic data.

    python demo/build_demo.py

Writes demo/dashboard.html (the kit's own look) and demo/plain_report_styled.html
(demo/plain_report.html after the injector). Standard library only. The data is random
with a fixed seed, so every build gives the same file.
"""
import json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "skin"))
import dashboard_skin as ds

REGIONS = ["North", "South", "East", "West"]
FORMATS = ["Mall", "Street", "Outlet"]


def make_data(n=48, seed=7):
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        goal = rng.randrange(18, 60) * 1000
        sales = round(goal * rng.uniform(.84, 1.17))
        orders = round(sales / rng.uniform(48, 72))
        units = round(orders * rng.uniform(1.5, 2.4))
        rows.append({
            "name": f"Location {i:03d}", "region": REGIONS[(i - 1) % 4], "format": rng.choice(FORMATS),
            "sales": sales, "goal": goal, "orders": orders, "orders_goal": round(goal / 60),
            "units": units, "units_goal": round(goal / 60 * 1.95),
            "visits": round(orders / rng.uniform(.18, .27)),
            "signups": rng.choice([0, 12, 18, 25, 31, 40, 52]),
            "trend": [round(goal * rng.uniform(.82, 1.12)) for _ in range(11)] + [sales],
        })
    return {"locations": rows, "weeks": [f"Wk {w}" for w in range(1, 13)], "conversion_goal": .22}


def build():
    def asset(name):
        with open(os.path.join(ROOT, "assets", name), encoding="utf-8") as f:
            return f.read()
    with open(os.path.join(HERE, "template.html"), encoding="utf-8") as f:
        html = f.read()
    # "<" is escaped so no data value can close the script tag it sits in
    data = json.dumps(make_data(), separators=(",", ":")).replace("<", "\\u003c")
    for key, text in (("BRAND_CSS", asset("brand.css")), ("DASHBOARD_CSS", asset("dashboard.css")),
                      ("GLASS_CSS", asset("glass-motion.css")), ("MOTION_JS", asset("motion.js")), ("DATA", data)):
        mark = "/*{{%s}}*/" % key
        if html.count(mark) != 1:
            raise SystemExit(f"template.html needs exactly one {mark}")
        html = html.replace(mark, text)
    return html


if __name__ == "__main__":
    out = os.path.join(HERE, "dashboard.html")
    ds.write_in_place(out, build())
    print("wrote", out)
    styled = os.path.join(HERE, "plain_report_styled.html")
    if not ds.preview(os.path.join(HERE, "plain_report.html"), styled, "plain-report"):
        raise SystemExit("the injector left plain_report.html unchanged")
    print("wrote", styled)
