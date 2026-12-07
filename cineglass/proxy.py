import asyncio,ipaddress,re,socket,time,uuid
from dataclasses import dataclass,field
from urllib.parse import urljoin,urlsplit
import aiohttp
from aiohttp.abc import AbstractResolver
from aiohttp.resolver import DefaultResolver
from fastapi import HTTPException,Request
from fastapi.responses import Response,StreamingResponse
from .safety import UnsafeTarget,is_public_ip,validate_https_url
MAX_PLAYLIST=4*1024*1024;MAX_CAPTION=2*1024*1024;TTL=7200
@dataclass
class Target:url:str;headers:dict=field(default_factory=dict);kind:str="media"
@dataclass
class Session:created:float;targets:dict=field(default_factory=dict);by_url:dict=field(default_factory=dict)
class PublicResolver(AbstractResolver):
 def __init__(self):self.resolver=DefaultResolver()
 async def resolve(self,host,port=0,family=socket.AF_INET):
  if host.lower()=="localhost" or host.lower().endswith((".local",".localhost")):raise OSError("local hostname blocked")
  try:ip=ipaddress.ip_address(host)
  except ValueError:ip=None
  if ip is not None:
   if not is_public_ip(str(ip)):raise OSError("non-public IP blocked")
   return [{"hostname":host,"host":str(ip),"port":port,"family":socket.AF_INET6 if ip.version==6 else socket.AF_INET,"proto":0,"flags":0}]
  rows=await self.resolver.resolve(host,port,family)
  if not rows or any(not is_public_ip(x["host"]) for x in rows):raise OSError("DNS target not public")
  return rows
 async def close(self):await self.resolver.close()
def srt_to_vtt(data):
 if isinstance(data,bytes):
  try:text=data.decode("utf-8-sig")
  except UnicodeDecodeError:text=data.decode("latin-1",errors="replace")
 else:text=str(data).lstrip("\ufeff")
 text=text.replace("\r\n","\n").replace("\r","\n").strip()
 if text.upper().startswith("WEBVTT"):return text+"\n"
 text=re.sub(r"(?m)^\s*\d+\s*(?=\n\d{2}:\d{2}:\d{2},\d{3})","",text);text=re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})",r"\1.\2",text)
 return "WEBVTT\n\n"+text.strip()+"\n"
def rewrite_playlist(text,base,register):
 def local(ref):
  url=urljoin(base,ref.strip())
  try:validate_https_url(url)
  except UnsafeTarget:return ""
  return register(url)
 out=[]
 for line in text.splitlines():
  if not line.strip():out.append(line)
  elif line.lstrip().startswith("#"):out.append(re.sub(r'(?i)(\bURI\s*=\s*)("([^"]*)"|([^,\s]+))',lambda m:m.group(1)+'"'+local(m.group(3) or m.group(4))+'"',line))
  else:out.append(local(line.strip()))
 return "\n".join(out)+"\n"
