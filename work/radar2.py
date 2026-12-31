"""Radar loop (IEM NEXRAD n0q mosaic, 10-min steps), GOES-West IR and visible over the coverage box."""
import io, json, math, os, time, urllib3, datetime as dt
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from tiles import W, E, S, N, OX, OY, tx, ty
Z = 9
HTTP = urllib3.PoolManager(maxsize=3)   # reuse a few open connections: IEM is slow to accept new ones
def fetch(u, tries=4):
    for i in range(tries):
        try:
            r = HTTP.request("GET", u, headers={"User-Agent": "WasatchBriefing/0.3"}, timeout=40, retries=urllib3.Retry(connect=0, read=0, redirect=3))   # IEM sometimes redirects a tile
            if r.status != 200: raise RuntimeError(f"HTTP {r.status} {u}")
            return r.data
        except Exception as e:
            err = e; time.sleep(1.5 * (i + 1))
    raise err
def tile(lay, x, y):
    return Image.open(io.BytesIO(fetch(f"https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/{lay}/{Z}/{x}/{y}.png"))).convert("RGBA")
POOL = ThreadPoolExecutor(3)   # three tiles at a time, to stay polite to IEM
def mosaic(lay):
    x0, x1, y0, y1 = tx(W, Z), tx(E, Z), ty(N, Z), ty(S, Z)
    X = range(int(x0) // 256, int(x1) // 256 + 1); Y = range(int(y0) // 256, int(y1) // 256 + 1)
    M = Image.new("RGBA", (len(X) * 256, len(Y) * 256)); at = [(x, y) for x in X for y in Y]
    for (x, y), im in zip(at, POOL.map(lambda p: tile(lay, *p), at)): M.paste(im, ((x - X[0]) * 256, (y - Y[0]) * 256))
    return M.crop((int(x0) % 256, int(y0) % 256, int(x0) % 256 + int(x1 - x0), int(y0) % 256 + int(y1 - y0)))
os.makedirs("t", exist_ok=True)
valid = dt.datetime.fromisoformat(json.loads(fetch("https://mesonet.agron.iastate.edu/data/gis/images/4326/USCOMP/n0q_0.json"))["meta"]["valid"].replace("Z", "+00:00"))
f = 2 ** (Z - 11)
box = [round(tx(W, Z) / f - OX, 2), round(ty(N, Z) / f - OY, 2), round((tx(E, Z) - tx(W, Z)) / f, 2), round((ty(S, Z) - ty(N, Z)) / f, 2)]
frames, imgs = [], []   # save only once every image has arrived, so pictures and time labels always match
for m in (50, 40, 30, 20, 10, 0):
    lay = "nexrad-n0q-900913" + (f"-m{m:02d}m" if m else "")
    fn = f"t/radar_{m:02d}.png"; imgs.append((fn, mosaic(lay))); frames.append([fn, (valid - dt.timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%MZ")])
ir = mosaic("goes-west-ir-4km-900913"); vis = mosaic("goes-west-vis-1km-900913").convert("RGB")
for fn, im in imgs: im.save(fn)
ir.save("t/goes_ir.png"); vis.save("t/goes_vis.jpg", "JPEG", quality=80)
now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
json.dump({"box": box, "radar": frames, "radar_note": "IEM CONUS N0Q mosaic; frame times = mosaic valid time minus offset", "ir": "t/goes_ir.png", "vis": "t/goes_vis.jpg", "sat_fetched": now}, open("rx.json", "w"))
print(box, frames[-1], now)
