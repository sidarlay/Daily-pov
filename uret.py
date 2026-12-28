"""Daily POV: 'python uret.py hazirla 10' sıradaki boşluk kadar video üretir, 'python uret.py gonder' Buffer'a ekler."""
import csv, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

KOK = Path(__file__).parent
SITE = KOK / "site"
AYAR = json.loads((KOK / "ayarlar.json").read_text("utf-8"))
PIXABAY = os.environ.get("PIXABAY_URL", "https://pixabay.com/api/videos/")
BUFFER = os.environ.get("BUFFER_URL", "https://api.buffer.com")
W, H = 1080, 1920
AJAN = {"User-Agent": "Mozilla/5.0 daily-pov"}


def oku(ad): return json.loads((KOK / ad).read_text("utf-8"))
def yaz(ad, v): (KOK / ad).write_text(json.dumps(v, ensure_ascii=False, indent=1), "utf-8")


def anahtar(ad):
    v = os.environ.get(ad, "").strip()
    if not v: sys.exit(f"{ad} eksik: Settings > Secrets and variables > Actions altına ekleyin.")
    return v


def klip_bul(arama, kullanilan):
    p = urllib.parse.urlencode({"key": anahtar("PIXABAY_KEY"), "q": arama, "video_type": "film",
                                "safesearch": "true", "per_page": 50})
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{PIXABAY}?{p}", headers=AJAN), timeout=60) as r:
            hits = json.load(r)["hits"]
    except urllib.error.HTTPError as e:
        # Adres anahtarı içerdiği için hata metnine yazılmaz.
        raise RuntimeError(f"Pixabay {e.code} hatası verdi (anahtarı kontrol edin)") from None
    aday = []
    for sira, h in enumerate(hits):
        if h["id"] in kullanilan or h["duration"] < 5: continue
        s = h["videos"]["medium"]
        dik = s["height"] > s["width"]
        b = h["videos"].get("large") or {}
        if not dik and b.get("url") and 0 < b.get("size", 0) < 120_000_000: s = b
        if s.get("url"): aday.append((not dik, sira, h, s))
    if not aday: return None
    _, _, h, s = min(aday, key=lambda a: a[:2])
    return {"id": h["id"], "url": s["url"], "sayfa": h["pageURL"], "kisi": h["user"]}


def yazi_resmi(metin, hedef):
    boy = 68
    f = ImageFont.truetype(str(KOK / "font/Poppins-Bold.ttf"), boy)
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    satirlar, s = [], ""
    for k in metin.split():
        if d.textlength(f"{s} {k}".strip(), font=f) > W - 240: satirlar.append(s); s = k
        else: s = f"{s} {k}".strip()
    satirlar.append(s)
    y = 480
    for s in satirlar:
        d.text((W / 2, y), s, font=f, fill="white", anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0, 215))
        y += int(boy * 1.32)
    im.save(hedef)


def ham_klip(arama, durum):
    """Aynı arama için klip bir kez indirilir, farklı bölümleri farklı yazılarla kullanılır."""
    k = durum["klipler"].get(arama)
    if not k:
        k = klip_bul(arama, {x["id"] for x in durum["klipler"].values()})
        if not k: return None, None
    yol = KOK / "ham" / f"{k['id']}.mp4"
    if not yol.exists():
        yol.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(k["url"], headers=AJAN), timeout=180) as c:
            yol.write_bytes(c.read())
    durum["klipler"][arama] = k
    return k, yol


def kurgula(klip, metin, hedef, tur):
    png = hedef.with_suffix(".png"); sn = AYAR["saniye"]
    if metin: yazi_resmi(metin, png)
    else: Image.new("RGBA", (W, H)).save(png)
    sure = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(klip)], check=True, capture_output=True, text=True).stdout)
    bas = max(0.0, sure - sn) * (tur % 5) / 4
    fl = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,setsar=1[v];"
          f"[v][1:v]overlay=0:0,fade=t=in:d=0.3,format=yuv420p[o]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-ss", f"{bas:.2f}", "-i", str(klip), "-i", str(png),
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-filter_complex", fl, "-map", "[o]",
                    "-map", "2:a", "-t", str(sn), "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                    "-maxrate", "8M", "-bufsize", "16M", "-c:a", "aac", "-movflags", "+faststart", str(hedef)], check=True)
    png.unlink()


def bos_ad(ad): return ad.replace(".mp4", "-bos.mp4")


