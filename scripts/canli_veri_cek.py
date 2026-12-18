import hashlib
#!/usr/bin/env python3
"""
İşRehberim Canlı Veri, Kamu Alımları ve Özel Sektör İlan Toplayıcı
- Kamu kaynaklarını (ÖSYM, Kariyer Kapısı, Resmî Gazete, Engelsiz İŞKUR) kontrol eder -> data/kaynak_durumu.json
- ÖSYM ve Resmî Gazete duyurularını çeker -> data/kamu_duyurulari.json
- Resmî Gazete'deki sürekli işçi / sözleşmeli personel / kamu alımlarını çeker -> data/canli_kamu_ilanlari.json
- Özel sektör / uzaktan iş ilanlarını çeker, 7 günlük taze havuzla birleştirir -> data/ozel_ilanlar.json
"""

import argparse
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

USER_AGENT = "IsRehberimBot/1.1 (+https://isrehberim.github.io/)"
BLOCKED_DOMAINS = ("t.me", "telegram.me", "wa.me", "bit.ly", "tinyurl.com", "cutt.ly", "shorturl.at")
SCAM_KEYWORDS = ("kapora", "kayit ucreti", "evrak ucreti", "on odeme", "iban", "komisyon ucreti")

TURKIYE_81_ILLER = [
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya",
    "Ardahan", "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik",
    "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum",
    "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir",
    "Gaziantep", "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Iğdır", "Isparta", "İstanbul",
    "İzmir", "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri", "Kırıkkale",
    "Kırklareli", "Kırşehir", "Kilis", "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa",
    "Mardin", "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu", "Osmaniye",
    "Rize", "Sakarya", "Samsun", "Şanlıurfa", "Siirt", "Sinop", "Sivas", "Şırnak",
    "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak"
]

CITY_ALIASES = {
    "icel": "Mersin",
    "afyon": "Afyonkarahisar",
    "antep": "Gaziantep",
    "urfa": "Şanlıurfa",
    "maras": "Kahramanmaraş",
    "izmit": "Kocaeli",
    "adapazari": "Sakarya",
    "antakya": "Hatay",
}


def tr_lower(s):
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def ascii_fold(s):
    t = tr_lower(s)
    trans = str.maketrans("çğıöşüı", "cgiosui")
    return t.translate(trans)


def clean_text(text):
    clean = html.unescape(text or "")
    clean = re.sub(r"<[^>]+>", " ", clean)
    return re.sub(r"\s+", " ", clean).strip()


def strip_html(text):
    clean = clean_text(text)
    return clean[:180] + ("..." if len(clean) > 180 else "")


def http_get_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def http_post_json(url, payload, timeout=15):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def http_get_text(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; IsRehberim/1.1)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        charset = None
        try:
            charset = resp.headers.get_content_charset()
        except Exception:
            charset = None
        if not charset:
            m = re.search(rb'charset=["\']?([a-zA-Z0-9_-]+)', raw[:2048], re.I)
            if m:
                charset = m.group(1).decode("ascii", errors="ignore")
        for enc in [charset, "utf-8", "windows-1254", "iso-8859-9"]:
            if not enc:
                continue
            try:
                return raw.decode(enc)
            except Exception:
                continue
        return raw.decode("utf-8", errors="replace")


