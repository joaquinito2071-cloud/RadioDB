"""Bounded public HTTP(S) probes. Never store or relay audio."""
import asyncio
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit
import aiohttp
from aiohttp.abc import AbstractResolver

UA = "RadioDB/1.0 (public internet radio directory)"
REDIRECTS = {301, 302, 303, 307, 308}
MAX_PLAYLIST = 256_000
AUDIO_TYPES = {"application/ogg", "application/aac", "application/x-aac", "application/mp3", "application/vnd.apple.mpegurl", "application/x-mpegurl"}

class ProbeError(Exception):
    pass

def public_ip(ip):
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
        if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
            a = a.ipv4_mapped
        return a.is_global and not a.is_multicast and not a.is_reserved
    except ValueError:
        return False

def safe_url(url):
    if not isinstance(url, str) or not url or len(url) > 4096 or any(c.isspace() or ord(c) < 32 for c in url):
        raise ProbeError("Malformed URL")
    try:
        u = urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
            raise ProbeError("Only public HTTP(S) URLs without credentials are allowed")
        host = u.hostname.lower().rstrip(".")
        if host in ("localhost", "localhost.localdomain") or host.endswith((".local", ".internal", ".localhost")) or "." not in host and ":" not in host:
            raise ProbeError("Private hostname")
        if (":" in host or re.fullmatch(r"[0-9.]+", host)) and not public_ip(host):
            raise ProbeError("Non-public address")
        _ = u.port
        return url
    except ValueError as exc:
        raise ProbeError("Malformed URL") from exc

def valid_publish_url(url):
    return not re.search(r"(?i)(?:[?&])(?:token|access_token|auth|authorization|signature|sig|x-amz-signature|x-amz-credential|key|password|expires|expire|expiry|hdnts|hdnea|jwt)=",url)

class PublicResolver(AbstractResolver):
    async def resolve(self, host, port=0, family=socket.AF_INET):
        resolved = await asyncio.get_running_loop().getaddrinfo(host, port, family=family, type=socket.SOCK_STREAM)
        results = []
        for fam, _, proto, _, addr in resolved:
            if not public_ip(addr[0]):
                raise OSError("Non-public DNS result")
            results.append({"hostname":host,"host":addr[0],"port":port,"family":fam,"proto":proto,"flags":socket.AI_NUMERICHOST})
        if not results:
            raise OSError("No public DNS result")
        return results
    async def close(self):
        pass

def session(limit=100):
    return aiohttp.ClientSession(connector=aiohttp.TCPConnector(resolver=PublicResolver(), limit=limit, limit_per_host=4, ttl_dns_cache=120), timeout=aiohttp.ClientTimeout(total=12, connect=5, sock_read=5), headers={"User-Agent":UA,"Icy-MetaData":"0","Accept":"*/*"}, trust_env=False, cookie_jar=aiohttp.DummyCookieJar())

async def request(s, url, *, allowed=None, timeout=None, blocked=None, trace=None, normalize_url=None):
    """Return a live response after checking each redirect's destination."""
    chain=[]
    for _ in range(6):
        safe_url(url)
        if normalize_url:
            url=normalize_url(url)
            if not url: raise ProbeError("Unexpected directory URL")
            safe_url(url)
        if blocked and blocked(url): raise ProbeError("Blacklisted URL")
        if url in chain: raise ProbeError("Redirect loop")
        chain.append(url)
        if allowed and urlsplit(url).hostname.lower() not in allowed:
            raise ProbeError("Unexpected directory redirect")
        opts={"allow_redirects":False}
        if timeout is not None:
            opts["timeout"]=timeout
        r = await s.get(url, **opts)
        if r.status in REDIRECTS:
            dest = r.headers.get("Location")
            r.close()
            if not dest:
                raise ProbeError("Redirect without destination")
            url = urljoin(url, dest)
            continue
        if r.status not in (200, 206):
            status = r.status
            r.close()
            raise ProbeError(f"HTTP {status}")
        if trace is not None: trace.extend(chain)
        return r
    raise ProbeError("Too many redirects")

async def read_bounded(r, cap):
    """Read finite metadata only; reject oversized documents."""
    chunks=[]; size=0
    async for b in r.content.iter_chunked(64*1024):
        size+=len(b)
        if size>cap:
            raise ProbeError("Response too large")
        chunks.append(b)
    return b"".join(chunks)

