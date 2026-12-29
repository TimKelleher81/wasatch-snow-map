"""Fetch every open data source for the Wasatch briefing page.
Writes data_all.json (+ cam/*.jpg). All times stored as UTC ISO strings."""
import json, re, time, html, gzip, io, os, math, datetime as dt
import urllib.parse, urllib3
from concurrent.futures import ThreadPoolExecutor

W, E, S, N = -112.15, -110.60, 40.15, 41.45          # coverage box
UA = "WasatchBriefing/0.3 (private guide briefing tool)"
NOW = dt.datetime.now(dt.timezone.utc)
OUT = {"fetched": NOW.isoformat(), "bbox": [W, E, S, N], "errors": []}

HTTP = urllib3.PoolManager(maxsize=8)   # keeps connections open between requests instead of reconnecting every time
def raw(u, accept="application/json", tries=4, timeout=45):
    err = None
    for i in range(tries):
        try:
            q = HTTP.request("GET", u, headers={"User-Agent": UA, "Accept": accept}, timeout=timeout, retries=urllib3.Retry(connect=0, read=0, redirect=5))
            if q.status >= 400: raise RuntimeError(f"HTTP {q.status} {u}")
            r = q.data
            if r[:2] == b"\x1f\x8b": r = gzip.decompress(r)
            return r
        except Exception as e:
            err = e; time.sleep(1.5 * (i + 1))
    raise err
def getj(u, accept="application/geo+json", tries=4, timeout=45):
    for i in range(3):
        b = raw(u, accept, tries, timeout)
        try: return json.loads(b.decode("utf-8-sig"))
        except Exception: time.sleep(3)
    raise RuntimeError("bad json " + u)
def inbox(lat, lon): return S < lat < N and W < lon < E
def note(msg): OUT["errors"].append(msg); print("WARN", msg)

# ---------------- SNOTEL ----------------
def snotel():
    st = [s for s in getj("https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations?stationTriplets=*:UT:SNTL", "application/json", 2, 30)
          if inbox(s["latitude"], s["longitude"])]
    tz = {s["stationTriplet"]: s.get("dataTimeZone", -8) for s in st}
    begin = (NOW - dt.timedelta(hours=110)).strftime("%Y-%m-%d %H:00")
    trip = ",".join(s["stationTriplet"] for s in st)
    dd = getj("https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?" + urllib.parse.urlencode(
        {"stationTriplets": trip, "elements": "SNWD,WTEQ,TOBS", "duration": "HOURLY", "beginDate": begin, "endDate": "2030-01-01"}), "application/json", 2, 30)
    m = {d["stationTriplet"]: {e["stationElement"]["elementCode"]: e["values"] for e in d["data"]} for d in dd}
    out = []
    for s in st:
        T = s["stationTriplet"]; off = tz[T]
        def series(code):
            res = []
            for v in m.get(T, {}).get(code, []):
                local = dt.datetime.strptime(v["date"], "%Y-%m-%d %H:%M")
                utc = (local - dt.timedelta(hours=off)).replace(tzinfo=dt.timezone.utc)
                res.append([utc.strftime("%Y-%m-%dT%H:%MZ"), v.get("value")])
            return res
        out.append({"id": T, "n": s["name"], "lat": s["latitude"], "lon": s["longitude"], "ft": round(s["elevation"]),
                    "tz": off, "hs": series("SNWD"), "swe": series("WTEQ"), "t": series("TOBS"),
                    "url": f"https://wcc.sc.egov.usda.gov/nwcc/site?sitenum={T.split(':')[0]}"})
    OUT["snotel"] = out
    print("snotel", len(out), "tz", set(tz.values()))

