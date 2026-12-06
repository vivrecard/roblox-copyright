"""YouTube 주소 해석과 타임스탬프 링크."""
import re
import urllib.parse


YT_ID_RE = re.compile(r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})")


def youtube_id(url):
    m = YT_ID_RE.search(url or "")
    return m.group(1) if m else None


def yt_time_url(url, t):
    vid = youtube_id(url)
    return f"https://www.youtube.com/watch?v={vid}&t={int(max(0, float(t)))}s" if vid else (url or "")


def fmt_time(t):
    m, s = divmod(int(max(0, float(t))), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def youtube_search_url(q):
    return "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q, "hl": "ko"})
