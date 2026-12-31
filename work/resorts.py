"""Resort lifts, terrain, gates, new snow and snow stake photos. One polite request per page.
Each source stands alone: one that fails keeps its last good numbers and the time they were read ("t").
Writes resorts.json and stake/*.jpg (assemble.py copies the photos into the site)."""
import datetime as dt, hashlib, html, io, json, os, re, sys
from zoneinfo import ZoneInfo
import urllib3
from PIL import Image
os.chdir(os.path.dirname(os.path.abspath(__file__)))
MT = ZoneInfo("America/Denver")
NOW = dt.datetime.now(dt.timezone.utc)
iso = lambda t: t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
HTTP = urllib3.PoolManager(headers={"User-Agent": "Mozilla/5.0 (compatible; wasatch-snow-map)"})
def get(u):
    r = HTTP.request("GET", u, timeout=20, retries=urllib3.Retry(connect=1, read=0, redirect=4))
    if r.status != 200: raise RuntimeError(f"{r.status} from {u}")
    return r
text = lambda u: get(u).data.decode("utf-8", "replace")
def when(s):   # "Thu 10:31 AM", mountain time
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(MT).strftime("%a %-I:%M %p")
num = lambda v: None if v is None or not re.search(r"\d", str(v)) else float(re.search(r"\d+(\.\d+)?", str(v))[0])
norm = lambda s: re.sub(r"[^a-z]", "", re.sub(r"\bmount\b", "mt", s.lower()))

# Approximate map positions. Only places the resort still reports on are shown.
ALTA_AREAS = {"High Traverse": [40.5815, -111.6455], "Main Street": [40.5842, -111.6462], "Ballroom": [40.5745, -111.64], "Backside": [40.574, -111.6452], "East Baldy Traverse": [40.569, -111.6312], "Devil's Castle": [40.569, -111.618], "Mt Baldy": [40.5715, -111.638], "Rock N' Roll": [40.5712, -111.6188], "Catherine's Area": [40.5738, -111.6065], "Supreme Bowl": [40.5722, -111.6128], "East Castle": [40.5688, -111.6105], "Summer Road": [40.578, -111.624]}
ALTA_GATES = {"Sugarloaf Pass": [40.5652, -111.6318], "Keyhole": [40.583, -111.651], "White Cliffs": [40.585, -111.6494], "Blackjack Traverse": [40.581, -111.6527]}
BIRD_AREAS = {"Cirque Traverse": [40.564, -111.653], "High Baldy": [40.566, -111.6405], "Road to Provo": [40.5552, -111.6445]}
def place(live, pos):   # live: [(name, status)] → [[our name, status, position]]
    out = []
    for n, ll in pos.items():
        hit = [s for m, s in live if norm(n) in norm(m)]
        if hit: out.append([n, hit[0], ll])
        else: print("   no live status for", n)
    return out

def alta():
    h = text("https://www.alta.com/lift-terrain-status")
    i = h.index("window.Alta = ") + len("window.Alta = ")
    A = json.JSONDecoder().raw_decode(h[i:])[0]; L = A["liftStatus"]; ops = A.get("operations") or {}
    hold = [l["name"] for l in L["lifts"] if not l["open"] and "hold" in str(l.get("notes")).lower()]
    r = {"lifts": [ops["lifts"]["open"], ops["lifts"]["total"]], "n24": num((A.get("conditions") or {}).get("last24")),
         "lifts_closed": [l["name"] for l in L["lifts"] if not l["open"] and l["name"] not in hold], "lifts_hold": hold,
         "areas": place([(a["name"], a["status"].capitalize()) for a in L["terrainAreas"]], ALTA_AREAS),
         "gates": place([(g["name"], "Open" if g["open"] else "Closed") for g in L["accessGates"]], ALTA_GATES)}
    if (ops.get("runs") or {}).get("total"): r["trails"] = [ops["runs"]["open"], ops["runs"]["total"]]
    print("   ", [(a["name"], a["status"]) for a in L["terrainAreas"]], [(g["name"], g["open"]) for g in L["accessGates"]], A.get("conditions")) if DEBUG else 0
    return r

def table(u):   # a Markdown table → list of rows as dicts
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in text(u).splitlines() if l.strip().startswith("|")]
    return [dict(zip(rows[0], r)) for r in rows[1:] if not re.fullmatch(r"[-: ]*", "".join(r))]