# ---------------- NWS / mesonet stations ----------------
def stations():
    ids, url = [], "https://api.weather.gov/stations?state=UT&limit=500"
    while url:
        d = getj(url)
        for f in d["features"]:
            lon, lat = f["geometry"]["coordinates"][:2]
            el = (f["properties"].get("elevation") or {}).get("value")
            if el is None or not inbox(lat, lon): continue
            ft = el * 3.281
            if ft >= 6800: ids.append((f["properties"]["stationIdentifier"], f["properties"]["name"], lon, lat, round(ft)))
        url = d.get("pagination", {}).get("next")
        if not d["features"]: break
    start = (NOW - dt.timedelta(hours=72)).strftime("%Y-%m-%dT%H:%M:%SZ")
    def obs(x):
        sid, name, lon, lat, ft = x
        try: fs = getj(f"https://api.weather.gov/stations/{sid}/observations?start={start}")["features"]
        except Exception as e: return None
        rows = []
        for q in fs:
            p = q["properties"]
            def v(k, f=lambda z: z):
                z = (p.get(k) or {}).get("value"); return None if z is None else f(z)
            rows.append([p["timestamp"][:16] + "Z", v("temperature", lambda c: round(c * 1.8 + 32)),
                         v("windSpeed", lambda k: round(k / 1.609)), v("windDirection", round),
                         v("windGust", lambda k: round(k / 1.609)), v("windChill", lambda c: round(c * 1.8 + 32))])
        rows.sort()
        if not rows or not any(r[1] is not None or r[2] is not None for r in rows): return None
        return {"id": sid, "n": name.title().replace(" - ", " – "), "lon": lon, "lat": lat, "ft": ft, "obs": rows,
                "url": f"https://www.weather.gov/wrh/timeseries?site={sid}"}
    res = [r for r in ThreadPoolExecutor(8).map(obs, ids) if r]
    last = lambda r: r["obs"][-1][0]
    res = [r for r in res if dt.datetime.fromisoformat(last(r).replace("Z", "+00:00")) > NOW - dt.timedelta(hours=24)]
    OUT["wx"] = res
    print("wx stations", len(ids), "->", len(res))

