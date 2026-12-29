"""Hourly refresh: fetch every source, rebuild data.json, copy into ../site. Any step that fails keeps the last good file."""
import subprocess, json, time, datetime as dt, shutil, sys, os
from concurrent.futures import ThreadPoolExecutor
os.chdir(os.path.dirname(os.path.abspath(__file__)))
STEPS = [
  ("stations, forecast grid, NWS products, UDOT", ["python3", "fetch_all.py"], 600),
  ("forecast grid file", ["python3", "-c", "import json;d=json.load(open('data_all.json'));json.dump(d['grid'],open('grid_all.json','w'))"], 60),
  ("station history (analysis)", ["python3", "ana/fetch.py"], 300),
  ("Open-Meteo models, ridge winds, UV", ["python3", "fetch_openmeteo.py"], 400),
  ("NOAA snowfall analysis", ["python3", "fetch_nohrsc.py"], 300),
  ("snowfall grid", ["python3", "nohrsc.py"], 120),
  ("station analysis", ["python3", "ana/analyze.py"], 300),
  ("next storm", ["python3", "ns/storm.py"], 120),
  ("pre-storm wind", ["python3", "sh.py"], 300),
  ("critical weather", ["python3", "crit.py"], 300),
  ("Brief strips", ["python3", "strip.py"], 300),
  ("UAC forecasts & observations", ["python3", "fetch_uac.py"], 300),
  ("UAC parse", ["python3", "uac_api.py"], 120),
  ("Alta lifts & road", ["python3", "alta.py"], 120),
  ("air quality", ["python3", "aq.py"], 180),
  ("NWS mountain weather, SNOTEL history", ["python3", "fetch_misc.py"], 180),
  "wait for radar",
  ("build pass 1", ["python3", "build3.py"], 300),
  ("drive times & storm window", ["python3", "home.py"], 300),
  ("wind vs normal", ["python3", "windanom.py"], 600),
  ("build final", ["python3", "build3.py"], 300),
]
RADAR = ("radar & satellite", ["python3", "radar2.py"], 300)   # needs nothing from the other steps, so it runs beside them
log = []; t0 = time.time()
def step(name, cmd, to):
    s = time.time(); out = ""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=to)
        ok = r.returncode == 0; out = r.stdout; tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
    except subprocess.TimeoutExpired: ok, tail = False, ["timed out"]
    log.append({"step": name, "ok": ok, "sec": round(time.time() - s, 1), "note": " | ".join(tail)[:300]})
    print(("OK  " if ok else "FAIL"), f"{time.time()-s:6.1f}s", name, "" if ok else "→ " + " | ".join(tail)[:300], flush=True)
    if name.startswith("stations,"): print("     " + ", ".join(l[5:] for l in out.splitlines() if l.startswith("time ")), flush=True)
with ThreadPoolExecutor(1) as side:
    radar = side.submit(step, *RADAR)
    for x in STEPS:
        if x == "wait for radar": radar.result()
        else: step(*x)
d = json.load(open("data.json"))   # sanity: valid JSON with the keys the page needs
need = ["fetched", "wx", "snotel", "grid", "uac", "tiles"]
missing = [k for k in need if not d.get(k)]
if missing: print("data.json missing", missing); sys.exit(1)
shutil.copy("data.json", "../site/data.json")
json.dump({"refreshed": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "seconds": round(time.time() - t0), "steps": log}, open("../site/status.json", "w"), indent=1)
print("done in", round(time.time() - t0), "s;", sum(not x["ok"] for x in log), "steps kept last good data")
