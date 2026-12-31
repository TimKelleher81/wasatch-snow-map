import urllib3,re,json
H=urllib3.PoolManager();UA={"User-Agent":"Mozilla/5.0 (compatible; wasatch-snow-map)","Accept":"*/*"}
def g(u):
    try: r=H.request("GET",u,headers=UA,timeout=20,retries=urllib3.Retry(connect=1,read=0,redirect=4)); return r.status,r.data.decode("utf-8","replace")
    except Exception as e: return 0,str(e)[:200]
print("START")
for n in("solitude","brighton"):
    s,t=g(f"https://www.skiutah.com/members/{n}/snowreport"); i=t.find("Anticipated Operations"); print("\n####",n,s,len(t),i)
    b=re.sub(r"\s+"," ",re.sub(r"<(script|style|svg).*?</\1>","",t[i-200:i+90000],flags=re.S)); print(b[:3500])
    for w in("Honeycomb","Evergreen","Fantasy","Summit","Milly","Great Western"):
        for m in list(re.finditer(w,b))[:2]: print("  >",w,b[max(0,m.start()-250):m.start()+200])
def sh(o,d=0,p=""):
    if d>4: return
    if isinstance(o,dict):
        for k,v in list(o.items())[:45]: print("   ",(p+k)[-80:],type(v).__name__,(str(v)[:110] if not isinstance(v,(dict,list)) else len(v))); sh(v,d+1,p+k+".")
    elif isinstance(o,list) and o: sh(o[0],d+1,p+"0.")
for q in("brighton","Brighton"):
    s,t=g(f"https://www.brightonresort.com/api/reportpal?resortName={q}&useReportPal=true"); print("\nREPORTPAL",q,s,len(t),t[:150])
    if s==200 and t.lstrip()[:1] in "{[":
        J=json.loads(t); sh(J); print("RAWLIFT",re.findall(r'.{200}Milly.{300}',t)[:2]); print("UPH",re.findall(r'.{120}[Uu]phill.{300}',t)[:3]); break
