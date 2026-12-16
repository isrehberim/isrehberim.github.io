#!/usr/bin/env python3
"""
İşRehberim Canlı Veri ve Özel Sektör İlan Toplayıcı
- Kamu kaynaklarını (ÖSYM, Kariyer Kapısı, Resmî Gazete, Engelsiz İŞKUR) kontrol eder -> data/kaynak_durumu.json
- Özel sektör / uzaktan iş ilanlarını çeker, güvenlik filtresinden geçirir ve tekilleştirir -> data/ozel_ilanlar.json
  Kaynaklar:
    1) Jooble Türkiye API (JOOBLE_API_KEY tanımlıysa)
    2) Careerjet Türkiye API (CAREERJET_AFFID tanımlıysa)
    3) Remotive Public API (anahtarsız)
    4) Remote OK Public API (anahtarsız)
"""

import html
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

USER_AGENT = "IsRehberimBot/1.0 (+https://isrehberim.github.io/)"
BLOCKED_DOMAINS = ("t.me", "telegram.me", "wa.me", "bit.ly", "tinyurl.com", "cutt.ly", "shorturl.at")
SCAM_KEYWORDS = ("kapora", "kayıt ücreti", "kayit ucreti", "evrak ücreti", "ön ödeme", "on odeme", "iban", "komisyon ücreti")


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
    url = (item.get("url") or "").strip()
    if not url.startswith("https://"):
        return False
    host = urllib.parse.urlparse(url).hostname or ""
    host = host.lower()
    if any(host == d or host.endswith("." + d) for d in BLOCKED_DOMAINS):
        return False
    hay = f"{item.get('title', '')} {item.get('company', '')} {item.get('note', '')}".lower()
    if any(k in hay for k in SCAM_KEYWORDS):
        return False
    return True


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

def tr_lower(s):
    return (s or "").replace("I", "ı").replace("İ", "i").lower()

def normalize_city(raw_city):
    if not raw_city:
        return "Türkiye"
    low = tr_lower(raw_city)
    if "remote" in low or "uzaktan" in low or "anywhere" in low or "worldwide" in low or "home office" in low:
        return "Uzaktan"
    if "istanbul" in low or "İstanbul" in raw_city:
        return "İstanbul"
    if "izmir" in low:
        return "İzmir"
    if "icel" in low or "İçel" in raw_city:
        return "Mersin"
    for c in sorted(TURKIYE_81_ILLER, key=len, reverse=True):
        if tr_lower(c) in low:
            return c
    return raw_city.strip()[:40]


def clean_text(text):
    clean = html.unescape(text or "")
    clean = re.sub(r"<[^>]+>", " ", clean)
    return re.sub(r"\s+", " ", clean).strip()


def strip_html(text):
    clean = clean_text(text)
    return clean[:180] + ("..." if len(clean) > 180 else "")


