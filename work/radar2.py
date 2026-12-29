"""Radar loop (IEM NEXRAD n0q mosaic, 10-min steps), GOES-West IR and visible over the coverage box."""
import io, json, math, os, urllib.request, datetime as dt
from PIL import Image
from tiles import W, E, S, N, OX, OY, tx, ty
Z = 9
def tile(lay, x, y):
    u = f"https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/{lay}/{Z}/{x}/{y}.png"
    return Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "WasatchBriefing/0.3"}), timeout=40).read())).convert("RGBA")
def mosaic(lay):
    x0, x1, y0, y1 = tx(W, Z), tx(E, Z), ty(N, Z), ty(S, Z)
    M = Image.new("RGBA", ((int(x1) // 256 - int(x0) // 256 + 1) * 256, (int(y1) // 256 - int(y0) // 256 + 1) * 256))
    for x in range(int(x0) // 256, int(x1) // 256 + 1):
        for y in range(int(y0) // 256, int(y1) // 256 + 1): M.paste(tile(lay, x, y), ((x - int(x0) // 256) * 256, (y - int(y0) // 256) * 256))
    return M.crop((int(x0) % 256, int(y0) % 256, int(x0) % 256 + int(x1 - x0), int(y0) % 256 + int(y1 - y0)))
os.makedirs("t", exist_ok=True)
valid = dt.datetime.fromisoformat(json.loads(urllib.request.urlopen(urllib.request.Request("https://mesonet.agron.iastate.edu/data/gis/images/4326/USCOMP/n0q_0.json", headers={"User-Agent": "x"})).read())["meta"]["valid"].replace("Z", "+00:00"))
f = 2 ** (Z - 11)
box = [round(tx(W, Z) / f - OX, 2), round(ty(N, Z) / f - OY, 2), round((tx(E, Z) - tx(W, Z)) / f, 2), round((ty(S, Z) - ty(N, Z)) / f, 2)]
frames = []
for m in (50, 40, 30, 20, 10, 0):
    lay = "nexrad-n0q-900913" + (f"-m{m:02d}m" if m else "")
    fn = f"t/radar_{m:02d}.png"; mosaic(lay).save(fn); frames.append([fn, (valid - dt.timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%MZ")])
mosaic("goes-west-ir-4km-900913").save("t/goes_ir.png")
mosaic("goes-west-vis-1km-900913").convert("RGB").save("t/goes_vis.jpg", "JPEG", quality=80)
now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
json.dump({"box": box, "radar": frames, "radar_note": "IEM CONUS N0Q mosaic; frame times = mosaic valid time minus offset", "ir": "t/goes_ir.png", "vis": "t/goes_vis.jpg", "sat_fetched": now}, open("rx.json", "w"))
print(box, frames[-1], now)