def check_public_sources():
    sources = [
        {"id": "osym", "name": "ÖSYM Duyurular", "url": "https://www.osym.gov.tr/TR,8797/duyurular.html"},
        {"id": "kariyer_kapisi", "name": "Kariyer Kapısı", "url": "https://isealimkariyerkapisi.cbiko.gov.tr/"},
        {"id": "resmi_gazete", "name": "Resmî Gazete", "url": "https://www.resmigazete.gov.tr/"},
        {"id": "engelsiz_iskur", "name": "Engelsiz İŞKUR", "url": "https://engelsiz.iskur.gov.tr/"},
    ]
    results = []
    for src in sources:
        status = "unreachable"
        http_code = 0
        try:
            req = urllib.request.Request(src["url"], headers={"User-Agent": USER_AGENT}, method="HEAD")
            with urllib.request.urlopen(req, timeout=12) as resp:
                http_code = resp.status
                status = "ok" if 200 <= resp.status < 400 else "warn"
        except Exception:
            try:
                req = urllib.request.Request(src["url"], headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    http_code = resp.status
                    status = "ok" if 200 <= resp.status < 400 else "warn"
            except Exception:
                status = "unreachable"
        results.append({
            "id": src["id"],
            "name": src["name"],
            "url": src["url"],
            "status": status,
            "http_code": http_code,
        })
    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "sources": results,
    }


def is_safe_item(item):
    url = (item.get("url") or item.get("officialUrl") or "").strip()
    if not url.lower().startswith("https://"):
        return False
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if any(host == d or host.endswith("." + d) for d in BLOCKED_DOMAINS):
        return False
    folded = ascii_fold(f"{item.get('title', '')} {item.get('company', '')} {item.get('note', '')}")
    if any(k in folded for k in SCAM_KEYWORDS):
        return False
    return True


def normalize_city(raw_city):
    if not raw_city:
        return "Türkiye"
    folded = ascii_fold(raw_city)
    if any(k in folded for k in ("remote", "uzaktan", "anywhere", "worldwide", "home office")):
        return "Uzaktan"
    for alias, target in CITY_ALIASES.items():
        if re.search(rf"\b{alias}\b", folded):
            return target
    for c in sorted(TURKIYE_81_ILLER, key=len, reverse=True):
        if ascii_fold(c) in folded:
            return c
    return raw_city.strip()[:40]


def is_remote_text(title, snippet=""):
    folded = ascii_fold(f"{title} {snippet}")
    return any(k in folded for k in ("uzaktan", "home office", "remote", "evden calisma"))


def is_disabled_text(title, snippet=""):
    folded = ascii_fold(f"{title} {snippet}")
    return "engelli" in folded


