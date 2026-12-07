import httpx
from .safety import is_loopback_api_url,validate_subject_id
class MovieboxError(RuntimeError):pass
class MovieboxBridge:
 def __init__(self,url="http://127.0.0.1:8001"):
  if not is_loopback_api_url(url):raise ValueError("Moviebox API must use loopback port 8001")
  self.client=httpx.AsyncClient(base_url=url,timeout=httpx.Timeout(20,connect=2),trust_env=False,follow_redirects=False)
 async def close(self):await self.client.aclose()
 async def get(self,path,params=None):
  try:r=await self.client.get(path,params=params);r.raise_for_status();return r.json()
  except (httpx.HTTPError,ValueError) as e:raise MovieboxError("محرك Moviebox المحلي غير متاح") from e
 @staticmethod
 def rows(x,*keys):
  if isinstance(x,list):return [i for i in x if isinstance(i,dict)]
  if isinstance(x,dict):
   for k in keys:
    if isinstance(x.get(k),list):return [i for i in x[k] if isinstance(i,dict)]
   d=x.get("data")
   if isinstance(d,list):return [i for i in d if isinstance(i,dict)]
   if isinstance(d,dict):
    for k in keys:
     if isinstance(d.get(k),list):return [i for i in d[k] if isinstance(i,dict)]
  return []
 async def search(self,q):
  out=[]
  for r in self.rows(await self.get("/search",{"q":q}),"results","items","subjects"):
   sid=r.get("subject_id") or r.get("subjectId") or r.get("id");title=r.get("title") or r.get("name")
   if sid and title:out.append({"subject_id":validate_subject_id(sid),"title":title,"type":r.get("type") or ("Movie" if r.get("subject_type")==1 else "Series"),"release_date":r.get("release_date") or r.get("releaseDate"),"rating":r.get("imdb_rating") or r.get("imdbRatingValue"),"poster":r.get("cover") or r.get("poster") or r.get("image")})
  return out
 async def detail(self,sid):
  x=await self.get(f"/detail/{validate_subject_id(sid)}");return x.get("data",x) if isinstance(x,dict) else {}
 async def episodes(self,sid):return self.rows(await self.get(f"/episodes/{validate_subject_id(sid)}"),"seasons")
 async def streams(self,sid,se,ep):return self.rows(await self.get(f"/api/stream/{validate_subject_id(sid)}",{"se":se,"ep":ep}),"streams")
 async def captions(self,sid,se,ep,stream_id=None):
  p={"se":se,"ep":ep};p.update({"stream_id":stream_id} if stream_id else {})
  return self.rows(await self.get(f"/api/stream/{validate_subject_id(sid)}/captions",p),"captions","subtitles")
 async def healthy(self):
  try:
   r=await self.client.get("/openapi.json",timeout=2);return r.status_code==200 and "/search" in r.json().get("paths",{})
  except Exception:return False