def snowbird():   # Snowbird publishes these for programs to read
    B = "https://api.snowbird.com/api/v1/dor/agent-friendly/"
    L = table(B + "lifts"); T = [t for t in table(B + "trails") if not re.search(r"trails?$", t["Sector"], re.I)]
    op = lambda x: x["Status"].lower().startswith("open")
    hold = [l["Name"] for l in L if "hold" in l["Status"].lower()]
    try: s = text(B + "snow-reports"); n24 = num(re.search(r"24 Hour Total:\s*([\d.]+)", s)[1])
    except Exception as e: n24 = None; print("   snow report:", str(e)[:120])
    if DEBUG:
        from collections import Counter
        print("   ", Counter((t["Sector"], t["Status"]) for t in T), Counter(t["Difficulty"] for t in T), Counter(l["Status"] for l in L), len(T), [t["Name"] for t in T if re.search("bald|bound|travers|provo|connect|gulch", t["Name"], re.I)], s[:900])
    return {"lifts": [sum(map(op, L)), len(L)], "trails": [sum(map(op, T)), len(T)], "n24": n24, "lifts_hold": hold,
            "lifts_closed": [l["Name"] for l in L if not op(l) and l["Name"] not in hold],
            "areas": place([(t["Name"], t["Status"].capitalize()) for t in T], BIRD_AREAS)}

def brighton():
    J = json.loads(text("https://www.brightonresort.com/api/reportpal?resortName=brighton&useReportPal=true")); C = J["currentConditions"]; R = C["resortwide"]
    L = [l for a in J["facilities"]["areas"]["area"] for l in ((a.get("lifts") or {}).get("lift") or [])]
    st = lambda l: str(l.get("status")).lower()
    s24 = C["resortLocations"]["location"][0].get("snow24Hours") or {}
    print("   ", [(l.get("name"), l.get("status")) for l in L], s24) if DEBUG else 0
    return {"lifts": [R["numLiftsOpen"], R["numLiftsTotal"]], "trails": [R["numTrailsOpen"], R["numTrailsTotal"]], "n24": num(s24.get("inches")),
            "lifts_closed": [l["name"] for l in L if st(l).startswith("closed")], "lifts_hold": [l["name"] for l in L if "hold" in st(l)],
            "uphill": J["operations"].get("uphillStatus"), "upd": when(J["updated"])}

plain = lambda h: re.sub(r"(\| ?)+", "| ", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"<(script|style|svg)\b.*?</\1>", "", h, flags=re.S)))))
def solitude():   # Solitude's own report needs a private key, so this is what it reports to Ski Utah
    h = text("https://www.skiutah.com/members/solitude/snowreport")
    n = lambda what: [int(x) for x in re.search(r'"value":\s*"(\d+)/(\d+)"[^>]*?aria-label="amount of ' + what, h).groups()]
    p = plain(h); u = re.search(r"updated \| (20\d\d-\d\d-\d\d \d\d:\d\d[^|]*)\|", p); s = re.search(r"Past 24 HR\| (\d+)", p)
    return {"lifts": n("lift"), "trails": n("terrain"), "n24": num(s and s[1]), "lifts_closed": [], "lifts_hold": [], "areas": [], "via": "Ski Utah", "upd": u and when(u[1].strip())}

SKIUTAH = {"Deer Valley": [40.637, -111.478], "Park City Mountain": [40.651, -111.508], "Snowbasin": [41.216, -111.857], "Powder Mountain": [41.379, -111.781], "Sundance": [40.392, -111.579], "Nordic Valley": [41.311, -111.865]}
def skiutah():
    p = plain(text("https://www.skiutah.com/snowreport"))
    found = re.findall(r"\| ([^|]+)\| ([^|]+)\| Updated \| (20\d\d[^|]+)\| at \|(.*?)view full snow report", p); rows = []; ups = []
    if DEBUG: print("   ", [f[:3] for f in found])
    for n, ll in SKIUTAH.items():
        f = [f for f in found if f[0].strip().startswith(n)]
        if not f: print("   Ski Utah has no entry for", n); continue
        _, st, up, body = f[0]; s = re.search(r"24 hours\| (\d+)", body)
        st = re.sub(r":00|\s*[AP]M", "", st.strip()).replace(" - ", "–"); ups.append(dt.datetime.fromisoformat(up.strip()))
        rows.append([n, st, num(s and s[1]) or 0, ll])
    if not rows: raise RuntimeError("no resorts found on the Ski Utah page")
    a, b = when(iso(min(ups))), when(iso(max(ups)))
    return {"as_of": a if a == b else f"{a} to {b}", "rows": rows}

def solitude_stake(prev):   # a live video; YouTube keeps a recent still of it
    h = text("https://www.solitudemountain.com/mountain-and-village/webcams")
    ids = list(dict.fromkeys(re.findall(r"youtube\.com/embed/([\w-]{11})", h)))
    for i in ids:
        try: t = json.loads(text(f"https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={i}"))["title"]
        except Exception as e: print("   ", i, str(e)[:80]); continue
        if DEBUG: print("   ", i, t)
        if "stake" in t.lower(): return f"https://i.ytimg.com/vi/{i}/maxresdefault_live.jpg"
    raise RuntimeError("no snow stake video on the webcams page")