def fetch_jooble(api_key):
    if not api_key:
        return []
    items = []
    endpoint_base = "https://tr.jooble.org/api"
    try:
        http_post_json(f"{endpoint_base}/{api_key}", {"keywords": "", "location": "Türkiye", "page": 1})
    except Exception as e:
        if "403" in str(e):
            endpoint_base = "https://jooble.org/api"
            print("[Jooble] tr.jooble.org 403 verdi, jooble.org/api deneniyor...")
    # Günlük 100 istek sınırını aşmadan (~70 istek ile) 81 ilden taze Türkiye ilanları çeker
    queries = [
        ("", "Türkiye", 8),                          # Tüm Türkiye genel en yeni ilanlar (8 sayfa)
        ("engelli", "Türkiye", 5),                   # Engelli kadroları (5 sayfa)
        ("uzaktan", "Türkiye", 3),                   # Türkçe uzaktan işler (3 sayfa)
        ("satış OR mağaza OR kasiyer", "Türkiye", 2),
        ("büro OR sekreter OR muhasebe", "Türkiye", 2),
        ("şoför OR kurye OR depo", "Türkiye", 2),
        ("güvenlik OR temizlik OR garson", "Türkiye", 2),
        ("tekniker OR mühendis OR usta", "Türkiye", 2),
        ("hemşire OR sağlık OR hasta", "Türkiye", 2),
        ("çağrı merkezi OR müşteri temsilcisi", "Türkiye", 1),
        ("", "İstanbul", 2), ("", "Ankara", 2), ("", "İzmir", 2),
        ("", "Bursa", 1), ("", "Antalya", 1), ("", "Adana", 1), ("", "Konya", 1),
        ("", "Gaziantep", 1), ("", "Kocaeli", 1), ("", "Mersin", 1), ("", "Kayseri", 1),
        ("", "Diyarbakır", 1), ("", "Şanlıurfa", 1), ("", "Samsun", 1), ("", "Trabzon", 1),
        ("", "Eskişehir", 1), ("", "Denizli", 1), ("", "Sakarya", 1), ("", "Tekirdağ", 1),
        ("", "Manisa", 1), ("", "Hatay", 1), ("", "Muğla", 1), ("", "Aydın", 1),
        ("", "Balıkesir", 1), ("", "Kahramanmaraş", 1), ("", "Malatya", 1), ("", "Erzurum", 1),
        ("", "Van", 1), ("", "Elazığ", 1), ("", "Sivas", 1), ("", "Mardin", 1),
        ("", "Batman", 1), ("", "Edirne", 1), ("", "Çanakkale", 1), ("", "Afyonkarahisar", 1),
        ("", "Ordu", 1), ("", "Rize", 1), ("", "Zonguldak", 1), ("", "Isparta", 1),
    ]
    for idx, (query, loc, max_pages) in enumerate(queries):
        for page in range(1, max_pages + 1):
            try:
                data = http_post_json(
                    f"{endpoint_base}/{api_key}",
                    {"keywords": query, "location": loc, "page": page},
                )
                jobs = data.get("jobs", [])
                if not jobs:
                    break
                for job in jobs:
                    title = clean_text(job.get("title") or "")
                    url = (job.get("link") or "").strip()
                    if not title or not url:
                        continue
                    is_disabled = "engelli" in title.lower() or "engelli" in (job.get("snippet") or "").lower()
                    is_remote = "uzaktan" in title.lower() or "home office" in title.lower() or "remote" in (job.get("snippet") or "").lower()
                    items.append({
                        "id": f"JOOBLE-{idx}-{len(items)+1}",
                        "title": title,
                        "company": clean_text(job.get("company") or "Jooble İşvereni"),
                        "city": normalize_city(job.get("location") or "Türkiye"),
                        "category": "Engelli" if is_disabled else "Genel",
                        "workType": "Uzaktan" if is_remote else "Tam Zamanlı",
                        "source": "Jooble Türkiye",
                        "url": url,
                        "note": strip_html(job.get("snippet") or "Jooble Türkiye üzerinden canlı ilan."),
                        "isLive": True,
                    })
            except Exception as e:
                print(f"[Jooble] hata ({query}/{loc} s.{page}): {e}")
                break
    return items


def fetch_careerjet(affid):
    if not affid:
        return []
    items = []
    try:
        params = urllib.parse.urlencode({
            "locale_code": "tr_TR",
            "keywords": "engelli OR tekniker OR büro",
            "location": "Türkiye",
            "affid": affid,
            "user_ip": "127.0.0.1",
            "user_agent": USER_AGENT,
            "pagesize": 15,
        })
        data = http_get_json(f"https://public.api.careerjet.net/search?{params}")
        for job in data.get("jobs", [])[:15]:
            title = clean_text(job.get("title") or "")
            url = (job.get("url") or "").strip()
            if not title or not url:
                continue
            is_disabled = "engelli" in title.lower() or "engelli" in (job.get("description") or "").lower()
            items.append({
                "id": f"CAREERJET-{len(items)+1}",
                "title": title,
                "company": clean_text(job.get("company") or "Careerjet İşvereni"),
                "city": normalize_city(job.get("locations") or "Türkiye"),
                "category": "Engelli" if is_disabled else "Genel",
                "workType": "Tam Zamanlı",
                "source": "Careerjet Türkiye",
                "url": url,
                "note": strip_html(job.get("description") or "Careerjet Türkiye üzerinden canlı ilan."),
                "isLive": True,
            })
    except Exception as e:
        print(f"[Careerjet] hata: {e}")
    return items


def fetch_remotive():
    items = []
    try:
        data = http_get_json("https://remotive.com/api/remote-jobs?limit=12")
        for job in data.get("jobs", [])[:10]:
            title = clean_text(job.get("title") or "")
            url = (job.get("url") or "").strip()
            if not title or not url:
                continue
            items.append({
                "id": f"REMOTIVE-{job.get('id', len(items)+1)}",
                "title": title,
                "company": clean_text(job.get("company_name") or "Remotive"),
                "city": "Uzaktan",
                "category": "Uzaktan (Global)",
                "workType": "Uzaktan / Remote",
                "source": "Remotive",
                "url": url,
                "note": f"Uzaktan çalışma fırsatı ({job.get('category', 'Genel')}).",
                "isLive": True,
            })
    except Exception as e:
        print(f"[Remotive] hata: {e}")
    return items