def tur_no(r, liste):
    return sum(1 for x in liste if x["arama"] == r["arama"] and int(x["no"]) < int(r["no"]))


def son_videolar(durum, liste, yeni):
    """Sayfadaki son 12 video; yazısız hali eksik olanın o hali de üretilir."""
    nolar = (durum["yapilan"] + [i["no"] for i in yeni])[-12:][::-1]; cikan = []
    for r in sorted((x for x in liste if int(x["no"]) in nolar), key=lambda x: nolar.index(int(x["no"]))):
        ad = f"pov-{int(r['no']):04d}.mp4"; k = durum["klipler"].get(r["arama"])
        if not k or not (SITE / ad).exists(): continue
        try:
            if not (SITE / bos_ad(ad)).exists():
                _, ham = ham_klip(r["arama"], durum); kurgula(ham, None, SITE / bos_ad(ad), tur_no(r, liste))
        except (RuntimeError, OSError, subprocess.CalledProcessError) as e:
            print(f"{r['no']} yazısız: {e}"); continue
        cikan.append({**r, "no": int(r["no"]), "sayfa": k["sayfa"], "kisi": k["kisi"], "dosya": ad})
    if cikan: sayfa(cikan)


def sayfa(isler):
    from html import escape
    k = "".join(f"<section><h2>{i['no']}</h2><video src='{i['dosya']}' controls playsinline preload='metadata'></video>"
                f"<p><a class=b href='{i['dosya']}' download>Videoyu indir</a></p><p><a class='b c' href='{bos_ad(i['dosya'])}' download>Yazısız indir</a></p><p>{escape(i['yazi'])}</p><p class=k>His: {escape(i['his'])}<br>"
                f"Klip: <a href='{escape(i['sayfa'])}'>{escape(i['kisi'])} / Pixabay</a></p></section>" for i in isler)
    (SITE / "index.html").write_text(
        "<!DOCTYPE html><html lang=tr><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        "<meta name=robots content=noindex><title>Daily POV</title><style>body{font:17px system-ui;margin:16px;"
        "background:#111;color:#eee}main{display:grid;gap:24px;grid-template-columns:repeat(auto-fill,minmax(240px,1fr))}"
        "video{width:100%;border-radius:12px}.k{color:#aaa}a{color:#8cf}.b{display:block;padding:14px;border-radius:12px;background:#8cf;color:#111;text-align:center;font-weight:600;text-decoration:none}.c{background:#333;color:#eee}</style><h1>Son hazırlananlar</h1><main>"
        + k + "</main></html>", "utf-8")


def bekleyen(durum):
    simdi = datetime.now(timezone.utc)
    return [t for t in durum["sira"] if datetime.fromisoformat(t) > simdi]


def sirayi_esitle(durum):
    """Elle silinen, ertelenen ya da erken paylaşılanlar yer açsın diye sırayı Buffer'dan okur."""
    try:
        saatler = set()
        for o in buffer("{ account { organizations { id } } }")["account"]["organizations"]:
            for e in buffer("query P($i: PostsInput!) { posts(first: 100, input: $i) { edges { node { dueAt } } } }",
                            {"i": {"organizationId": o["id"], "filter": {"status": ["scheduled"]}}})["posts"]["edges"]:
                if e["node"]["dueAt"]:
                    saatler.add(datetime.fromisoformat(e["node"]["dueAt"].replace("Z", "+00:00")).isoformat())
        durum["sira"] = sorted(saatler); print(f"Buffer sırasında {len(saatler)} video var.")
    except (RuntimeError, OSError, KeyError, TypeError) as e:
        print(f"Buffer sırası okunamadı, kendi kaydım kullanılıyor: {e}")


def bos_saat(sira, aralik):
    """Sıradakilere en az bir aralık uzak olan ilk saat."""
    t = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(minutes=15)
    for s in sorted(datetime.fromisoformat(x) for x in sira):
        if abs(s - t) < aralik: t = s + aralik
    return t


def hazirla(adet):
    durum = oku("durum.json"); SITE.mkdir(exist_ok=True); isler = []; yaz("hafta.json", isler)
    sirayi_esitle(durum); yaz("durum.json", durum)
    adet = min(adet, AYAR["sira_siniri"] - len(bekleyen(durum)))
    with open(KOK / "liste.csv", encoding="utf-8") as f: liste = list(csv.DictReader(f))
    if adet <= 0: print("Sıra dolu, video gerekmiyor."); son_videolar(durum, liste, []); return
    kalan = [r for r in liste if int(r["no"]) not in durum["yapilan"]]
    print(f"Listede {len(kalan)} yazı kaldı.")
    for r in kalan:
        if len(isler) >= adet: break
        try:
            k, ham = ham_klip(r["arama"], durum)
            if not k: print(f"{r['no']}: klip bulunamadı, atlandı"); continue
            ad = f"pov-{int(r['no']):04d}.mp4"
            kurgula(ham, r["yazi"], SITE / ad, tur_no(r, liste))
        except (RuntimeError, OSError, subprocess.CalledProcessError) as e:
            print(f"{r['no']}: {type(e).__name__}: {e}"); continue
        isler.append({**r, "no": int(r["no"]), "sayfa": k["sayfa"], "kisi": k["kisi"], "dosya": ad})
        print(f"{r['no']}: hazır")
    yaz("durum.json", durum)
    if not isler: sys.exit("Hiç video üretilemedi. Liste bitmiş olabilir ya da üstteki hataya bakın.")
    son_videolar(durum, liste, isler)
    eski = sorted(SITE.glob("*.mp4"), key=lambda p: p.name)
    for p in eski[:-AYAR["saklanan_video"]]:
        if p.name not in {i["dosya"] for i in isler}: p.unlink()
    yaz("hafta.json", isler)


def buffer(sorgu, degisken=None):
    v = json.dumps({"query": sorgu, "variables": degisken or {}}).encode()
    q = urllib.request.Request(BUFFER, v, {"Content-Type": "application/json", **AJAN,
                                           "Authorization": "Bearer " + anahtar("BUFFER_KEY")})
    try:
        with urllib.request.urlopen(q, timeout=60) as r: c = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Buffer {e.code}: {e.read().decode(errors='replace')[:300]}") from None
    if c.get("errors"): raise RuntimeError("Buffer: " + c["errors"][0].get("message", "hata"))
    return c["data"]


EKLE = """mutation E($i: CreatePostInput!) { createPost(input: $i) {
 ... on PostActionSuccess { post { id dueAt } } ... on MutationError { message } } }"""


def gonder():
    taban = os.environ["SITE_URL"].rstrip("/"); isler = oku("hafta.json"); durum = oku("durum.json")
    if not isler: return
    kanallar = [k for o in buffer("{ account { organizations { id } } }")["account"]["organizations"]
                for k in buffer("query K($o: OrganizationId!) { channels(input: {organizationId: $o}) { id service } }",
                                {"o": o["id"]})["channels"] if k["service"].lower() in AYAR["kanallar"]]
    if not kanallar: sys.exit("Buffer'da bağlı TikTok ya da Instagram hesabı yok.")
    sira = bekleyen(durum); aralik = timedelta(minutes=24 * 60 / AYAR["gunde"]); hata = 0
    for i in isler:
        url = f"{taban}/{i['dosya']}"
        for _ in range(20):
            try:
                urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers=AJAN), timeout=20); break
            except OSError: time.sleep(float(os.environ.get("BEKLE", 10)))
        zaman = bos_saat(sira, aralik); tarih = zaman.strftime("%Y-%m-%dT%H:%M:%S.000Z"); eklendi = 0
        for k in kanallar:
            g = {"text": i["yazi"], "channelId": k["id"], "schedulingType": AYAR["yayin"], "mode": "customScheduled",
                 "dueAt": tarih, "assets": [{"video": {"url": url}}]}
            if k["service"].lower() == "instagram":
                g["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True}}
            try:
                c = buffer(EKLE, {"i": g})["createPost"]
                if not c.get("post"): raise RuntimeError(c.get("message", "bilinmeyen hata"))
                eklendi += 1; print(f"{i['no']} > {k['service']}: {tarih}")
            except (RuntimeError, OSError) as e: hata += 1; print(f"{i['no']} > {k['service']}: {e}")
        if eklendi:
            sira.append(zaman.isoformat()); durum["sira"] = sira
            durum["yapilan"].append(i["no"]); yaz("durum.json", durum)
    if hata: sys.exit(f"{hata} gönderi eklenemedi, üstteki satırlara bakın.")


if __name__ == "__main__":
    if sys.argv[1] == "hazirla": hazirla(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
    else: gonder()
