from cineglass.proxy import rewrite_playlist,srt_to_vtt
from cineglass.safety import UnsafeTarget,is_public_ip,validate_https_url,validate_subject_id
def test_ids():
 assert validate_subject_id("123")=="123"
 for v in ("","../x","https://example.org","-1","x"*41):
  try:validate_subject_id(v)
  except ValueError:pass
  else:raise AssertionError(v)
def test_url_and_ip_policy():
 assert validate_https_url("https://cdn.example.org/a")
 for v in ("http://cdn.example.org/a","https://127.0.0.1/a","https://hidden:aa3a1b314873d01c69ae1379a9126c75@cdn.example.org/a","https://cdn.example.org:8443/a"):
  try:validate_https_url(v)
  except UnsafeTarget:pass
  else:raise AssertionError(v)
 assert is_public_ip("1.1.1.1") and not is_public_ip("10.0.0.1")
def test_srt():
 x=srt_to_vtt(b"1\r\n00:00:01,250 --> 00:00:03,000\r\nHi\r\n")
 assert x.startswith("WEBVTT\n\n") and "00:00:01.250 --> 00:00:03.000" in x
def test_hls_relative_urls():
 urls=[]
 def register(x):urls.append(x);return f"/local/{len(urls)}"
 src="#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI=\"key.bin\"\n#EXTINF:4,\nseg.ts\n"
 result=rewrite_playlist(src,"https://cdn.example/a/index.m3u8",register)
 assert "/local/1" in result and "/local/2" in result
 assert urls==["https://cdn.example/a/key.bin","https://cdn.example/a/seg.ts"]
def test_hls_detection():
 from cineglass.safety import is_hls_url
 assert is_hls_url("https://cdn.example/video/index.m3u8?token=abc")
 assert is_hls_url("https://cdn.example/video?id=1","application/vnd.apple.mpegurl")
 assert not is_hls_url("https://cdn.example/video.mp4","video/mp4")