class ProxyService:
 def __init__(self):
  con=aiohttp.TCPConnector(resolver=PublicResolver(),limit=40,ttl_dns_cache=60);self.client=aiohttp.ClientSession(connector=con,timeout=aiohttp.ClientTimeout(total=None,connect=12,sock_read=90),trust_env=False,auto_decompress=False);self.sessions={};self.sem=asyncio.Semaphore(24)
 async def close(self):await self.client.close()
 def clean(self):
  for k,v in list(self.sessions.items()):
   if time.monotonic()-v.created>TTL:self.sessions.pop(k,None)
 def register(self,url,headers=None,kind="media"):
  try:validate_https_url(url)
  except UnsafeTarget as e:raise HTTPException(502,detail="المصدر أعاد رابطاً غير آمن") from e
  h={}
  if isinstance(headers,dict):
   for k in ("User-Agent","Referer","Origin"):
    v=headers.get(k) or headers.get(k.lower())
    if isinstance(v,str) and "\r" not in v and "\n" not in v and len(v)<1024:h[k]=v
  self.clean()
  if len(self.sessions)>=256:self.sessions.pop(min(self.sessions,key=lambda x:self.sessions[x].created),None)
  sid=uuid.uuid4().hex;rid=uuid.uuid4().hex[:20];s=Session(time.monotonic());s.targets[rid]=Target(url,h,kind);s.by_url[url]=rid;self.sessions[sid]=s;return sid,rid
 def related(self,sid,url,headers):
  validate_https_url(url);s=self.sessions.get(sid)
  if not s or time.monotonic()-s.created>TTL:raise KeyError("expired")
  if url in s.by_url:return s.by_url[url]
  if len(s.targets)>=3000:raise ValueError("too many resources")
  rid=uuid.uuid4().hex[:20];s.targets[rid]=Target(url,headers);s.by_url[url]=rid;return rid
 async def fetch(self,t,req):
  url=t.url;headers=dict(t.headers)
  for h in ("Range","If-Range","If-Modified-Since","If-None-Match","Accept"):
   if h in req.headers:headers[h]=req.headers[h]
  for hop in range(5):
   try:validate_https_url(url)
   except UnsafeTarget as e:raise HTTPException(502,detail="رفض الوسيط وجهة غير آمنة") from e
   try:
    async with self.sem:r=await self.client.get(url,headers=headers,allow_redirects=False)
   except (aiohttp.ClientError,asyncio.TimeoutError,OSError) as e:raise HTTPException(502,detail="تعذر جلب المورد الخارجي") from e
   if r.status in (301,302,303,307,308):
    loc=r.headers.get("Location");r.release()
    if not loc or hop==4:raise HTTPException(502,detail="تحويل خارجي غير صالح")
    url=urljoin(url,loc);continue
   return r,url
  raise HTTPException(502,detail="تجاوز حد التحويلات")
 async def serve(self,sid,rid,req):
  self.clean();s=self.sessions.get(sid);t=s.targets.get(rid) if s else None
  if not t:raise HTTPException(404,detail="جلسة الوسيط منتهية")
  r,url=await self.fetch(t,req);ctype=r.headers.get("Content-Type","")
  if r.status<200 or r.status>=400:status=r.status;r.release();raise HTTPException(502,detail=f"المصدر أعاد HTTP {status}")
  if t.kind=="media" and ("mpegurl" in ctype.lower() or urlsplit(url).path.lower().endswith(".m3u8")):
   try:
    raw=await r.content.read(MAX_PLAYLIST+1)
    if len(raw)>MAX_PLAYLIST:raise HTTPException(413,detail="قائمة HLS كبيرة جداً")
    txt=raw.decode("utf-8-sig",errors="replace")
    if not txt.lstrip().startswith("#EXTM3U"):raise HTTPException(502,detail="استجابة HLS غير صالحة")
    return Response(rewrite_playlist(txt,url,lambda x:"/api/proxy/"+sid+"/"+self.related(sid,x,t.headers)),media_type="application/vnd.apple.mpegurl",headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
   finally:r.release()
  if t.kind=="caption":
   try:
    raw=await r.content.read(MAX_CAPTION+1)
    if len(raw)>MAX_CAPTION:raise HTTPException(413,detail="ملف ترجمة كبير جداً")
    return Response(srt_to_vtt(raw),media_type="text/vtt; charset=utf-8",headers={"X-Content-Type-Options":"nosniff"})
   finally:r.release()
  allowed=("Content-Type","Content-Length","Content-Range","Accept-Ranges","Content-Encoding","ETag","Last-Modified","Cache-Control");out={k:r.headers[k] for k in allowed if k in r.headers};out["X-Content-Type-Options"]="nosniff"
  async def body():
   try:
    async for chunk in r.content.iter_chunked(65536):yield chunk
   finally:r.release()
  return StreamingResponse(body(),status_code=r.status,headers=out)
