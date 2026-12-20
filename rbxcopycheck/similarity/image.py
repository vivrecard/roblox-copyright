"""아이콘 이미지 유사도 (Pillow가 있을 때만 동작)."""
import io
import urllib.error
import urllib.parse

try:
    from PIL import Image
except Exception:  # Pillow가 없으면 아이콘 이미지 비교만 꺼진다
    Image = None

from ..net.http import open_safe
from ..net.roblox import roblox_icon_url


def _center_square(im):
    w, h = im.size
    s = min(w, h)
    l, t = (w - s) // 2, (h - s) // 2
    return im.crop((l, t, l + s, t + s))


def image_similarity(a, b):
    """두 이미지의 유사도(0~1). 중앙 정사각형 기준 dHash + 16x16 픽셀 차.
    서로 무관한 이미지는 0 근처, 같은 이미지는 1로 오도록 기준선을 보정한 휴리스틱"""
    prep = lambda im, size: _center_square(im.convert("L")).resize(size)

    def dhash(im):
        px = list(prep(im, (9, 8)).tobytes())
        return [1 if px[r * 9 + i] > px[r * 9 + i + 1] else 0 for r in range(8) for i in range(8)]
    ha, hb = dhash(a), dhash(b)
    hs = 1 - sum(x != y for x, y in zip(ha, hb)) / 64
    pa, pb = list(prep(a, (16, 16)).tobytes()), list(prep(b, (16, 16)).tobytes())
    ps = 1 - (sum(abs(x - y) for x, y in zip(pa, pb)) / len(pa)) / 255
    adj_h, adj_p = max(0.0, (hs - 0.5) / 0.5), max(0.0, (ps - 0.75) / 0.25)
    return {"hash": hs, "pixel": ps, "score": (adj_h + adj_p) / 2}


def fetch_image(url, limit=3_000_000):
    with open_safe(url, "image/*") as r:
        data = r.read(limit)
    im = Image.open(io.BytesIO(data))
    im.load()
    return im


def image_url_of(rec):
    if rec.get("image"):
        return rec["image"]
    if rec.get("source") == "roblox" and rec.get("universeId"):
        return roblox_icon_url(rec["universeId"])
    return None


def _is_roblox_host(url):
    """Roblox API나 이미지 서버(tr.rbxcdn.com 등)의 주소인지"""
    host = "." + (urllib.parse.urlparse(url or "").hostname or "")
    return host.endswith((".roblox.com", ".rbxcdn.com"))


def image_fact(t, o):
    if Image is None:
        return None
    try:
        ut, uo = image_url_of(t), image_url_of(o)
        if not (ut and uo):
            return None
        return image_similarity(fetch_image(ut), fetch_image(uo))
    except urllib.error.HTTPError as e:
        # Roblox가 막은 것이면 일괄 검사가 멈추도록 알린다. 원작의 다른 사이트 그림이 막힌 것은 그 비교만 건너뛴다
        if e.code == 429 and _is_roblox_host(e.url):
            raise
        return None
    except Exception:
        return None
