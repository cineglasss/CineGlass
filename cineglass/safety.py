import ipaddress,re
from urllib.parse import urlsplit
class UnsafeTarget(ValueError): pass
def validate_subject_id(v):
 v=str(v)
 if not re.fullmatch(r"[0-9]{1,40}",v): raise ValueError("invalid id")
 return v
def is_public_ip(v):
 try: ip=ipaddress.ip_address(v)
 except ValueError: return False
 return ip.is_global and not (ip.is_multicast or ip.is_unspecified)
def validate_https_url(v):
 try: p=urlsplit(v); port=p.port
 except (ValueError,TypeError) as e: raise UnsafeTarget("bad url") from e
 if p.scheme!="https" or not p.hostname or p.username is not None or p.password is not None or port not in (None,443): raise UnsafeTarget("HTTPS public endpoint required")
 h=p.hostname.rstrip(".").lower()
 if h=="localhost" or h.endswith((".local",".localhost")): raise UnsafeTarget("local hostname")
 try: ipaddress.ip_address(h)
 except ValueError: pass
 else:
  if not is_public_ip(h): raise UnsafeTarget("private IP")
 return v
def is_loopback_api_url(v):
 try: p=urlsplit(v); return p.scheme=="http" and p.port in (None,8001) and p.hostname in {"127.0.0.1","localhost","::1"}
 except ValueError: return False
def is_hls_url(url,format_hint=None):
 try: path=urlsplit(str(url)).path.lower()
 except (ValueError,TypeError): return False
 hint=str(format_hint or "").lower()
 return path.endswith(".m3u8") or "m3u8" in hint or "mpegurl" in hint
