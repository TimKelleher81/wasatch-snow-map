"""Hourly refresh: fetch every source, rebuild data.json, copy into ../site. Any step that fails keeps the last good file.
Radar (radar2.py) and road cams (cams.py) run on their own; assemble.py puts the three together."""
import subprocess, json, time, datetime as dt, shutil, sys, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
STEPS = [
  ("stations, forecast grid, NWS products, UDOT", ["python3", "fetch_all.py"], 600),
  ("forecast grid file", ["python3", "-c", "import json;d=json.load(open('data_all.json'));json.dump(d['grid'],open('grid_all.json','w'))"], 60),
  ("station history (analysis)", ["python3", "ana/fetch.py"], 150),
  ("Open-Meteo models, ridge winds, UV", ["python3", "fetch_openmeteo.py"], 400),
  ("NOAA snowfall analysis", ["python3", "fetch_nohrsc.py"], 300),
  ("snowfall grid", ["python3", "nohrsc.py"], 120),
  ("station analysis", ["python3", "ana/analyze.py"], 300),
  ("next storm", ["python3", "ns/storm.py"], 120),
  ("pre-storm wind", ["python3", "sh.py"], 60),
  ("critical weather", ["python3", "crit.py"], 60),
  ("Brief strips", ["python3", "strip.py"], 60),
  ("UAC forecasts & observations", ["python3", "fetch_uac.py"], 300),
  ("UAC parse", ["python3", "uac_api.py"], 120),
  ("Alta lifts & road", ["python3", "alta.py"], 120),
  ("resort status & snow stakes", ["python3", "resorts.py"], 180),
  ("air quality", ["python3", "aq.py"], 180),
  ("NWS mountain weather, SNOTEL history", ["python3", "fetch_misc.py"], 180),
  ("build pass 1", ["python3", "build3.py"], 300),
  ("drive times & storm window", ["python3", "home.py"], 300),
  ("wind vs normal", ["python3", "windanom.py"], 600),
  ("build final", ["python3", "build3.py"], 300),
]
# These ask USDA for snow sensor data. When it is down they would only wait and time out, so skip them and keep their last data.
USDA = {"station history (analysis)", "pre-storm wind", "critical weather", "Brief strips"}
usda_down = False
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
for name, cmd, to in STEPS:
    if usda_down and name in USDA:
        log.append({"step": name, "ok": False, "sec": 0, "note": "skipped: USDA snow sensor data is not answering"}); print("SKIP        ", name, "(USDA is down)", flush=True); continue
    if usda_down and name.endswith("SNOTEL history"): to = 45   # its weather service part comes first and is quick
    step(name, cmd, to)
    if name.startswith("stations,"): usda_down = not log[-1]["ok"] or any(e.startswith("snotel failed") for e in json.load(open("data_all.json"))["errors"])
d = json.load(open("data.json"))   # sanity: valid JSON with the keys the page needs
need = ["fetched", "wx", "snotel", "grid", "uac", "tiles"]
missing = [k for k in need if not d.get(k)]
if missing: print("data.json missing", missing); sys.exit(1)
shutil.copy("data.json", "../site/data.json")
json.dump({"refreshed": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "seconds": round(time.time() - t0), "steps": log}, open("../site/status.json", "w"), indent=1)
print("done in", round(time.time() - t0), "s;", sum(not x["ok"] for x in log), "steps kept last good data")