def fetch_jooble(api_key):
    if not api_key:
        return [], False
    items = []
    endpoint_base = "https://tr.jooble.org/api"
    try:
        http_post_json(f"{endpoint_base}/{api_key}", {"keywords": "", "location": "Türkiye", "page": 1})
    except Exception as e:
        if "403" in str(e):
            endpoint_base = "https://jooble.org/api"
            print("[Jooble] tr.jooble.org 403 verdi, jooble.org/api deneniyor...")

    # Çekirdek sorgular her çalışmada taranır (önce engelli & uzaktan!)
    core_queries = [
        ("engelli", "Türkiye", 5),
        ("uzaktan", "Türkiye", 3),
        ("home office OR evden", "Türkiye", 2),
        ("engelli kadrosu", "Türkiye", 2),
        ("", "Türkiye", 6),
        ("satış OR mağaza OR kasiyer", "Türkiye", 2),
        ("büro OR sekreter OR muhasebe", "Türkiye", 2),
        ("şoför OR kurye OR depo", "Türkiye", 2),
        ("güvenlik OR temizlik OR garson", "Türkiye", 2),
        ("tekniker OR mühendis OR usta", "Türkiye", 2),
        ("hemşire OR sağlık OR hasta", "Türkiye", 2),
        ("çağrı merkezi OR müşteri temsilcisi", "Türkiye", 1),
        ("", "İstanbul", 2),
        ("", "Ankara", 2),
        ("", "İzmir", 2),
    ]

    # Kalan 78 Anadolu ili 3 dönüşümlü gruba bölünür; kota dostu şekilde 81 il sürekli taze tutulur
    other_cities = [c for c in TURKIYE_81_ILLER if c not in ("İstanbul", "Ankara", "İzmir")]
    slot = (datetime.now(timezone.utc).timetuple().tm_yday * 3 + (datetime.now(timezone.utc).hour // 6)) % 3
    city_slice = [c for i, c in enumerate(other_cities) if i % 3 == slot]
    queries = core_queries + [("", c, 1) for c in city_slice]

    rate_limited = False
    for idx, (query, loc, max_pages) in enumerate(queries):
        if rate_limited:
            break
        for page in range(1, max_pages + 1):
            time.sleep(0.45)
            try:
                data = http_post_json(
                    f"{endpoint_base}/{api_key}",
                    {"keywords": query, "location": loc, "page": page},
                )
            except urllib.error.HTTPError as he:
                if he.code in (429, 403):
                    print(f"[Jooble] hız/kota sınırı ({he.code}), kısa bekleniyor...")
                    time.sleep(2.5)
                    try:
                        data = http_post_json(
                            f"{endpoint_base}/{api_key}",
                            {"keywords": query, "location": loc, "page": page},
                        )
                    except Exception as e2:
                        print(f"[Jooble] durduruldu ({query}/{loc}): {e2}")
                        rate_limited = True
                        break
                else:
                    print(f"[Jooble] HTTP hata ({query}/{loc} s.{page}): {he.code}")
                    break
            except Exception as e:
                print(f"[Jooble] hata ({query}/{loc} s.{page}): {e}")
                break

            jobs = data.get("jobs", [])
            if not jobs:
                break
            for job in jobs:
                title = clean_text(job.get("title") or "")
                url = (job.get("link") or "").strip()
                if not title or not url:
                    continue
                snippet = job.get("snippet") or ""
                is_disabled = is_disabled_text(title, snippet)
                is_remote = is_remote_text(title, snippet)
                items.append({
                    "id": "JOOBLE-" + hashlib.md5((url or title).encode("utf-8")).hexdigest()[:10],
                    "title": title,
                    "company": clean_text(job.get("company") or "Jooble İşvereni"),
                    "city": normalize_city(job.get("location") or "Türkiye"),
                    "category": "Engelli" if is_disabled else "Genel",
                    "workType": "Uzaktan" if is_remote else "Tam Zamanlı",
                    "source": "Jooble Türkiye",
                    "url": url,
                    "note": strip_html(snippet or "Jooble Türkiye üzerinden canlı ilan."),
                    "isLive": True,
                })
    return items, rate_limited


def fetch_careerjet(affid):
    if not affid:
        return []
    items = []
    try:
        params = urllib.parse.urlencode({
            "locale_code": "tr_TR",
            "keywords": "engelli OR tekniker OR büro OR satış",
            "location": "Türkiye",
            "affid": affid,
            "user_ip": "127.0.0.1",
            "user_agent": USER_AGENT,
            "pagesize": 30,
        })
        data = http_get_json(f"https://public.api.careerjet.net/search?{params}")
        for job in data.get("jobs", [])[:30]:
            title = clean_text(job.get("title") or "")
            url = (job.get("url") or "").strip()
            if not title or not url:
                continue
            desc = job.get("description") or ""
            items.append({
                "id": "CAREERJET-" + hashlib.md5((url or title).encode("utf-8")).hexdigest()[:10],
                "title": title,
                "company": clean_text(job.get("company") or "Careerjet İşvereni"),
                "city": normalize_city(job.get("locations") or "Türkiye"),
                "category": "Engelli" if is_disabled_text(title, desc) else "Genel",
                "workType": "Uzaktan" if is_remote_text(title, desc) else "Tam Zamanlı",
                "source": "Careerjet Türkiye",
                "url": url,
                "note": strip_html(desc or "Careerjet Türkiye üzerinden canlı ilan."),
                "isLive": True,
            })
    except Exception as e:
        print(f"[Careerjet] hata: {e}")
    return items


def fetch_remotive():
    items = []
    try:
        data = http_get_json("https://remotive.com/api/remote-jobs?limit=15")
        for job in data.get("jobs", [])[:12]:
            title = clean_text(job.get("title") or "")
            url = (job.get("url") or "").strip()
            if not title or not url:
                continue
            cat = clean_text(job.get("category") or "Genel")
            items.append({
                "id": f"REMOTIVE-{job.get('id', len(items)+1)}",
                "title": title,
                "company": clean_text(job.get("company_name") or "Remotive"),
                "city": "Uzaktan",
                "category": "Uzaktan (Global)",
                "workType": "Uzaktan / Remote",
                "source": "Remotive",
                "url": url,
                "note": f"Uzaktan çalışma fırsatı ({cat}).",
                "isLive": True,
            })
    except Exception as e:
        print(f"[Remotive] hata: {e}")
    return items


def fetch_remoteok():
    items = []
    try:
        data = http_get_json("https://remoteok.com/api")
        for job in (data[1:] if isinstance(data, list) else [])[:12]:
            title = clean_text(job.get("position") or "")
            url = (job.get("url") or "").strip()
            if not title or not url:
                continue
            items.append({
                "id": f"REMOTEOK-{job.get('id', len(items)+1)}",
                "title": title,
                "company": clean_text(job.get("company") or "Remote OK"),
                "city": "Uzaktan",
                "category": "Uzaktan (Global)",
                "workType": "Uzaktan / Remote",
                "source": "Remote OK",
                "url": url,
                "note": "Remote OK üzerinden küresel uzaktan çalışma ilanı.",
                "isLive": True,
            })
    except Exception as e:
        print(f"[Remote OK] hata: {e}")
    return items


def deduplicate(items):
    seen = set()
    unique = []
    for item in items:
        if not is_safe_item(item):
            continue
        key = (
            re.sub(r"\s+", " ", tr_lower(item.get("company", ""))).strip(),
            re.sub(r"\s+", " ", tr_lower(item.get("title", ""))).strip(),
            tr_lower(item.get("city", "")).strip(),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def merge_with_7day_pool(new_items, existing_path):
    today_iso = datetime.now(timezone.utc).date().isoformat()
    cutoff_date = (datetime.now(timezone.utc).date() - timedelta(days=7)).isoformat()

    for it in new_items:
        it["fetched_at"] = today_iso

    old_items = []
    if os.path.exists(existing_path):
        try:
            with open(existing_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, list):
                for it in loaded:
                    fdate = str(it.get("fetched_at") or today_iso)
                    if fdate >= cutoff_date:
                        it.setdefault("fetched_at", fdate)
                        old_items.append(it)
        except Exception:
            old_items = []

    # Yeni gelenler öncelikli (fetched_at bugüne güncellenir), ardından 7 gün içindeki eski tazeler
    return deduplicate(new_items + old_items)


def detect_city_from_title(title):
    folded = ascii_fold(title)
    for c in sorted(TURKIYE_81_ILLER, key=len, reverse=True):
        if ascii_fold(c) in folded:
            return c
    return "Türkiye"


def extract_institution_from_title(title):
    for sep in ("–", "-", ":"):
        if sep in title:
            left = title.split(sep, 1)[0].strip()
            if 4 <= len(left) <= 90:
                return left
    m = re.match(r"^(.{4,80}?(?:Bakanlığı|Başkanlığı|Genel Müdürlüğü|Üniversitesi|Belediyesi|Kurumu|Müdürlüğü))", title, re.I)
    if m:
        return m.group(1).strip()
    return "Resmî Kamu Kurumu"


def fetch_public_announcements_and_jobs():
    announcements = []
    live_public_jobs = []
    seen_titles = set()
    guide_found = False
    guide_title = ""
    guide_url = ""

    # 1) ÖSYM Duyurular (tr_lower ile büyük harfli KILAVUZ/YERLEŞTİRME/SONUÇ başlıkları yakalanır)
    try:
        html_osym = http_get_text("https://www.osym.gov.tr/TR,8797/duyurular.html")
        for href, raw_text in re.findall(r"""<a[^>]+href=["']([^"']+)["'][^>]*>(.*?)</a>""", html_osym, re.I | re.S):
            title = clean_text(raw_text)
            if len(title) < 18 or len(title) > 220:
                continue
            low = tr_lower(title)
            if not any(k in low for k in ("ekpss", "kpss", "tercih", "yerleştirme", "kılavuz", "atama", "kura")):
                continue
            full_url = urllib.parse.urljoin("https://www.osym.gov.tr/", href)
            if not full_url.lower().startswith("https://"):
                continue
            if title in seen_titles:
                continue
            seen_titles.add(title)

            tag = "ÖSYM"
            if any(k in low for k in ("sonuç", "sonuçları")):
                tag = "ÖSYM Sonuç"
            elif any(k in low for k in ("kılavuz", "tercih", "yerleştirme")):
                tag = "ÖSYM Kılavuz"
                if not guide_found:
                    guide_found = True
                    guide_title = title
                    guide_url = full_url

            announcements.append({"source": tag, "title": title, "url": full_url})
            if len([a for a in announcements if a["source"].startswith("ÖSYM")]) >= 8:
                break
    except Exception as e:
        print(f"[ÖSYM Duyuru] hata: {e}")

    # 2) Resmî Gazete Ana Sayfa + Çeşitli İlanlar (Sürekli İşçi, Sözleşmeli Personel, KİT / Bakanlık Alımları)
    rg_pages = ["https://www.resmigazete.gov.tr/"]
    try:
        html_rg_home = http_get_text("https://www.resmigazete.gov.tr/")
        # Çeşitli İlanlar alt sayfasını da bulup tara
        for href, raw_text in re.findall(r"""<a[^>]+href=["']([^"']+)["'][^>]*>(.*?)</a>""", html_rg_home, re.I | re.S):
            txt_low = tr_lower(clean_text(raw_text))
            if "çeşitli ilan" in txt_low or "cesitli ilan" in ascii_fold(txt_low):
                sub_url = urllib.parse.urljoin("https://www.resmigazete.gov.tr/", href)
                if sub_url.lower().startswith("https://") and sub_url not in rg_pages:
                    rg_pages.append(sub_url)
                    break

        for page_url in rg_pages:
            page_html = html_rg_home if page_url == rg_pages[0] else http_get_text(page_url)
            for href, raw_text in re.findall(r"""<a[^>]+href=["']([^"']+)["'][^>]*>(.*?)</a>""", page_html, re.I | re.S):
                title = clean_text(raw_text)
                if len(title) < 18 or len(title) > 240:
                    continue
                low = tr_lower(title)
                if any(bad in low for bad in ("yönetmelik", "yönetmeliğinde", "harp okulları", "tebliğ", "anayasa mahkemesi", "kurul kararı", "özelleştirme", "ihale", "imza sirküleri")):
                    if not any(must in low for must in ("sürekli işçi", "işçi alım", "personel alım", "memur alım", "sözleşmeli personel", "ekpss", "kpss")):
                        continue
                if not any(k in low for k in ("sürekli işçi", "işçi alım", "personel alım", "memur alım", "sözleşmeli personel", "kadro", "atama", "ekpss", "kpss", "kura", "açıktan atama")):
                    continue
                full_url = urllib.parse.urljoin(page_url, href)
                if not full_url.lower().startswith("https://"):
                    continue
                if title in seen_titles:
                    continue
                seen_titles.add(title)

                announcements.append({"source": "Resmî Gazete", "title": title, "url": full_url})

                # Kamu İlanları sekmesine doğrudan düşecek canlı alım kartı
                is_worker = any(k in low for k in ("sürekli işçi", "işçi alım", "kamu işçisi"))
                job_id = "rg-" + hashlib.md5((full_url + title).encode("utf-8")).hexdigest()[:10]
                live_public_jobs.append({
                    "id": job_id,
                    "exam": "SINAVSIZ",
                    "isScoreExempt": True,
                    "sourceLabel": "Resmî Gazete · Canlı Alım",
                    "title": title,
                    "institution": extract_institution_from_title(title),
                    "city": detect_city_from_title(title),
                    "district": "",
                    "eduLevel": "Tüm Düzeyler",
                    "scoreType": "Sürekli İşçi / İlan Şartlı" if is_worker else "KPSS Şartsız / Sözleşmeli",
                    "qualCodes": [],
                    "specialConditions": [
                        "Resmî Gazete üzerinden yayınlanan güncel kamu alım ilanı",
                        "Başvuru tarihi ve şartları için ilanı açınız (İŞKUR / Kurum Portalı)"
                    ],
                    "requiresDriverLicense": False,
                    "requiresComputerCert": False,
                    "requiresManualDocCheck": True,
                    "lastCutoff": None,
                    "deadlineDays": 7,
                    "isUpdated": False,
                    "isNew": True,
                    "isLivePublic": True,
                    "officialUrl": full_url,
                })
                if len(live_public_jobs) >= 25:
                    break
    except Exception as e:
        print(f"[Resmî Gazete Duyuru] hata: {e}")

    today_iso = datetime.now(timezone.utc).date().isoformat()
    for it in live_public_jobs:
        it["fetched_at"] = today_iso

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "has_active_guide": guide_found,
        "guide_title": guide_title,
        "guide_url": guide_url,
        "live_job_count": len(live_public_jobs),
        "announcements": announcements,
    }, live_public_jobs


def main():
    parser = argparse.ArgumentParser(description="İşRehberim Canlı Veri Toplayıcı")
    parser.add_argument("--only-public", action="store_true", help="Yalnızca kamu kaynakları ve Resmî Gazete ilanlarını çek")
    args = parser.parse_args()

    status_data = check_public_sources()
    pub_ann, live_pub_jobs = fetch_public_announcements_and_jobs()

    with open(os.path.join(DATA_DIR, "kamu_duyurulari.json"), "w", encoding="utf-8") as f:
        json.dump(pub_ann, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(DATA_DIR, "canli_kamu_ilanlari.json"), "w", encoding="utf-8") as f:
        json.dump(live_pub_jobs, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(DATA_DIR, "kaynak_durumu.json"), "w", encoding="utf-8") as f:
        json.dump(status_data, f, ensure_ascii=False, separators=(',', ':'))

    if args.only_public:
        print(f"Kamu taraması tamamlandı: {len(pub_ann['announcements'])} duyuru, {len(live_pub_jobs)} canlı kamu ilanı.")
        return

    jooble_key = os.environ.get("JOOBLE_API_KEY", "").strip()
    careerjet_affid = os.environ.get("CAREERJET_AFFID", "").strip()

    all_jobs = []
    jooble_items, _ = fetch_jooble(jooble_key)
    all_jobs.extend(jooble_items)
    all_jobs.extend(fetch_careerjet(careerjet_affid))
    all_jobs.extend(fetch_remotive())
    all_jobs.extend(fetch_remoteok())

    ozel_path = os.path.join(DATA_DIR, "ozel_ilanlar.json")
    clean_jobs = merge_with_7day_pool(all_jobs, ozel_path)
    with open(ozel_path, "w", encoding="utf-8") as f:
        json.dump(clean_jobs, f, ensure_ascii=False, separators=(',', ':'))

    print(
        f"Tamamlandı: {len(status_data['sources'])} kamu kaynağı, "
        f"{len(live_pub_jobs)} canlı kamu/işçi ilanı, "
        f"{len(clean_jobs)} tekil canlı özel ilan (7 günlük taze havuz) yazıldı."
    )


if __name__ == "__main__":
    main()
