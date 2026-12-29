import gzip,urllib.request,urllib3,json,re,time,statistics as S
from concurrent.futures import ThreadPoolExecutor
UA={"User-Agent":"WasatchBriefing/0.3 (private guide briefing tool)","Accept":"*/*"}
P=urllib3.PoolManager(maxsize=8)
def a(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=45).read()
    return gzip.decompress(r) if r[:2]==b"\x1f\x8b" else r
def b(u):
    r=P.request("GET",u,headers=UA,timeout=45,retries=False); assert r.status==200,r.status; return r.data
def run(name,f,us,n):
    T=[];bad=[]
    def one(u):
        t=time.time()
        try: f(u)
        except Exception as e: bad.append(type(e).__name__+str(e)[:60])
        T.append(time.time()-t)
    t=time.time()
    with ThreadPoolExecutor(n) as x: list(x.map(one,us))
    print(f"{name:34s} n={len(us)} threads={n} total={time.time()-t:.1f}s median={S.median(T):.2f} max={max(T):.1f} errors={len(bad)} {bad[:2]}",flush=True)
B="https://udottraffic.utah.gov"
c=json.loads(a(B+"/map/mapIcons/Cameras").decode("utf-8-sig"))["item2"]
c=[x for x in c if 40.15<x["location"][0]<41.45 and -112.15<x["location"][1]<-110.60]; print("cameras in box",len(c),flush=True)
print("icon keys",list(c[0]),flush=True)
tip=[f"{B}/tooltip/Cameras/{x['itemId']}?lang=en" for x in c]
print(re.sub(r"\s+"," ",a(tip[0]).decode("utf-8","ignore"))[:500],flush=True)
img=[]
for u in tip[100:140]:
    try: img+=re.findall(r'data-lazy="(/map/Cctv/\d+)"',a(u).decode("utf-8","ignore"))[:1]
    except Exception as e: print(e)
img=[B+i for i in img]
run("udot tooltip urllib",a,tip[:24],4); run("udot tooltip pooled",b,tip[24:48],4)
k=len(img)//2
run("udot photo urllib",a,img[:k],4); run("udot photo pooled",b,img[k:],4)
z=[f"https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/nexrad-n0q-900913{m}/9/{x}/{y}.png" for m in("","-m10m") for x in(96,97,98) for y in(191,192)]
run("udot tooltip pooled",b,tip[48:80],8); run("udot photo pooled",b,img,8)
run("iem tile urllib x1",a,z[:6],1); run("iem tile pooled x1",b,z[6:],1)
z2=[u.replace("m10m","m20m") for u in z[6:]]; run("iem tile pooled x3",b,z2,3)
w="https://mesonet.agron.iastate.edu/cgi-bin/wms/nexrad/n0q.cgi?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS=nexrad-n0q-900913&STYLES=&SRS=EPSG:3857&BBOX=-12484480,4887000,-12311900,5079000&WIDTH=565&HEIGHT=628&FORMAT=image/png&TRANSPARENT=TRUE"
run("iem wms whole box",a,[w,w.replace("900913&S","900913-m10m&S")],1)
