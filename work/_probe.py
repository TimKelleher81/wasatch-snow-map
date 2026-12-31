import urllib3,re,json
H=urllib3.PoolManager();UA={"User-Agent":"Mozilla/5.0 (compatible; wasatch-snow-map)","Accept":"*/*"}
def g(u,h={}):
    try: r=H.request("GET",u,headers={**UA,**h},timeout=20,retries=urllib3.Retry(connect=1,read=0,redirect=4)); return r.status,r.data,dict(r.headers)
    except Exception as e: return 0,str(e)[:200].encode(),{}
T=lambda b:b.decode("utf-8","replace")
print("START")
s,b,h=g("https://api.snowbird.com/robots.txt"); print("ROB",s,T(b)[:300])
for k in("lifts","trails","snow-reports"):
    s,b,h=g("https://api.snowbird.com/api/v1/dor/agent-friendly/"+k); print("\nSB",k,s,h.get("Content-Type"),len(b)); t=T(b); print(t[:2500]);
    for w in("Cirque","Baldy","Provo","Boundary","Connection"):
        for m in list(re.finditer(w,t))[:2]: print("   >",w,t[max(0,m.start()-120):m.start()+260].replace("\n"," "))
s,b,h=g("https://www.snowbird.com/the-mountain/mountain-report/lift-trail-report/");t=T(b)
for m in list(re.finditer("agent-friendly",t))[:2]: print("SBCTX",t[max(0,m.start()-500):m.start()+300].replace("\n"," "))
for u in("https://alta-webcams.sfo3.cdn.digitaloceanspaces.com/Collins_Snow_Stake.jpg","https://b15.hdrelay.com/camera/544432bd-3910-4888-aa9f-14b6f51a7eb5/snapshot"):
    s,b,h=g(u); print("IMG",u[-50:],s,h.get("Content-Type"),len(b),h.get("Last-Modified"),b[:4])
s,b,h=g("https://www.snowbird.com/the-mountain/webcams/view-all-webcams/");t=T(b)
for m in list(re.finditer("hdrelay",t))[:2]: print("CAMCTX",t[max(0,m.start()-300):m.start()+200].replace("\n"," "))
s,b,h=g("https://v4.mtnfeed.com/static/js/main.js");t=T(b); print("\nMTN",s,len(t))
for m in sorted({x for x in re.findall(r"[\"'`]((?:https?:)?//[^\"'`\s]{5,140}|/[a-z][\w/.-]*(?:feed|json|api|status|report)[\w/.?=&${}-]*)[\"'`]",t) if "w3.org" not in x})[:50]: print("  ",m[:170])
s,b,h=g("https://www.solitudemountain.com/mountain-and-village/conditions-and-maps");t=T(b)
for m in list(re.finditer("mtnfeed",t))[:4]: print("SOLCTX",t[max(0,m.start()-300):m.start()+400].replace("\n"," "))
s,b,h=g("https://www.brightonresort.com/conditions");t=T(b)
js=sorted({x for x in re.findall(r'/_next/static/chunks/[^"\\\s]+\.js',t)}); print("\nBRI chunks",len(js)); hits=set()
for j in js[:70]:
    s,b,h=g("https://www.brightonresort.com"+j); x=T(b)
    for m in re.findall(r'["\'`]((?:https?://[^"\'`\s]*|/api/[^"\'`\s]*))["\'`]',x):
        if re.search(r"api|feed|report|lift|status|condition",m,re.I) and not re.search("sanity|google|facebook|w3.org",m): hits.add(m[:170])
print("\n".join(sorted(hits)[:60]))