def looks_audio(data, mime):
    if not data:
        return False
    sample=data.lstrip()[:100].lower()
    if sample.startswith((b"<",b"{",b"[",b"error",b"access denied",b"forbidden",b"not found",b"unauthorized",b"#extm3u")):
        return False
    recognizable=(data.startswith((b"ID3",b"OggS",b"fLaC",b"RIFF",b"ADIF",b"#!AMR")) or
                  len(data)>1 and data[0]==255 and data[1]&224==224 or
                  b"ftyp" in data[:16])
    # A server can incorrectly mark an error page as audio. Reject plain ASCII
    # text unless it has an actual container or audio sync header.
    binary=any(b<9 or 13<b<32 or b>126 for b in data)
    return bool(recognizable or binary and (mime.startswith("audio/") or mime in AUDIO_TYPES))

def playlist_links(data, base):
    text=data.decode("utf-8-sig",errors="replace")
    links=[]
    for line in text.splitlines():
        p=line.strip()
        if re.match(r"(?i)^file\d+\s*=", p):
            p=p.split("=",1)[1].strip()
        if p.startswith(("http://","https://")):
            links.append(p)
        elif text.startswith("#EXTM3U") and p and not p.startswith("#"):
            links.append(urljoin(base,p))
    return list(dict.fromkeys(links))

async def probe(s, url, depth=0, seen=None, blocked=None, trace=None):
    """Only accept working audio or HLS with an accessible media segment.
    Keep the supplied station URL when it works; never publish signed redirects.
    """
    seen=set() if seen is None else seen
    if depth>4 or url in seen:
        raise ProbeError("Playlist loop or excessive nesting")
    seen.add(url)
    local_trace=[]
    r=await request(s,url,blocked=blocked,trace=local_trace)
    async with r:
        mime=r.headers.get("Content-Type","").split(";")[0].lower().strip()
        base=str(r.url)
        first=await r.content.read(4096)
        if not first:
            raise ProbeError("Empty response")
        playlist=(first.lstrip(b"\xef\xbb\xbf \r\n").startswith((b"#EXTM3U",b"[playlist]",b"http://",b"https://")) or
                  mime in {"audio/x-mpegurl","audio/mpegurl","application/x-mpegurl","application/vnd.apple.mpegurl","audio/x-scpls","application/pls+xml"})
        if not playlist:
            if looks_audio(first,mime):
                if r.headers.get("Content-Length") and not r.headers.get("icy-name") and not r.headers.get("icy-br"):
                    raise ProbeError("Finite media file, not a continuous radio stream")
                if trace is not None: trace.extend(local_trace)
                return url
            raise ProbeError("Response is not recognizable audio")
        rest=await read_bounded(r,MAX_PLAYLIST-len(first))
        data=first+rest
    if b"#EXT-X-" in data:
        # Keep the HLS manifest, not an expiring media segment. Reject encrypted
        # manifests requiring keys and master variants that cannot be reached.
        if re.search(rb"#EXT-X-(?:SESSION-)?KEY:.*METHOD=(?!NONE(?:,|\r?\n|$))",data,re.I):
            raise ProbeError("Encrypted HLS not supported")
        links=playlist_links(data,base)
        if b"#EXT-X-STREAM-INF" in data:
            for child in links[:3]:
                try:
                    child_trace=[]
                    await probe(s,child,depth+1,seen,blocked,child_trace)
                    if trace is not None: trace.extend(local_trace+child_trace)
                    return url
                except (ProbeError,aiohttp.ClientError,asyncio.TimeoutError,OSError):
                    continue
        elif b"#EXTINF" in data and links:
            for child in links[-2:]:
                try:
                    seg=await request(s,child,blocked=blocked)
                    async with seg:
                        mime=seg.headers.get("Content-Type","").split(";")[0].lower()
                        sample=await seg.content.read(4096)
                        # MPEG-TS, fMP4, AAC, actual audio; reject HTML/error documents.
                        if sample and (looks_audio(sample,mime) or sample[0]==0x47 or b"ftyp" in sample[:16] or b"moof" in sample[:16] or b"styp" in sample[:16]):
                            if trace is not None: trace.extend(local_trace)
                            return url
                except (ProbeError,aiohttp.ClientError,asyncio.TimeoutError,OSError):
                    continue
        raise ProbeError("HLS media unavailable")
    for child in playlist_links(data,base)[:5]:
        try:
            child_trace=[]
            result=await probe(s,child,depth+1,seen,blocked,child_trace)
            if trace is not None: trace.extend(local_trace+child_trace)
            return result
        except (ProbeError,aiohttp.ClientError,asyncio.TimeoutError,OSError):
            continue
    raise ProbeError("No working audio in playlist")

async def validate(s,url,blocked=None,trace=None):
    try:
        tested=await asyncio.wait_for(probe(s,url,blocked=blocked,trace=trace),timeout=24)
        return tested,None
    except (ProbeError,aiohttp.ClientError,asyncio.TimeoutError,OSError,ValueError) as e:
        return None,(str(e) if isinstance(e,ProbeError) else type(e).__name__)
