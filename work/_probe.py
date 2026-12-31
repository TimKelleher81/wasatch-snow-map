import re,json,base64,io,resorts as R
from PIL import Image
V="Td_TS5-mCSI"; print("START")
for q in("hq720_live","sddefault_live","hqdefault_live","hq720"):
    try:
        r=R.get(f"https://i.ytimg.com/vi/{V}/{q}.jpg"); im=Image.open(io.BytesIO(r.data)); print(q,im.size,len(r.data))
        im.thumbnail((420,420)); b=io.BytesIO(); im.convert("RGB").save(b,"JPEG",quality=55); print("IMG",q+".jpg",base64.b64encode(b.getvalue()).decode())
    except Exception as e: print(q,str(e)[:100])
t=R.text("https://www.youtube.com/robots.txt"); print("ROB",t[:900].replace("\n","|"))
t=R.text("https://www.youtube.com/@brightonresort9647/streams"); print(len(t),V in t)
for m in list(re.finditer(V,t))[:6]: print("CTX",t[max(0,m.start()-150):m.start()+500].replace("\n"," "))
print("TITLES",re.findall(r'.{0,60}[Ss]take.{0,60}',t)[:8])
