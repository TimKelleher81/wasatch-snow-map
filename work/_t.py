import json,re,io,resorts as R,datetime as dt
h=R.text("https://www.youtube.com/@brightonresort9647/streams"); print("FOUND",R.find_live_stake(h), "| ended:",R.find_live_stake(h.replace("BADGE_STYLE_LIVE","X")))
real=R.get
p=dict(R.BRIGHTON_STAKE,vid="AAAAAAAAAAA",src="old",t="2026-12-25T00:00:00Z",sha="x"); R.brighton_stake(p); print("DEAD ID ->",p["vid"],p["src"])
n=[]; R.get=lambda u:(n.append(u),real(u))[1]
import hashlib
b=real("https://i.ytimg.com/vi/Td_TS5-mCSI/sddefault_live.jpg").data; sh=hashlib.sha256(b).hexdigest()
for t in(R.iso(R.NOW),"2026-12-30T00:00:00Z"): n.clear(); p=dict(R.BRIGHTON_STAKE,t=t,sha=sh); R.brighton_stake(p); print("SAME PICTURE since",t,"requests",len(n),p["vid"])
