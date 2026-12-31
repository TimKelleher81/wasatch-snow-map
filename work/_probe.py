import re,json,base64,io,resorts as R
from PIL import Image
V="Td_TS5-mCSI"
def oe(i):
    try: j=json.loads(R.text(f"https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={i}")); return j["title"],j["author_name"],j["author_url"]
    except Exception as e: return str(e)[:90]
print("START",oe(V))
for q in("maxresdefault_live","hqdefault_live","maxresdefault"):
    try:
        r=R.get(f"https://i.ytimg.com/vi/{V}/{q}.jpg"); im=Image.open(io.BytesIO(r.data)); print(q,im.size,r.headers.get("Last-Modified"),r.headers.get("Cache-Control"))
        if q[0:4]=="maxr": im.thumbnail((420,420)); b=io.BytesIO(); im.save(b,"JPEG",quality=55); print("IMG",q+".jpg",base64.b64encode(b.getvalue()).decode())
    except Exception as e: print(q,str(e)[:100])
for u in("https://www.brightonresort.com/webcams","https://www.brightonresort.com/cams","https://www.brightonresort.com/mountain-cams","https://www.brightonresort.com/conditions","https://www.skiutah.com/members/brighton/snowreport","https://www.skiutah.com/members/brighton/webcams"):
    try: t=R.text(u)
    except Exception as e: print(u,str(e)[:90]); continue
    ids=set(re.findall(r'(?:embed/|v=|live/|youtu\.be/|cameraId\\?"\s*:\s*\\?")([\w-]{11})(?![\w-])',t)); print(u,len(t),V in t,re.findall(r'href="([^"]*cam[^"]*)"',t)[:6])
    for i in ids: print("   ",i,oe(i))
    k=t.find(V)
    if k>0: print("CTX",t[max(0,k-400):k+200].replace("\n"," "))
