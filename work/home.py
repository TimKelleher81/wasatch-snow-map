"""Free-flow drive times (OSRM) from home and from the UDOT signs to the canyon tops; plus the last storm's window."""
import json, urllib.request
D = json.load(open("data.json"))
HOME = {"label": "Home · ~3800 S 3600 E", "ll": [40.6905, -111.8055]}
TOPS = {"lcc": [40.5884, -111.6380], "bcc": [40.5980, -111.5832]}   # Alta (Wildcat/Collins base), Brighton loop
def osrm(a, b):
    u = f"https://router.project-osrm.org/route/v1/driving/{a[1]},{a[0]};{b[1]},{b[0]}?overview=false"
    r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "wasatch-snow-map"}), timeout=30).read())
    return round(r["routes"][0]["duration"] / 60, 1), round(r["routes"][0]["distance"] / 1609.34, 1)
out = {"label": HOME["label"], "ll": HOME["ll"], "home": {k: osrm(HOME["ll"], v) for k, v in TOPS.items()}, "signs": {}}
for s in D["udot"]["signs"]:
    t = s["t"]
    if "CANYON TOP" not in t: continue
    key = t.split(",")[0]
    out["signs"][key] = {k: osrm([s["lat"], s["lon"]], v) for k, v in TOPS.items()}
# last storm: onset from the pre-storm wind analysis (LCC/BCC), end = when Atwater SWE reached its storm max (−0.1″)
sh = {a["area"]: a["onset"] for a in D["sh"]["areas"] if a.get("onset")}
# One canyon alone is enough. With no onset in either, the last storm on file is still the last storm.
onsets = [sh[a] for a in ("Little Cottonwood", "Big Cottonwood") if sh.get(a)]
at = [s for s in D["snotel"] if s["n"] == "Atwater"][0]["swe"]
if onsets:
    start = min(onsets)
    after = [(t, v) for t, v in at if v is not None and t >= start[:13]]
    end = after[0][0] if after else start
    for k in range(3, len(after)):
        if after[k][1] - after[k-3][1] >= 0.15: end = after[k][0]   # last hour of a ≥0.15″/3 h rise (ignores pillow creep)
    out["storm"] = {"start": start, "end": end.replace("Z", ":00+00:00") if end.endswith("Z") else end, "src": "Onset: first hour of steady snow at Cottonwood SNOTEL/stations; end: last hour Atwater SNOTEL water rose ≥0.15″ in 3 h"}
else:
    try: out["storm"] = json.load(open("home.json"))["storm"]
    except (OSError, KeyError, ValueError): pass   # none on file: the page leaves the storm dates out
json.dump(out, open("home.json", "w"), indent=1); print(json.dumps(out, indent=1))
