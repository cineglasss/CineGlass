import asyncio,html,re,time
from collections import defaultdict,deque
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI,HTTPException,Query,Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from .metadata_service import MetadataService,MetadataError
from .moviebox_bridge import MovieboxBridge,MovieboxError
from .proxy import ProxyService
from .safety import is_hls_url,is_loopback_api_url,validate_subject_id
BASE=Path(__file__).resolve().parent;BOX_URL=__import__("os").environ.get("MOVIEBOX_API_URL","http://127.0.0.1:8001")
if not is_loopback_api_url(BOX_URL):raise RuntimeError("Moviebox URL must be loopback port 8001")
class Limiter:
 def __init__(self):self.events=defaultdict(deque)
 def check(self,k):
  now=time.monotonic();q=self.events[k]
  while q and q[0]<now-60:q.popleft()
  if len(q)>=50:raise HTTPException(429,detail="طلبات كثيرة؛ انتظر دقيقة")
  q.append(now)
@asynccontextmanager
async def life(app):
 app.state.meta=MetadataService();app.state.box=MovieboxBridge(BOX_URL);app.state.proxy=ProxyService();app.state.limit=Limiter()
 try:yield
 finally:await app.state.meta.close();await app.state.box.close();await app.state.proxy.close()
app=FastAPI(title="CineGlass",version="0.1.0",lifespan=life,docs_url="/api/docs",redoc_url=None);app.mount("/static",StaticFiles(directory=BASE/"static"),name="static")
def plain(x):return re.sub(r"<[^>]*>"," ",html.unescape(str(x or ""))).strip()
def norm(x):return "".join(c.lower() for c in plain(x) if c.isalnum())
def image(x):
 x=(x.get("medium") or x.get("original")) if isinstance(x,dict) else x
 return x if isinstance(x,str) and x.startswith("https://") else None
def external_url(x):return x if isinstance(x,str) and x.startswith("https://") and len(x)<2048 else None
def year(x):
 m=re.search(r"\b(?:19|20)\d{2}\b",str(x or ""));return m.group(0) if m else None
def box_result(r,s=None):return {"source":"moviebox","id":str(r["subject_id"]),"title":plain(r.get("title")),"type":r.get("type") or "Media","year":year(r.get("release_date")),"rating":r.get("rating"),"poster":image(r.get("poster")),"summary":plain((s or {}).get("summary")),"tvmaze_id":(s or {}).get("id"),"tvmaze_url":external_url((s or {}).get("url"))}
def who(req):return req.client.host if req.client else "unknown"
async def search_all(req,q):
 req.app.state.limit.check(who(req));a,b=await asyncio.gather(req.app.state.box.search(q),req.app.state.meta.search(q),return_exceptions=True);warnings=[]
 boxes=[] if isinstance(a,Exception) else a;shows=[] if isinstance(b,Exception) else b
 if isinstance(a,Exception):warnings.append("تعذر الوصول إلى Moviebox-API؛ بيانات TVmaze متاحة.")
 if isinstance(b,Exception):warnings.append("تعذر الوصول إلى TVmaze حالياً.")
 by=defaultdict(list)
 for s in shows:by[norm(s.get("name"))].append(s)
 out=[];used=set()
 for r in boxes:
  m=by.get(norm(r.get("title")),[]);match=m[0] if len(m)==1 else None
  if match:used.add(int(match["id"]))
  out.append(box_result(r,match))
 for s in shows:
  try:sid=int(s["id"])
  except Exception:continue
  if sid not in used:
   same=[r for r in boxes if norm(r.get("title"))==norm(s.get("name"))]
   out.append({"source":"tvmaze","id":sid,"title":plain(s.get("name")),"type":"Series","year":year(s.get("premiered")),"rating":(s.get("rating") or {}).get("average"),"poster":image(s.get("image")),"summary":plain(s.get("summary")),"tvmaze_id":sid,"tvmaze_url":external_url(s.get("url")),"moviebox_id":same[0]["subject_id"] if len(same)==1 else None,"moviebox_matches":same if len(same)>1 else []})
 return out[:40],warnings
@app.get("/",response_class=HTMLResponse)
async def index():return HTMLResponse((BASE/"templates/index.html").read_text(encoding="utf-8"))
@app.get("/healthz")
async def health(req:Request):return {"ok":True,"moviebox":await req.app.state.box.healthy(),"metadata":"TVmaze"}
@app.get("/api/search")
async def search(req:Request,q:str=Query(min_length=2,max_length=100)):
 rows,w=await search_all(req,q.strip());return {"results":rows,"warnings":w,"attribution":"TVmaze"}
