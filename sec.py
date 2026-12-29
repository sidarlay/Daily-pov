"""Klip seçimi: aramaların küçük resimlerini tek sayfada toplar ya da seçilen klipleri indirir."""
import io, json, os, pathlib, urllib.error, urllib.parse, urllib.request
from PIL import Image, ImageDraw
AJAN = {"User-Agent": "Mozilla/5.0 daily-pov"}
C = pathlib.Path("cikti"); C.mkdir(exist_ok=True)
K = os.environ["PIXABAY_KEY"].strip()

def api(**p):
    u = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": K, "safesearch": "true", **p})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=AJAN), timeout=60) as r: return json.load(r)["hits"]
    except urllib.error.HTTPError as e: raise SystemExit(f"Pixabay {e.code}") from None

def al(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=AJAN), timeout=300) as r: return r.read()

for n, q in enumerate(x.strip() for x in os.environ.get("ARAMALAR", "").split("|") if x.strip()):
    hits = api(q=q, video_type="film", per_page=24)
    s = Image.new("RGB", (6 * 260, 4 * 190 + 24), "black"); d = ImageDraw.Draw(s); d.text((6, 6), q, fill="yellow")
    for i, h in enumerate(hits):
        v = h["videos"]["medium"]; x, y = i % 6 * 260, i // 6 * 190 + 24
        try: im = Image.open(io.BytesIO(al(h["videos"]["tiny"].get("thumbnail") or v["thumbnail"]))).convert("RGB")
        except Exception: continue
        im.thumbnail((256, 168)); s.paste(im, (x, y))
        b = h["videos"].get("large") or v
        d.text((x + 2, y + 171), f'{h["id"]} {h["duration"]}s {b["width"] or v["width"]}x{b["height"] or v["height"]}', fill="white")
    s.save(C / f"{n:02d}.jpg", quality=85)

for kid in os.environ.get("KLIPLER", "").replace(",", " ").split():
    h = api(id=int(kid))[0]; b = h["videos"]["large"] if h["videos"].get("large", {}).get("url") else h["videos"]["medium"]
    (C / f"{kid}.mp4").write_bytes(al(b["url"]))
    (C / f"{kid}.json").write_text(json.dumps({"sayfa": h["pageURL"], "kisi": h["user"], "etiket": h["tags"]}, ensure_ascii=False))
