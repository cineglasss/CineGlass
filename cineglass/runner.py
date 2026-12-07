import json,os,socket,subprocess,sys,time,urllib.request
from pathlib import Path
import uvicorn
from .safety import is_loopback_api_url
def healthy(url):
 try:
  with urllib.request.urlopen(url+"/openapi.json",timeout=1.5) as r:d=json.loads(r.read(2000000))
  return "/search" in d.get("paths",{}) and "/api/stream/{subject_id}" in d.get("paths",{})
 except Exception:return False
def ips():
 out=set()
 try:
  s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(("192.0.2.1",80));x=s.getsockname()[0];s.close()
  if not x.startswith("127."):out.add(x)
 except OSError:pass
 try:
  for x in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET):
   ip=x[4][0]
   if not ip.startswith("127."):out.add(ip)
 except OSError:pass
 return sorted(out)
def start_box():
 url=os.environ.get("MOVIEBOX_API_URL","http://127.0.0.1:8001").rstrip("/")
 if not is_loopback_api_url(url):print("[CineGlass] MOVIEBOX_API_URL ليس loopback",file=sys.stderr);return None
 if healthy(url):print("[CineGlass] محرك Moviebox يعمل بالفعل");return None
 home=Path(os.environ.get("CINEGLASS_HOME",Path.home()/".local/share/cineglass"));repo=Path(os.environ.get("CINEGLASS_MOVIEBOX_DIR",home/"vendor/Moviebox-API"));py=Path(os.environ.get("CINEGLASS_MOVIEBOX_PYTHON",home/"moviebox-venv/bin/python"))
 if not (repo/"api.py").is_file() or not py.is_file():print("[CineGlass] Moviebox غير مثبت؛ البحث يعمل وميزة البث غير متاحة",file=sys.stderr);return None
 log=home/"logs/moviebox-api.log";log.parent.mkdir(parents=True,exist_ok=True);f=open(log,"ab",buffering=0)
 try:p=subprocess.Popen([str(py),"-m","uvicorn","api:app","--host","127.0.0.1","--port","8001"],cwd=repo,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT)
 except OSError as e:f.close();print(f"[CineGlass] تعذر تشغيل المحرك: {e}",file=sys.stderr);return None
 f.close()
 for _ in range(30):
  if p.poll() is not None:print(f"[CineGlass] توقف Moviebox؛ راجع {log}",file=sys.stderr);return p
  if healthy(url):print("[CineGlass] بدأ Moviebox على 127.0.0.1:8001");return p
  time.sleep(.5)
 print(f"[CineGlass] لم يستجب Moviebox؛ راجع {log}",file=sys.stderr);return p
def main():
 child=start_box();port=int(os.environ.get("CINEGLASS_PORT","8000"));host=os.environ.get("CINEGLASS_HOST","0.0.0.0")
 print("\n  ◇ CineGlass\n  محلي   http://127.0.0.1:"+str(port))
 for ip in ips() or ["<LAN_IP>"]:print("  الشبكة http://"+ip+":"+str(port))
 print("  أوقف الخادم بـ Ctrl+C. لا تعرض المنفذ للإنترنت.\n")
 try:uvicorn.run("cineglass.app:app",host=host,port=port,reload=False,proxy_headers=False)
 finally:
  if child and child.poll() is None:
   child.terminate()
   try:child.wait(timeout=5)
   except subprocess.TimeoutExpired:child.kill();child.wait(timeout=3)
if __name__=="__main__":main()