@app.get("/api/title/{source}/{item_id}")
async def title(req:Request,source:str,item_id:str):
 req.app.state.limit.check(who(req))
 if source=="tvmaze":
  try:sid=int(item_id);assert 0<sid<2147483648
  except Exception:raise HTTPException(400,detail="معرّف TVmaze غير صالح")
  try:b=await req.app.state.meta.bundle(sid)
  except MetadataError as e:raise HTTPException(502,detail=str(e)) from e
  s=b["show"];matches=[];warnings=[]
  try:matches=[box_result(r) for r in await req.app.state.box.search(plain(s.get("name"))) if norm(r.get("title"))==norm(s.get("name"))]
  except MovieboxError:warnings.append("محرك البث غير متاح حالياً")
  return {"source":"tvmaze","id":sid,"title":plain(s.get("name")),"type":"Series","year":year(s.get("premiered")),"rating":(s.get("rating") or {}).get("average"),"poster":image(s.get("image")),"summary":plain(s.get("summary")),"tvmaze_id":sid,"tvmaze_url":external_url(s.get("url")),"moviebox_id":matches[0]["id"] if len(matches)==1 else None,"moviebox_matches":matches if len(matches)>1 else [],"seasons":b["seasons"],"warnings":warnings}
 if source!="moviebox":raise HTTPException(404,detail="مصدر غير معروف")
 try:sid=validate_subject_id(item_id);d,seasons=await asyncio.gather(req.app.state.box.detail(sid),req.app.state.box.episodes(sid))
 except ValueError as e:raise HTTPException(400,detail="معرّف Moviebox غير صالح") from e
 except MovieboxError as e:raise HTTPException(502,detail=str(e)) from e
 name=plain(d.get("title") or d.get("name"));summary=plain(d.get("description") or d.get("summary"));poster=image(d.get("cover") or d.get("poster"));rating=d.get("imdb_rating") or d.get("rating");tv_id=None;tv_url=None;tv_seasons=[];warnings=[]
 try:
  matches=[s for s in await req.app.state.meta.search(name) if norm(s.get("name"))==norm(name)]
  if len(matches)==1:
   tv_id=int(matches[0]["id"]);b=await req.app.state.meta.bundle(tv_id);tv_url=external_url(b["show"].get("url"));summary=plain(b["show"].get("summary")) or summary;poster=image(b["show"].get("image")) or poster;rating=(b["show"].get("rating") or {}).get("average") or rating;tv_seasons=b["seasons"]
 except (MetadataError,ValueError,TypeError):warnings.append("بيانات TVmaze غير متاحة لهذا العمل")
 if not tv_seasons:
  for x in seasons:
   try:n=int(x.get("season",x.get("se")));count=max(0,min(300,int(x.get("episode_count",x.get("maxEp",0)))))
   except Exception:continue
   tv_seasons.append({"number":n,"name":f"الموسم {n}","episode_count":count,"episodes":[{"number":i,"name":f"الحلقة {i}"} for i in range(1,count+1)]})
 return {"source":"moviebox","id":sid,"title":name,"type":d.get("type") or ("Series" if tv_seasons else "Movie"),"year":year(d.get("release_date") or d.get("releaseDate")),"rating":rating,"poster":poster,"summary":summary,"tvmaze_id":tv_id,"tvmaze_url":tv_url,"moviebox_id":sid,"seasons":tv_seasons,"warnings":warnings}
@app.get("/api/stream/{sid}")
async def stream(req:Request,sid:str,se:int=Query(0,ge=0,le=100),ep:int=Query(0,ge=0,le=1000)):
 req.app.state.limit.check(who(req))
 try:sid=validate_subject_id(sid);rows=await req.app.state.box.streams(sid,se,ep)
 except ValueError as e:raise HTTPException(400,detail="معرّف غير صالح") from e
 except MovieboxError as e:raise HTTPException(502,detail=str(e)) from e
 out=[]
 for x in rows:
  if not isinstance(x.get("url"),str):continue
  hls=is_hls_url(x["url"],x.get("format"));a,b=req.app.state.proxy.register(x["url"],x.get("headers"));out.append({"quality":x.get("quality") or x.get("resolution_tag") or "Auto","format":x.get("format") or ("HLS" if hls else "Unknown"),"is_hls":hls,"stream_id":str(x.get("id") or x.get("stream_id") or ""),"url":f"/api/proxy/{a}/{b}"})
 return {"streams":out,"season":se,"episode":ep}
@app.get("/api/captions/{sid}")
async def captions(req:Request,sid:str,se:int=Query(0,ge=0,le=100),ep:int=Query(0,ge=0,le=1000),stream_id:str|None=Query(None,max_length=128)):
 req.app.state.limit.check(who(req))
 try:sid=validate_subject_id(sid);rows=await req.app.state.box.captions(sid,se,ep,stream_id)
 except ValueError as e:raise HTTPException(400,detail="معرّف غير صالح") from e
 except MovieboxError as e:raise HTTPException(502,detail=str(e)) from e
 out=[]
 for x in rows:
  if isinstance(x.get("url"),str):
   a,b=req.app.state.proxy.register(x["url"],kind="caption");out.append({"language":x.get("language") or x.get("lan_name") or "ترجمة","code":x.get("code") or x.get("lan") or "","url":f"/api/proxy/{a}/{b}"})
 return {"captions":out}
@app.get("/api/proxy/{sid}/{rid}")
async def proxy(req:Request,sid:str,rid:str):return await req.app.state.proxy.serve(sid,rid,req)