# ---------------- NWS gridded forecast ----------------
def dur(s):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?", s); return dt.timedelta(days=int(m[1] or 0), hours=int(m[2] or 0))
T0 = (NOW + dt.timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
NB = 12  # 6-hour bins
def at(vals, f):
    out = [None] * (NB + 1)
    for r in vals:
        s, d = r["validTime"].split("/"); s = dt.datetime.fromisoformat(s); e = s + dur(d)
        for k in range(NB + 1):
            if r["value"] is not None and s <= T0 + dt.timedelta(hours=6 * k) < e: out[k] = f(r["value"])
    return out
def agg(vals, f, op):
    out = [None] * NB
    for r in vals:
        if r["value"] is None: continue
        s, d = r["validTime"].split("/"); s = dt.datetime.fromisoformat(s); e = s + dur(d); v = f(r["value"])
        for k in range(NB):
            b0 = T0 + dt.timedelta(hours=6 * k); b1 = b0 + dt.timedelta(hours=6)
            if min(e, b1) > max(s, b0): out[k] = v if out[k] is None else op(out[k], v)
    return out
def acc(vals):
    out = [0.0] * NB
    for r in vals:
        s, d = r["validTime"].split("/"); s = dt.datetime.fromisoformat(s); e = s + dur(d)
        v = (r["value"] or 0) / 25.4; L = (e - s).total_seconds()
        for k in range(NB):
            b0 = T0 + dt.timedelta(hours=6 * k); b1 = b0 + dt.timedelta(hours=6)
            ov = (min(e, b1) - max(s, b0)).total_seconds()
            if ov > 0: out[k] += v * ov / L
    return [round(x, 2) for x in out]
def grid():
    def pt(a, o):
        p = getj(f"https://api.weather.gov/points/{a},{o}")["properties"]; return p["gridX"], p["gridY"]
    corners = [pt(N - 0.02, W + 0.02), pt(S + 0.02, E - 0.02)]
    xs = range(min(c[0] for c in corners), max(c[0] for c in corners) + 1)
    ys = range(min(c[1] for c in corners), max(c[1] for c in corners) + 1)
    # dense (every cell) in the central Wasatch, every 2nd cell elsewhere
    cx = [pt(40.85, -111.95), pt(40.38, -111.42)]
    dx = range(min(c[0] for c in cx), max(c[0] for c in cx) + 1); dy = range(min(c[1] for c in cx), max(c[1] for c in cx) + 1)
    cells = [(x, y) for x in xs for y in ys if (x in dx and y in dy) or (x % 2 == 0 and y % 2 == 0)]
    def cell(xy):
        x, y = xy
        try: d = getj(f"https://api.weather.gov/gridpoints/SLC/{x},{y}")
        except Exception: return None
        g = d["properties"]; ring = d["geometry"]["coordinates"][0]
        lon = sum(p[0] for p in ring[:-1]) / (len(ring) - 1); lat = sum(p[1] for p in ring[:-1]) / (len(ring) - 1)
        if not inbox(lat, lon): return None
        mph = lambda v: round(v / 1.609)
        return {"lon": round(lon, 4), "lat": round(lat, 4), "z": round(g["elevation"]["value"] * 3.281),
                "sn": acc(g["snowfallAmount"]["values"]),
                "ws": at(g["windSpeed"]["values"], mph), "wd": at(g["windDirection"]["values"], round),
                "wg": at(g["windGust"]["values"], mph), "t": at(g["temperature"]["values"], lambda c: round(c * 1.8 + 32)),
                "wc": at(g.get("windChill", {"values": []})["values"], lambda c: round(c * 1.8 + 32)),
                "sky": at(g["skyCover"]["values"], round),
                "wsx": agg(g["windSpeed"]["values"], mph, max), "wgx": agg(g["windGust"]["values"], mph, max),
                "tn": agg(g["temperature"]["values"], lambda c: round(c * 1.8 + 32), min), "tx": agg(g["temperature"]["values"], lambda c: round(c * 1.8 + 32), max),
                "wcn": agg(g.get("windChill", {"values": []})["values"], lambda c: round(c * 1.8 + 32), min),
                "wdm": agg(g["windDirection"]["values"], round, lambda a, b: a),
                "sl": at(g["snowLevel"]["values"], lambda m: int(round(m * 3.281 / 100) * 100))}
    res = list(ThreadPoolExecutor(8).map(cell, cells))
    ok = [c for c in res if c]
    if len(ok) < 0.9 * len(cells): note(f"grid: only {len(ok)}/{len(cells)} cells fetched")
    OUT["grid"] = {"t0": T0.isoformat(), "bins_h": 6, "nb": NB, "cells": ok}
    print("grid", len(cells), "->", len(ok))

# ---------------- point forecasts, zones, alerts ----------------
POINTS = [("Alta – Collins", 40.578, -111.638), ("Pfeifferhorn area", 40.5336, -111.706), ("Heber / Wasatch Back", 40.507, -111.41),
          ("Brighton", 40.598, -111.583), ("Cardiff / Kesler Peak", 40.6251, -111.6689), ("Park City ridge – Clayton Pk", 40.5908, -111.56),
          ("Mt Timpanogos area", 40.3908, -111.6459), ("Aspen Grove / Sundance base", 40.393, -111.588),
          ("American Fork Canyon – Silver Lake Flat", 40.487, -111.657), ("Cascade Mountain", 40.3069, -111.5885),
          ("Snowbasin base", 41.216, -111.857), ("Mt Ogden area", 41.1998, -111.8821), ("Ben Lomond", 41.3631, -111.9607),
          ("Francis Peak / Farmington Cyn", 41.0329, -111.8385), ("Uintas – Trial Lake", 40.6833, -110.95),
          ("Uintas – Bald Mountain", 40.6989, -110.9033), ("Salt Lake City", 40.76, -111.89)]
def points():
    def pf(a):
        n, la, lo = a
        p = getj(f"https://api.weather.gov/points/{la},{lo}")["properties"]
        f = getj(p["forecast"])["properties"]
        return {"n": n, "lat": la, "lon": lo, "ft": round(f["elevation"]["value"] * 3.281), "issued": f.get("generatedAt") or f.get("updateTime"),
                "zone": p["forecastZone"].split("/")[-1], "county": p["county"].split("/")[-1],
                "url": f"https://forecast.weather.gov/MapClick.php?lat={la}&lon={lo}",
                "p": [(x["name"], x["detailedForecast"]) for x in f["periods"][:9]]}
    res = list(ThreadPoolExecutor(5).map(pf, POINTS))
    OUT["points"] = res
    zones = sorted({r["zone"] for r in res} | {r["county"] for r in res} | {"UTZ108"})
    al = getj("https://api.weather.gov/alerts/active?zone=" + ",".join(zones))["features"]
    OUT["alerts"] = {"zones": zones, "items": [{"ev": x["properties"]["event"], "h": x["properties"]["headline"], "area": x["properties"]["areaDesc"],
                     "d": x["properties"]["description"], "ins": x["properties"].get("instruction"), "on": x["properties"].get("onset"),
                     "exp": x["properties"].get("expires"), "sev": x["properties"].get("severity")} for x in al]}
    print("points", len(res), "alerts", len(al), "zones", zones)

def products():
    a = getj("https://api.weather.gov/products/types/AFD/locations/SLC", "application/ld+json")["@graph"][0]
    t = getj(a["@id"], "application/ld+json")
    OUT["afd"] = {"issued": t["issuanceTime"], "text": t["productText"], "url": "https://forecast.weather.gov/product.php?site=SLC&issuedby=SLC&product=AFD"}
    # Public Information Statements: storm totals; keep mountain sections from the latest within 72 h
    pns = []
    KEEP = ("Wasatch Mountains I-80 North", "Wasatch Mountains South of I-80", "Wasatch Back", "Western Uinta Mountains")
    for g in getj("https://api.weather.gov/products/types/PNS/locations/SLC", "application/ld+json")["@graph"][:6]:
        if dt.datetime.fromisoformat(g["issuanceTime"]) < NOW - dt.timedelta(hours=72): continue
        t = getj(g["@id"], "application/ld+json")["productText"]
        parts = re.split(r"\*{5}\s*([^*\n]+?)\s*\*{5}", t)
        out = []
        for i in range(1, len(parts), 2):
            title, body = parts[i].strip(), parts[i + 1]
            secs = re.split(r"\n(?=\.\.\.[^\n]+\.\.\.\n)", body)
            keep = [s.strip() for s in secs if any(s.strip().startswith("..." + k + "...") for k in KEEP)]
            if keep: out.append({"part": title, "sections": keep})
        head = re.search(r"\.\.\.([^\n]*)\.\.\.\n\n([^\n]+(?:\n[^\n]+)?)", t)
        if out: pns.append({"issued": g["issuanceTime"], "title": head.group(1) if head else "Public Information Statement",
                             "intro": head.group(2) if head else "", "parts": out, "url": "https://forecast.weather.gov/product.php?site=SLC&issuedby=SLC&product=PNS"})
    OUT["pns"] = pns
    print("afd", OUT["afd"]["issued"], "pns", [(p["issued"], [(x["part"], len(x["sections"])) for x in p["parts"]]) for p in pns])

# ---------------- avalanche.org zone ratings ----------------
def avz():
    d = getj("https://api.avalanche.org/v2/public/products/map-layer/UAC", "application/json")
    z = []
    for f in d["features"]:
        p = f["properties"]; g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        z.append({"n": p["name"], "l": p["danger_level"], "d": p["danger"], "u": p["link"], "s": p.get("start_date"), "e": p.get("end_date"),
                  "r": [[[round(c[0], 4), round(c[1], 4)] for c in pl[0]] for pl in polys]})
    OUT["zones"] = z
    print("zones", [(x["n"], x["l"]) for x in z])

# ---------------- IEM radar valid times ----------------
def radar_meta():
    m = getj("https://mesonet.agron.iastate.edu/data/gis/images/4326/USCOMP/n0q_0.json", "application/json")["meta"]
    OUT["radar_valid"] = m["valid"]
    print("radar valid", m["valid"])

# ---------------- UDOT ----------------
UDOT = "https://udottraffic.utah.gov"
def g(u, b=False):
    for i in range(4):
        r = raw(UDOT + u, "*/*")
        if b: return r
        s = r.decode("utf-8-sig", "ignore")
        if "mapIcons" not in u or s.lstrip().startswith("{"): return s
        time.sleep(4 + 3 * i)
    raise RuntimeError("udot " + u)
txt = lambda h: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", h, flags=re.S)))).strip()
MTN = r"SR-?210|SR-?190|SR-?224|SR-?248|SR-?92\b|SR-?150|SR-?32\b|SR-?35\b|SR-?39\b|SR-?226|SR-?167|SR-?158|SR-?65\b|US-?40|US-?189|I-?80|I-?84|Parley|Cottonwood|Mayflower|Tibble|Snowbasin|Trappers|Mirror Lake|Kamas|Wolf Creek|Ogden Canyon|Provo Canyon|Alpine Loop|Guardsman|Brighton|Alta|Snowbird|Sundance|Huntsville|Eden"
route_re = re.compile(MTN, re.I)
def group(n):
    if re.search(r"Little Cottonwood|SR-?210", n) and "Wasatch Blvd / 3650" not in n: return "LCC"
    if re.search(r"Big Cottonwood|SR-?190 @ (Brighton|Solitude|Silver|Cardiff|Butler|S-Curves|Dogwood)", n): return "BCC"
    if re.search(r"Parley|I-?80|SR-?224|SR-?248|US-?40|Mayflower|Summit Park|Marsac|Kimball", n): return "PC"
    if re.search(r"SR-?92|US-?189|Tibble|Provo Canyon|Sundance|Alpine Loop", n): return "PRO"
    if re.search(r"SR-?39|SR-?226|SR-?167|SR-?158|I-?84|Ogden|Snowbasin|Trappers|Huntsville|Eden|US-?89", n): return "OGD"
    if re.search(r"SR-?150|SR-?32|SR-?35|Kamas|Mirror|Wolf Creek|Oakley", n): return "UIN"
    return None
POOL = ThreadPoolExecutor(6)
def tips(kind, items):   # tooltip text for every item in the box, fetched side by side; items that fail are left out
    items = [x for x in items if inbox(*x["location"])]
    def one(x):
        try: return x, txt(g(f"/tooltip/{kind}/{x['itemId']}?lang=en"))
        except Exception: return x, None
    return [(x, t) for x, t in POOL.map(one, items) if t is not None]

def cams():
    """Road camera photos. Run on their own by cams.py -> cams.json + cam/*.jpg."""
    found = [c for c in json.loads(g("/map/mapIcons/Cameras"))["item2"] if inbox(*c["location"])]
    os.makedirs("cam", exist_ok=True)
    from PIL import Image
    # Each camera's name and photo address take one request per camera (1,300+), so look them up once a day, not every run.
    today = NOW.strftime("%Y-%m-%d"); known = json.load(open("cam_names.json")) if os.path.exists("cam_names.json") else {}
    if known.get("day") != today: known = {"day": today, "cams": {}}
    def lookup(c):
        h = g(f"/tooltip/Cameras/{c['itemId']}?lang=en"); im = re.findall(r'data-lazy="(/map/Cctv/\d+)"', h)
        known["cams"][c["itemId"]] = [txt(h).replace("Camera", "", 1).split("My Cameras")[0].strip(), im[0] if im else None]
        return known["cams"][c["itemId"]]
    def cam(c):
        try: n, im = known["cams"].get(c["itemId"]) or lookup(c)
        except Exception: return None
        grp = group(n)
        if "Big Cottonwood" in n: grp = "BCC"
        if not grp or not route_re.search(n): return None
        if grp in ("PC", "OGD", "PRO") and re.search(r"@ \d+ [NSEW]\b|Main St|Center St|Blvd /", n) and not re.search(r"Canyon|Summit|Pass|Mayflower|Trappers|Snowbasin", n): return None
        if not im: return None
        try: img = Image.open(io.BytesIO(g(im, True))).convert("RGB")
        except Exception: known["cams"].pop(c["itemId"], None); return None   # look this one up again next run
        if img.width > 960: img = img.resize((960, round(img.height * 960 / img.width)))
        fn = f"cam/{c['itemId']}.jpg"; img.save(fn, "JPEG", quality=72)
        m = re.search(r"MP ([\d.]+)", n)
        return {"id": c["itemId"], "lat": c["location"][0], "lon": c["location"][1], "n": n, "g": grp, "mp": float(m.group(1)) if m else 0, "f": fn,
                "t": NOW.isoformat()}
    R = sorted([r for r in POOL.map(cam, found) if r], key=lambda r: (r["g"], r["mp"]))
    json.dump(known, open("cam_names.json", "w"))
    if not R: raise RuntimeError("no camera photos")
    json.dump({"fetched": NOW.isoformat(), "cams": R}, open("cams.json", "w"), ensure_ascii=False)
    print("udot cams", len(found), "->", len(R), {k: sum(r['g'] == k for r in R) for k in ('LCC', 'BCC', 'PC', 'PRO', 'OGD', 'UIN')})

def udot():   # events, signs, passes, posts; the camera photos are added when the site is put together (assemble.py)
    ev = []
    for e, t in tips("Incidents", json.loads(g("/map/mapIcons/Incidents"))["item2"] + json.loads(g("/map/mapIcons/Construction"))["item2"]):
        if route_re.search(t): ev.append({"lat": e["location"][0], "lon": e["location"][1], "t": re.sub(r"^(Incident|Construction) ", "", t)})
    sg = []
    for x, t in tips("MessageSigns", json.loads(g("/map/mapIcons/MessageSigns"))["item2"]):
        t = t.replace("Overhead Digital Sign", "").strip()
        if route_re.search(t) and not re.search(r"\bI-15\b|Bangerter|Legacy", t): sg.append({"lat": x["location"][0], "lon": x["location"][1], "t": t})
    mp = []
    for x, t in tips("MountainPasses", json.loads(g("/map/mapIcons/MountainPasses"))["item2"]):
        mp.append({"lat": x["location"][0], "lon": x["location"][1], "t": t[:600]})
    # @UDOTCottonwoods posts (WordPress REST, dated)
    posts = []
    for p in json.loads(raw("https://cottonwoodcanyons.udot.utah.gov/wp-json/wp/v2/posts?per_page=10&_fields=date_gmt,title,content,link")):
        posts.append({"t": p["date_gmt"] + "Z", "title": html.unescape(p["title"]["rendered"]), "x": txt(p["content"]["rendered"])[:900], "u": p["link"]})
    h = raw("https://cottonwoodcanyons.udot.utah.gov/", "text/html").decode("utf-8", "ignore")
    h = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    s = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", html.unescape(re.sub(r"<[^>]+>", "\n", h))))
    banner = s[s.find("Traction Law Alert"):s.find("Click for full Traction Law")].strip() if "Traction Law Alert" in s else ""
    OUT["udot"] = {"fetched": NOW.isoformat(), "cams": [], "events": ev, "signs": sg, "passes": mp, "posts": posts, "banner": banner}
    print("udot events", len(ev), "signs", len(sg), "passes", len(mp), "posts", len(posts))

if __name__ == "__main__":
    import sys
    jobs = sys.argv[1:] or ["snotel", "stations", "grid", "points", "products", "avz", "radar_meta", "udot"]
    # One queue per data provider: providers run side by side, but each provider still sees one job at a time.
    NWS = ("stations", "grid", "points", "products")
    queues = [[j for j in jobs if j in NWS]] + [[j] for j in jobs if j not in NWS]
    def run(queue):
        for j in queue:
            t = time.time()
            try: globals()[j]()
            except Exception as e: note(f"{j} failed: {e}")
            print(f"time {j} {time.time() - t:.0f}s", flush=True)
    with ThreadPoolExecutor(len(queues)) as pool: list(pool.map(run, queues))
    last = json.load(open("data_all.json")) if os.path.exists("data_all.json") else {}
    # USDA has outages. Every SNOTEL reading carries its own time, so keep the last ones instead of failing the whole build.
    if "snotel" in jobs and "snotel" not in OUT and last.get("snotel"): OUT["snotel"] = last["snotel"]; note("snotel: kept the last run's readings")
    prev = last if sys.argv[1:] else {}
    prev.update(OUT)
    json.dump(prev, open("data_all.json", "w"), ensure_ascii=False)
    print("errors", OUT["errors"])
