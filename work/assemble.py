"""Put the site together from the newest finished piece of each kind: main data, radar, road cams.
Writes ../site/data.json and ../site/cam/*.jpg. Radar pictures are already in ../site/t."""
import glob, json, os, shutil
os.chdir(os.path.dirname(os.path.abspath(__file__)))
D = json.load(open("data.json"))
D["rx"] = json.load(open("rx.json"))
D["udot"]["cams"] = []
for f in glob.glob("../site/cam/[0-9]*.jpg"): os.remove(f)
if os.path.exists("cams.json"):
    C = json.load(open("cams.json"))
    D["udot"]["cams"] = [c for c in C["cams"] if os.path.exists(c["f"])]; D["udot"]["cams_t"] = C["fetched"]
    for c in D["udot"]["cams"]: shutil.copy(c["f"], "../site/cam/")
for f in glob.glob("stake/*.jpg"): shutil.copy(f, "../site/cam/")   # snow stake photos, from resorts.py
json.dump(D, open("../site/data.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("site: data", D["fetched"], "| radar", D["rx"]["radar"][-1][1], "| cams", len(D["udot"]["cams"]), D["udot"].get("cams_t"))
