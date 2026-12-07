import asyncio,time
import httpx
class MetadataError(RuntimeError): pass
class MetadataService:
 def __init__(self): self.client=httpx.AsyncClient(base_url="https://api.tvmaze.com",timeout=httpx.Timeout(12,connect=5),headers={"User-Agent":"CineGlass/0.1 TVmaze client"},follow_redirects=True,trust_env=False); self.cache={}; self.lock=asyncio.Lock(); self.next_request=0.0
 async def close(self): await self.client.aclose()
 async def get(self,path,params=None):
  key=path+repr(sorted((params or {}).items())); now=time.monotonic()
  if key in self.cache and self.cache[key][0]>now:return self.cache[key][1]
  async with self.lock:
   if key in self.cache and self.cache[key][0]>time.monotonic():return self.cache[key][1]
   error=None
   for attempt in range(2):
    try:
     delay=self.next_request-time.monotonic()
     if delay>0: await asyncio.sleep(delay)
     self.next_request=time.monotonic()+0.51
     r=await self.client.get(path,params=params)
     if r.status_code==429 and attempt==0:
      try: wait=min(3,max(.2,float(r.headers.get("Retry-After","1"))))
      except ValueError: wait=1
      await asyncio.sleep(wait);continue
     r.raise_for_status(); data=r.json(); self.cache[key]=(time.monotonic()+1800,data)
     if len(self.cache)>512:self.cache={k:v for k,v in self.cache.items() if v[0]>time.monotonic()}
     return data
    except (httpx.HTTPError,ValueError) as e:
     error=e
     if attempt==0:await asyncio.sleep(.25)
   raise MetadataError("تعذر جلب بيانات TVmaze") from error
 async def search(self,q):
  x=await self.get("/search/shows",{"q":q});return [r["show"] for r in x if isinstance(r,dict) and isinstance(r.get("show"),dict)] if isinstance(x,list) else []
 async def bundle(self,sid):
  show,seasons,episodes=await asyncio.gather(self.get(f"/shows/{sid}"),self.get(f"/shows/{sid}/seasons"),self.get(f"/shows/{sid}/episodes")); grouped={}
  for e in episodes if isinstance(episodes,list) else []:
   if isinstance(e,dict) and isinstance(e.get("season"),int):grouped.setdefault(e["season"],[]).append({"number":e.get("number"),"name":e.get("name") or "حلقة خاصة","summary":e.get("summary")})
  out=[]
  for s in seasons if isinstance(seasons,list) else []:
   n=s.get("number")
   if isinstance(n,int):
    eps=sorted(grouped.get(n,[]),key=lambda e:(e["number"] is None,e["number"] or 0));out.append({"number":n,"name":s.get("name"),"episode_count":len(eps),"episodes":eps})
  return {"show":show,"seasons":out}
