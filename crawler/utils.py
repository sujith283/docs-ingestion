import hashlib, re, time, asyncio, urllib.parse
from urllib import robotparser
from typing import Optional
from slugify import slugify

def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def stable_id(url:str, anchor:str, position:int, content_hash:str) -> str:
    u = urllib.parse.urlparse(url)
    core = f"{u.netloc}|{u.path}|{anchor}|{position}|{content_hash[:8]}"
    return core.lower()

def canonicalize_url(url:str) -> str:
    # strip fragments and tracking params
    u = urllib.parse.urlparse(url)
    q = urllib.parse.parse_qsl(u.query, keep_blank_values=False)
    clean_q = [(k,v) for (k,v) in q if not k.lower().startswith(("utm_", "ref", "source"))]
    new_q = urllib.parse.urlencode(clean_q, doseq=True)
    return urllib.parse.urlunparse((u.scheme, u.netloc, u.path, u.params, new_q, ""))

class RobotsCache:
    def __init__(self, user_agent:str):
        self.user_agent = user_agent
        self.cache = {}

    async def allowed(self, base:str, url:str) -> bool:
        root = f"{urllib.parse.urlparse(base).scheme}://{urllib.parse.urlparse(base).netloc}"
        if root not in self.cache:
            rp = robotparser.RobotFileParser()
            rp.set_url(urllib.parse.urljoin(root, "/robots.txt"))
            try:
                rp.read()
            except Exception:
                return True
            self.cache[root] = rp
        return self.cache[root].can_fetch(self.user_agent, url)

class HostRateLimiter:
    """Simple per-host token bucket using asyncio.Semaphore"""
    def __init__(self, per_host_limit:int=3):
        self.per_host_limit = per_host_limit
        self._locks = {}

    async def acquire(self, url:str):
        host = urllib.parse.urlparse(url).netloc
        sem = self._locks.setdefault(host, asyncio.Semaphore(self.per_host_limit))
        await sem.acquire()
        return host

    def release(self, url:str):
        host = urllib.parse.urlparse(url).netloc
        self._locks[host].release()

def slug_anchor(text:str) -> str:
    return slugify(text)[:120]

H_TAGS = ["h1","h2","h3","h4"]