BRIGHTON_STAKE = {"img": "cam/stake_brighton.jpg", "t": None, "src": "https://www.youtube.com/live/Td_TS5-mCSI", "note": "tap for live video", "vid": "Td_TS5-mCSI"}
def brighton_stake(prev):   # also a live video, but Brighton's own pages don't list it
    still = "https://i.ytimg.com/vi/%s/sddefault_live.jpg"
    prev["note"] = BRIGHTON_STAKE["note"]
    # A restarted stream can get a new address. If the picture is gone or hasn't changed for two hours, look on Brighton's channel.
    try:
        r = get(still % prev["vid"]); same = hashlib.sha256(r.data).hexdigest() == prev.get("sha")
        if not same or (NOW - dt.datetime.fromisoformat(prev["t"].replace("Z", "+00:00"))).total_seconds() < 7200: return r
    except RuntimeError as e: r = None; print("   Brighton stake:", e)
    vid = find_live_stake(text("https://www.youtube.com/@brightonresort9647/streams"))
    if not vid or vid == prev["vid"]:
        if r: return r
        raise RuntimeError("no live snow stake video on Brighton's channel")
    r = get(still % vid); prev.update(vid=vid, src="https://www.youtube.com/live/" + vid); print("   Brighton stake moved to", vid)
    return r
def find_live_stake(h):   # the live video with "stake" in its title on a channel's Live page
    for part in h.split('"lockupViewModel":')[1:]:
        title = re.search(r'"lockupMetadataViewModel":\{"title":\{"content":"([^"]+)"', part); vid = re.search(r'"videoId":"([\w-]{11})"', part)
        if title and vid and "stake" in title[1].lower() and "BADGE_STYLE_LIVE" in part: return vid[1]

def stake(name, url, prev):
    u = url(prev) if callable(url) else url
    r = get(u) if isinstance(u, str) else u; sha = hashlib.sha256(r.data).hexdigest()
    if prev.get("sha") == sha and os.path.exists(f"stake/stake_{name}.jpg"): return {}   # same picture as last time: keep its time
    im = Image.open(io.BytesIO(r.data)).convert("RGB")
    if im.width * 3 == im.height * 4: im = im.crop((0, im.height // 8, im.width, im.height - im.height // 8))   # YouTube pads 16:9 video to 4:3
    im.thumbnail((960, 960)); os.makedirs("stake", exist_ok=True)
    im.save(f"stake/stake_{name}.jpg", quality=80)
    lm = r.headers.get("Last-Modified")
    t = dt.datetime.strptime(lm, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=dt.timezone.utc) if lm else NOW
    return {"t": iso(t), "sha": sha}
STAKES = {"Alta": ("alta", "https://alta-webcams.sfo3.cdn.digitaloceanspaces.com/Collins_Snow_Stake.jpg"),
          "Snowbird": ("snowbird", "https://img.hdrelay.com/frames/8611e276-7ee5-42c0-b8cd-d9e1890e1cd4/default/last.jpg"),
          "Brighton": ("brighton", brighton_stake), "Solitude": ("solitude", solitude_stake)}
SOURCE = {"Alta": alta, "Snowbird": snowbird, "Brighton": brighton, "Solitude": solitude}

DEBUG = "--debug" in sys.argv
if __name__ == "__main__":
    D = json.load(open("resorts.json")); old = D["read"]; bad = []
    for r in D["resorts"]:
        n = r["n"]; r.setdefault("t", old)
        try: new = SOURCE[n](); r.pop("hours", None); r.update({"upd": None, "uphill": None, **new, "t": iso(NOW)}); print("OK  ", n, r["lifts"], r.get("trails"), r["n24"])
        except Exception as e: bad.append(n); print("FAIL", n, repr(e)[:200])
        if n in STAKES:
            s = r.get("stake") or dict(BRIGHTON_STAKE)   # the bundled file has none for Brighton
            try: s.update(stake(*STAKES[n], s)); r["stake"] = s; print("OK  ", n, "stake", s["t"])
            except Exception as e: bad.append(n + " stake"); print("FAIL", n, "stake", repr(e)[:200])
    try: D["skiutah"].update(skiutah(), t=iso(NOW)); print("OK   Ski Utah", D["skiutah"]["as_of"], [q[:3] for q in D["skiutah"]["rows"]])
    except Exception as e: D["skiutah"].setdefault("t", old); bad.append("Ski Utah"); print("FAIL Ski Utah", repr(e)[:200])
    D["read"] = max(r["t"] for r in D["resorts"])
    json.dump(D, open("resorts.json.tmp", "w"), ensure_ascii=False, indent=1); os.replace("resorts.json.tmp", "resorts.json")
    if bad: print("kept last good:", ", ".join(bad)); sys.exit(1)