def fetch_remoteok():
    items = []
    try:
        data = http_get_json("https://remoteok.com/api")
        for job in (data[1:] if isinstance(data, list) else [])[:10]:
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
            re.sub(r"\s+", " ", item.get("company", "").lower()).strip(),
            re.sub(r"\s+", " ", item.get("title", "").lower()).strip(),
            item.get("city", "").lower().strip(),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique



def http_get_text(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; IsRehberim/1.0)"})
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


def fetch_public_announcements():
    announcements = []
    seen_titles = set()
    guide_found = False
    guide_title = ""
    guide_url = ""

    # 1) ÖSYM Duyurular
    try:
        html_osym = http_get_text("https://www.osym.gov.tr/TR,8797/duyurular.html")
        for href, raw_text in re.findall(r"""<a[^>]+href=["']([^"']+)["'][^>]*>(.*?)</a>""", html_osym, re.I | re.S):
            title = clean_text(raw_text)
            if len(title) < 18 or len(title) > 200:
                continue
            low = title.lower()
            if not any(k in low for k in ("ekpss", "kpss", "tercih", "yerleştirme", "kılavuz", "atama", "kura")):
                continue
            full_url = urllib.parse.urljoin("https://www.osym.gov.tr/", href)
            if not full_url.startswith("https://"):
                continue
            if title in seen_titles:
                continue
            seen_titles.add(title)
            if not guide_found and any(k in low for k in ("kılavuz", "tercih", "yerleştirme")):
                guide_found = True
                guide_title = title
                guide_url = full_url
            announcements.append({"source": "ÖSYM", "title": title, "url": full_url})
            if len([a for a in announcements if a["source"] == "ÖSYM"]) >= 8:
                break
    except Exception as e:
        print(f"[ÖSYM Duyuru] hata: {e}")

    # 2) Resmî Gazete
    try:
        html_rg = http_get_text("https://www.resmigazete.gov.tr/")
        for href, raw_text in re.findall(r"""<a[^>]+href=["']([^"']+)["'][^>]*>(.*?)</a>""", html_rg, re.I | re.S):
            title = clean_text(raw_text)
            if len(title) < 18 or len(title) > 200:
                continue
            low = tr_lower(title)
            if any(bad in low for bad in ("yönetmelik", "yönetmeliğinde", "harp okulları", "tebliğ", "anayasa mahkemesi", "kurul kararı", "özelleştirme", "ihale", "imza sirküleri")):
                if not any(must in low for must in ("personel alım", "memur alım", "işçi alım", "sözleşmeli personel", "ekpss", "kpss")):
                    continue
            if not any(k in low for k in ("personel alım", "memur alım", "sözleşmeli personel", "işçi alım", "kadro", "atama", "ekpss", "kpss", "kura", "açıktan atama")):
                continue
            full_url = urllib.parse.urljoin("https://www.resmigazete.gov.tr/", href)
            if not full_url.startswith("https://"):
                continue
            if title in seen_titles:
                continue
            seen_titles.add(title)
            announcements.append({"source": "Resmî Gazete", "title": title, "url": full_url})
            if len([a for a in announcements if a["source"] == "Resmî Gazete"]) >= 8:
                break
    except Exception as e:
        print(f"[Resmî Gazete Duyuru] hata: {e}")

    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "has_active_guide": guide_found,
        "guide_title": guide_title,
        "guide_url": guide_url,
        "announcements": announcements,
    }


def main():
    status_data = check_public_sources()
    pub_ann = fetch_public_announcements()
    with open(os.path.join(DATA_DIR, "kamu_duyurulari.json"), "w", encoding="utf-8") as f:
        json.dump(pub_ann, f, ensure_ascii=False, indent=2)
    with open(os.path.join(DATA_DIR, "kaynak_durumu.json"), "w", encoding="utf-8") as f:
        json.dump(status_data, f, ensure_ascii=False, indent=2)

    jooble_key = os.environ.get("JOOBLE_API_KEY", "").strip()
    careerjet_affid = os.environ.get("CAREERJET_AFFID", "").strip()

    all_jobs = []
    all_jobs.extend(fetch_jooble(jooble_key))
    all_jobs.extend(fetch_careerjet(careerjet_affid))
    all_jobs.extend(fetch_remotive())
    all_jobs.extend(fetch_remoteok())

    clean_jobs = deduplicate(all_jobs)
    with open(os.path.join(DATA_DIR, "ozel_ilanlar.json"), "w", encoding="utf-8") as f:
        json.dump(clean_jobs, f, ensure_ascii=False, indent=2)

    print(f"Tamamlandı: {len(status_data['sources'])} kamu kaynağı, {len(clean_jobs)} tekil canlı ilan yazıldı.")


if __name__ == "__main__":
    main()
