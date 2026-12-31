import urllib3,re,json,sys
H=urllib3.PoolManager();UA={"User-Agent":"Mozilla/5.0 (compatible; wasatch-snow-map)","Accept":"text/html,*/*"}
def g(u):
    try: r=H.request("GET",u,headers=UA,timeout=30,retries=urllib3.Retry(connect=1,read=0,redirect=4)); return r.status,r.data.decode("utf-8","replace"),dict(r.headers)
    except Exception as e: return 0,str(e)[:200],{}
sites={"alta":("https://www.alta.com/lift-terrain-status",["window.Alta","High Traverse","Keyhole"]),
"altaweather":("https://www.alta.com/weather",["Snow_Stake","snow stake"]),
"snowbird":("https://www.snowbird.com/the-mountain/mountain-report/lift-trail-report/",["Cirque Traverse","High Baldy","Road to Provo","lifts open"]),
"snowbirdcams":("https://www.snowbird.com/the-mountain/webcams/view-all-webcams/",["stake","Stake"]),
"brighton":("https://www.brightonresort.com/conditions",["Milly","Uphill","24 H","Lifts"]),
"solitude":("https://www.solitudemountain.com/mountain-and-village/conditions-and-maps",["Honeycomb","Evergreen","Fantasy"]),
"solitudecams":("https://www.solitudemountain.com/mountain-and-village/webcams",["stake","Stake"]),
"skiutah":("https://www.skiutah.com/snowreport",["Nordic Valley","Powder Mountain"])}
for h in sorted({u.split("/")[2] for u,_ in sites.values()}):
    s,t,_=g(f"https://{h}/robots.txt"); print("ROBOTS",h,s,re.sub(r"\s*\n\s*"," | ",t[:900]),flush=True)
for n,(u,ks) in sites.items():
    s,t,hd=g(u); ti=re.search(r"<title[^>]*>(.*?)</title>",t,re.S)
    print(f"\nPAGE {n} status={s} len={len(t)} title={ti.group(1).strip()[:90] if ti else None} server={hd.get('Server')}",flush=True)
    if s!=200: print("  BODY",re.sub(r"\s+"," ",t)[:300]); continue
    urls=sorted({x for x in re.findall(r"https?:\\?/\\?/[^\s\"'<>\\)]+(?:\\?/[^\s\"'<>\\)]+)*",t) if re.search(r"api|feed|json|stake|graphql|status|report|cam",x,re.I)})
    print("  URLS",[x[:140] for x in urls][:25])
    for k in ks:
        m=[x.start() for x in re.finditer(re.escape(k),t)]
        print("  KEY",k,len(m)); 
        for i in m[:2]: print("    ",re.sub(r"\s+"," ",t[max(0,i-250):i+450]))
    if n=="alta":
        i=t.index("window.Alta = ")+14;A=json.loads(t[i:t.index("</script>",i)].rstrip().rstrip(";"))
        def sh(o,d=0,p=""):
            if d>3: return
            if isinstance(o,dict):
                for k,v in list(o.items())[:40]: print("   ",p+k,type(v).__name__,(str(v)[:140] if not isinstance(v,(dict,list)) else len(v))); sh(v,d+1,p+k+".")
            elif isinstance(o,list) and o: sh(o[0],d+1,p+"0.")
        sh(A)
