import urllib3,re,json
H=urllib3.PoolManager();UA={"User-Agent":"Mozilla/5.0 (compatible; wasatch-snow-map)","Accept":"*/*"}
def g(u,h={}):
    try: r=H.request("GET",u,headers={**UA,**h},timeout=20,retries=urllib3.Retry(connect=1,read=0,redirect=4)); return r.status,r.data,dict(r.headers)
    except Exception as e: return 0,str(e)[:200].encode(),{}
T=lambda b:b.decode("utf-8","replace")
print("START")
s,b,h=g("https://v4.mtnfeed.com/robots.txt"); print("ROB mtnfeed",s,T(b)[:200].replace("\n","|"))
s,b,h=g("https://v4.mtnfeed.com/static/js/main.js");t=T(b)
for w in("mtnpowder.com","resortPath","resorts/","bearerToken","feed"):
    for m in list(re.finditer(re.escape(w),t))[:3]: print("MJS",w,"::",t[max(0,m.start()-160):m.start()+260].replace("\n"," "))
for u in("https://v4.mtnfeed.com/resorts/solitude.json",):
    s,b,h=g(u); x=re.sub(r'("bearerToken":\s*")[^"]+',r'\1***',T(b)); print("SOLJSON",s,h.get("Content-Type"),len(b),x[:1500])
s,b,h=g("https://img.hdrelay.com/frames/8611e276-7ee5-42c0-b8cd-d9e1890e1cd4/default/last.jpg"); print("SBSTAKE",s,h.get("Content-Type"),len(b),h.get("Last-Modified"))
s,b,h=g("https://alta-webcams.sfo3.cdn.digitaloceanspaces.com/Collins_Snow_Stake.jpg"); print("ALTASTAKE",{k:v for k,v in h.items() if k.lower() in("date","last-modified","etag","age","cache-control")})
s,b,h=g("https://www.skiutah.com/snowreport");t=T(b)
i=t.find("/members/nordic-valley/snowreport"); 
for m in re.finditer(r"/members/([a-z-]+)/snowreport",t): pass
txt=re.sub(r"\s+"," ",re.sub(r"<[^>]+>","|",re.sub(r"<script.*?</script>|<style.*?</style>","",t,flags=re.S))); txt=re.sub(r"(\| ?)+","| ",txt)
j=txt.find("Snow Report"); k=txt.find("Powder Mountain"); print("SKIU",txt[max(0,k-1800):k+1800])
print("SKIU2",[txt[m.start()-200:m.start()+300] for m in list(re.finditer(r"Updated|updated|Opening|Lifts",txt))[:5]])
s,b,h=g("https://www.skiutah.com/members/powder-mountain/snowreport");t=T(b)
txt=re.sub(r"\s+"," ",re.sub(r"<[^>]+>","|",re.sub(r"<script.*?</script>|<style.*?</style>","",t,flags=re.S))); txt=re.sub(r"(\| ?)+","| ",txt); 
for w in("Lifts","Hours","pdated","Status","24"): 
    for m in list(re.finditer(w,txt))[:2]: print("PM",w,"::",txt[max(0,m.start()-150):m.start()+250])
s,b,h=g("https://www.skiutah.com/members/brighton/snowreport");t=T(b);txt=re.sub(r"\s+"," ",re.sub(r"<[^>]+>","|",re.sub(r"<script.*?</script>|<style.*?</style>","",t,flags=re.S))); txt=re.sub(r"(\| ?)+","| ",txt); k=txt.find("Lifts Open"); print("BRISU",s,txt[max(0,k-900):k+900])
s,b,h=g("https://www.solitudemountain.com/mountain-and-village/webcams");t=T(b)
for m in list(re.finditer("Solitude Snow Stake",t))[:1]: print("SOLSTK",re.findall(r'(?:src|href)="([^"]+)"',t[m.start()-2500:m.start()]))
