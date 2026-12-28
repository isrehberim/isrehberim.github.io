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

USER_AGENT = "IsRehberimBot/1.2 (+https://isrehberim.tr/)"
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
        {"id": "osym", "name": "ÖSYM Duyurular", "url": "https://osym.gov.tr/"},
        {"id": "kariyer_kapisi", "name": "Kariyer Kapısı", "url": "https://kariyerkapisi.gov.tr/isealim"},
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


def listing_identity(url):
    return "JOB-" + hashlib.sha256(str(url).strip().encode("utf-8")).hexdigest()[:24]


def deduplicate(items):
    seen_urls, seen_ids, unique = set(), set(), []
    for original in items:
        if not isinstance(original, dict) or not is_safe_item(original):
            continue
        item = dict(original)
        url = str(item.get("url") or "").strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        ident = str(item.get("id") or listing_identity(url))
        if ident in seen_ids:
            ident = listing_identity(url)
        if ident in seen_ids:
            continue
        item["id"] = ident
        seen_ids.add(ident)
        unique.append(item)
    return unique


def resolve_ozel_city(item):
    cur = (item.get("city") or "").strip()
    if cur and cur != "Türkiye":
        return cur
    detected = detect_city_from_title(f"{item.get('title', '')} {item.get('note', '')} {item.get('company', '')}")
    return detected if detected and detected != "Türkiye Geneli" else "Türkiye"

def ozel_sort_key(item):
    # 0 = Türkçe yerel / engelli / TR uzaktan, 1 = Global İngilizce (Remote OK / Remotive)
    src_name = (item.get("source") or "").lower()
    is_global = item.get("category") == "Uzaktan (Global)" or src_name in ("remote ok", "remotive")
    is_disabled = 0 if item.get("category") == "Engelli" else 1
    dt = str(item.get("fetched_at") or "")
    return (1 if is_global else 0, is_disabled, -int(dt.replace("-", "")[:8]) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", dt[:10]) else 0)

def merge_with_7day_pool(new_items, existing_path):
    today = datetime.now(timezone.utc).date().isoformat()
    cutoff = (datetime.now(timezone.utc).date() - timedelta(days=7)).isoformat()
    old = []
    try:
        with open(existing_path, encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, list):
            old = [x for x in loaded if isinstance(x, dict)]
    except (OSError, ValueError):
        pass
    old_ids = {x.get("url"):x.get("id") for x in old if x.get("url") and x.get("id")}
    fresh = []
    for original in new_items:
        item = dict(original)
        url = item.get("url")
        item["id"] = old_ids.get(url) or listing_identity(url)
        item["fetched_at"] = today
        # fetched_at is last seen, never a claimed publication date.
        fresh.append(item)
    retained = [x for x in old if isinstance(x.get("fetched_at"), str) and x["fetched_at"] >= cutoff]
    return deduplicate(fresh + retained)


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



TR_MONTHS = {
    "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "mayis": 5,
    "haziran": 6, "temmuz": 7, "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9,
    "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
}

def http_get_bytes(url, timeout=18, retries=3):
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as e:
            last_err = e
            import time
            time.sleep(0.6 * (attempt + 1))
    raise last_err

def clean_institution_heading(raw):
    t = clean_text(raw).rstrip(":").strip()
    t = re.sub(r"(?:Rektörlüğünden|Genel Müdürlüğünden|Başkanlığından|Bakanlığından|Müdürlüğünden|Valiliğinden|Belediye Başkanlığından|Belediyesinden|Daire Başkanlığından)$",
               lambda m: m.group(0)
               .replace("Rektörlüğünden", "Rektörlüğü")
               .replace("Genel Müdürlüğünden", "Genel Müdürlüğü")
               .replace("Başkanlığından", "Başkanlığı")
               .replace("Bakanlığından", "Bakanlığı")
               .replace("Müdürlüğünden", "Müdürlüğü")
               .replace("Valiliğinden", "Valiliği")
               .replace("Belediyesinden", "Belediyesi"), t, flags=re.I)
    return t.strip()

def parse_tr_date_range(text):
    """'22 Aralık 2026 – 28 Aralık 2026' gibi tarih aralığını (metin, bitiş_iso) olarak döndürür."""
    mon_pat = "|".join(TR_MONTHS.keys())
    m = re.search(rf"(\d{{1,2}})\s+({mon_pat})\s+(\d{{4}})\s*[-–—]\s*(\d{{1,2}})\s+({mon_pat})\s+(\d{{4}})", text, re.I)
    if m:
        d1, m1, y1, d2, m2, y2 = m.groups()
        try:
            end_dt = datetime(int(y2), TR_MONTHS[tr_lower(m2)], int(d2)).date()
            label = f"{int(d1)} {m1} – {int(d2)} {m2} {y2}"
            return label, end_dt.isoformat()
        except ValueError:
            pass
    m_num = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})\s*[-–—]\s*(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if m_num:
        d1, m1, y1, d2, m2, y2 = m_num.groups()
        try:
            end_dt = datetime(int(y2), int(m2), int(d2)).date()
            return f"{d1}.{m1}.{y1} – {d2}.{m2}.{y2}", end_dt.isoformat()
        except ValueError:
            pass
    return "", ""

def extract_rg_pdf_summary(pdf_bytes):
    """Resmî Gazete ilan PDF'inin ilk sayfasından temiz metin çıkarır."""
    try:
        from io import BytesIO
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(pdf_bytes))
        if not reader.pages:
            return ""
        txt = reader.pages[0].extract_text() or ""
        return re.sub(r"[ \t]+", " ", txt).strip()[:2800]
    except Exception:
        return ""

def is_recruitment_pdf(inst_text, pdf_text):
    low = tr_lower((inst_text or "") + " " + (pdf_text or ""))
    positive = (
        "sürekli işçi", "işçi alım", "işçi alınacak", "kamu işçisi",
        "sözleşmeli personel", "personel alım", "personel alınacak",
        "memur alım", "açıktan atama", "kadroya", "engelli", "eski hükümlü",
        "uzman yardımcısı", "müfettiş yardımcısı", "uzman yardımcılığı",
        "zabıta memuru", "itfaiye eri", "öğretim üyesi", "öğretim görevlisi",
        "araştırma görevlisi", "akademik personel", "kura", "bekçi alım"
    )
    if not any(k in low for k in positive):
        return False
    hard_negative = ("kamulaştırma", "icradan satılık", "iflas", "ihale ilanı", "taşınmaz satış", "iptal ilanı", "iptal edilmiştir")
    if any(b in low for b in hard_negative) and not any(m in low for m in ("sürekli işçi", "personel alım", "memur alım", "sözleşmeli personel")):
        return False
    return True

def tr_title(s):
    out = []
    for w in s.split():
        wl = tr_lower(w)
        if wl in ("ve", "ile", "veya", "için"):
            out.append(wl)
        elif wl in ("kpss", "ekpss", "işkur", "tcdd", "sgk", "dsi", "kyk", "meb", "msb", "egm", "4/b", "4/d"):
            out.append("İŞKUR" if wl == "işkur" else wl.upper())
        else:
            first = wl[0].replace("i", "İ").replace("ı", "I").upper() if wl else ""
            out.append(first + wl[1:])
    return " ".join(out)

def build_rg_headline(inst_clean, pdf_text):
    lines = [clean_text(ln) for ln in (pdf_text or "").splitlines() if clean_text(ln)]
    headline = ""
    for ln in lines[:14]:
        ln_low = tr_lower(ln)
        if ln_low.startswith(tr_lower(inst_clean)[:15]) and ln.endswith(":"):
            continue
        if any(skip in ln_low for skip in ("çeşitli ilan", "cesitli ilan", "sayfa ", "resmî gazete", "resmi gazete")):
            continue
        if ln_low.strip(" :.") in ("iptal ilanı", "duyuru", "ilan"):
            continue
        if any(k in ln_low for k in ("sürekli işçi", "işçi alım", "personel alım", "memur alım", "sözleşmeli personel", "öğretim üyesi", "öğretim görevlisi", "araştırma görevlisi", "zabıta", "itfaiye", "uzman yardımc", "müfettiş yardımc", "alım ilanı", "atama")):
            if 8 <= len(ln) <= 130:
                headline = ln.rstrip(":.")
                break
    if not headline:
        headline = "Kamu Personel / İşçi Alım İlanı"
    if headline.isupper() and len(headline) > 10:
        headline = tr_title(headline)
    m_cnt = re.search(r"(\d{1,3}(?:\.\d{3})*)\s*(sürekli işçi|işçi|sözleşmeli personel|personel|memur|zabıta|itfaiye|uzman yardımcısı)", tr_lower(pdf_text or ""))
    if m_cnt and m_cnt.group(1) not in headline:
        cnt_str = f"{m_cnt.group(1)} {m_cnt.group(2)}"
        headline = f"{headline} ({cnt_str})"
    return f"{inst_clean} — {headline}"[:170]

def merge_live_public_pool(new_items, existing_items, max_days=14, max_items=80):
    """Son 14 günün ve başvurusu henüz bitmemiş canlı kamu ilanlarını havuzda tutar."""
    today = datetime.now(timezone(timedelta(hours=3))).date()
    by_url = {}
    for it in list(existing_items or []) + list(new_items or []):
        url = (it.get("officialUrl") or "").strip()
        if not url.lower().startswith("https://"):
            continue
        end_iso = (it.get("applicationEndDate") or "").strip()
        if end_iso:
            try:
                if datetime.fromisoformat(end_iso).date() < today:
                    continue
            except ValueError:
                pass
        pub_iso = (it.get("publishedDate") or it.get("fetched_at") or "").strip()
        if pub_iso and not end_iso:
            try:
                if (today - datetime.fromisoformat(pub_iso[:10]).date()).days > max_days:
                    continue
            except ValueError:
                pass
        # Yeni kayıt eskisini güncellesin
        by_url[url] = it
    merged = list(by_url.values())
    merged.sort(key=lambda x: (x.get("publishedDate") or x.get("fetched_at") or ""), reverse=True)
    for it in merged:
        it['city'] = resolve_ozel_city(it)
    merged.sort(key=ozel_sort_key)
    return merged[:max_items]




def _parse_tr_single_date(text):
    """'05 Ocak 2027' veya '05.01.2027' formatini ISO tarihine cevirir."""
    if not text:
        return ""
    months = {
        "ocak": 1, "subat": 2, "şubat": 2, "mart": 3, "nisan": 4,
        "mayis": 5, "mayıs": 5, "haziran": 6, "temmuz": 7, "agustos": 8, "ağustos": 8,
        "eylul": 9, "eylül": 9, "ekim": 10, "kasim": 11, "kasım": 11, "aralik": 12, "aralık": 12,
    }
    t = tr_lower(clean_text(text))
    m = re.search(r"(\d{1,2})\s+(ocak|subat|şubat|mart|nisan|mayis|mayıs|haziran|temmuz|agustos|ağustos|eylul|eylül|ekim|kasim|kasım|aralik|aralık)\s+(20\d{2})", t)
    if m:
        d, mo_s, y = int(m.group(1)), m.group(2), int(m.group(3))
        mo = months.get(mo_s)
        if mo:
            try:
                return datetime(y, mo, d).date().isoformat()
            except ValueError:
                return ""
    m2 = re.search(r"(\d{1,2})[./](\d{1,2})[./](20\d{2})", t)
    if m2:
        d, mo, y = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
        try:
            return datetime(y, mo, d).date().isoformat()
        except ValueError:
            return ""
    return ""


def _kk_norm_key(inst, title):
    base = ascii_fold(f"{inst} {title}")
    base = re.sub(r"[^a-z0-9]+", " ", base)
    return " ".join(w for w in base.split() if len(w) > 2)[:80]


def _kk_fetch_html_playwright(url, timeout_ms=30000):
    """Playwright (headless Chromium) ile JS tabanli Kariyer Kapisi sayfasini render eder ve teshis logu uretir."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, "playwright_missing"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                locale="tr-TR",
                viewport={"width": 1366, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                ),
            )
            page = context.new_page()
            api_hits = []

            def on_response(resp):
                try:
                    rt = resp.request.resource_type
                    ct = (resp.headers.get("content-type") or "").lower()
                    if rt in ("xhr", "fetch") or "json" in ct:
                        if len(api_hits) < 12:
                            api_hits.append(f"{resp.status} {resp.url[:110]}")
                except Exception:
                    pass

            page.on("response", on_response)
            resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            http_status = resp.status if resp else 0
            final_url = page.url

            try:
                page.wait_for_selector(
                    "a[href*='IlanDetay'], table tbody tr, a:has-text('Başvur'), button:has-text('Başvur'), a:has-text('İlana Git')",
                    timeout=18000,
                )
            except Exception:
                pass
            page.wait_for_timeout(4000)

            rendered = page.content()
            diag = page.evaluate("""() => {
                const title = document.title || '';
                const bodyText = (document.body && document.body.innerText || '').replace(/\s+/g, ' ').trim();
                return {
                    title,
                    snippet: bodyText.slice(0, 260),
                    aCount: document.querySelectorAll('a').length,
                    trCount: document.querySelectorAll('tr').length,
                    btnCount: document.querySelectorAll('button').length,
                    hasBasvur: /başvur|ilana git/i.test(bodyText),
                    hasAktif: /aktif ilan/i.test(bodyText),
                };
            }""")
            print(
                f"[KK] Teşhis: HTTP={http_status}, URL={final_url[:80]}, "
                f"title={diag.get('title','')[:60]!r}, a={diag.get('aCount')}, "
                f"tr={diag.get('trCount')}, btn={diag.get('btnCount')}, "
                f"hasBasvur={diag.get('hasBasvur')}, hasAktif={diag.get('hasAktif')}",
                flush=True,
            )
            print(f"[KK] Metin özeti: {diag.get('snippet','')!r}", flush=True)
            if api_hits:
                print(f"[KK] XHR/API ({len(api_hits)}): " + " | ".join(api_hits[:6]), flush=True)

            dom_rows = page.evaluate("""() => {
                const out = [];
                const seen = new Set();
                document.querySelectorAll('a[href*="IlanDetay"]').forEach(a => {
                    const href = a.href || a.getAttribute('href') || '';
                    const row = a.closest('tr, li, .card, .ilan, div');
                    const txt = row ? row.innerText : a.innerText;
                    const key = href + '|' + (txt || '').slice(0, 80);
                    if (href && !seen.has(key)) {
                        seen.add(key);
                        out.push({href, text: txt || ''});
                    }
                });
                if (out.length === 0) {
                    document.querySelectorAll('table tbody tr').forEach(tr => {
                        const a = tr.querySelector('a[href]');
                        const txt = tr.innerText || '';
                        if (txt.trim().length > 20) {
                            out.push({href: a ? a.href : '', text: txt});
                        }
                    });
                }
                if (out.length === 0) {
                    const els = Array.from(document.querySelectorAll('a, button'));
                    els.forEach(el => {
                        const label = (el.innerText || '').trim().toLowerCase();
                        if (label !== 'başvur' && label !== 'ilana git') return;
                        let box = el.parentElement;
                        for (let i = 0; i < 6 && box; i++) {
                            const t = (box.innerText || '').trim();
                            if (t.length >= 40 && t.length <= 1200 && /202\d/.test(t)) {
                                const a = el.tagName === 'A' ? el : box.querySelector('a[href]');
                                const href = a ? (a.href || a.getAttribute('href') || '') : '';
                                const key = t.slice(0, 100);
                                if (!seen.has(key)) {
                                    seen.add(key);
                                    out.push({href, text: t});
                                }
                                break;
                            }
                            box = box.parentElement;
                        }
                    });
                }
                return out;
            }""")
            browser.close()
            return (rendered, dom_rows), "ok"
    except Exception as exc:
        return None, str(exc)


def probe_extra_public_sources():
    """SBB ve ilan.gov.tr kaynaklarina salt-okunur erisim testi yapar (mevcut havuzu degistirmez)."""
    targets = [
        ("SBB", "https://kamuilan.sbb.gov.tr/"),
        ("ILAN", "https://www.ilan.gov.tr/ilan/kategori/12/kamu-akademik-personel"),
    ]
    for tag, u in targets:
        try:
            body = http_get_text(u, timeout=15)
            has_ilan = any(k in body.lower() for k in ("ilan", "personel", "alim", "alım", "başvuru", "basvuru"))
            links = body.lower().count('href=')
            print(f"[{tag}] Erişim OK: {len(body)} byte, href={links}, ilan_kelimesi={has_ilan}", flush=True)
        except Exception as exc:
            print(f"[{tag}] Atlandı (erişim/engel): {exc}", flush=True)


def fetch_kariyer_kapisi_listings():
    """Kariyer Kapisi ana sayfasindaki aktif ilanlari (once Playwright, olmazsa HTTP) okur."""
    url = "https://kariyerkapisi.gov.tr/isealim"
    today = datetime.now(timezone.utc).date()

    dom_rows = []
    html = ""
    pw_res, pw_status = _kk_fetch_html_playwright(url)
    if pw_status == "ok" and pw_res:
        html, dom_rows = pw_res
        print(f"[KK] Playwright yüklendi: HTML={len(html)} byte, DOM satırı={len(dom_rows)}", flush=True)
    else:
        print(f"[KK] Playwright kullanılamadı ({pw_status}), düz HTTP deneniyor.", flush=True)
        try:
            html = http_get_text(url, timeout=15)
        except Exception as exc:
            print(f"[KK] Atlandı (erişim/zaman aşımı): {exc}", flush=True)
            return []

    raw_entries = []
    if dom_rows:
        for r in dom_rows:
            raw_entries.append((r.get("href") or "", r.get("text") or ""))
    elif html and "IlanDetay" in html:
        for m in re.finditer(r'href=["\']([^"\']*IlanDetay\?i=([0-9a-fA-F-]{8,})[^"\']*)["\']', html, re.I):
            rel_url = m.group(1)
            ctx = html[max(0, m.start() - 900):min(len(html), m.end() + 450)]
            ctx_txt = re.sub(r"</?(?:tr|div|p|li|td|br|h[1-6])[^>]*>", "\n", ctx, flags=re.I)
            raw_entries.append((rel_url, strip_html(ctx_txt)))
    else:
        print("[KK] Atlandı (IlanDetay veya tablo satırı bulunamadı).", flush=True)
        return []

    items = []
    seen_keys = set()
    skip_words = {"başvur", "ilana git", "pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar", "aktif ilanlar", "bitiş tarihi", "kurum/birim"}

    for rel_url, block_txt in raw_entries:
        lines = [clean_text(ln) for ln in (block_txt or "").splitlines() if clean_text(ln)]
        if not lines:
            continue

        end_iso = _parse_tr_single_date(block_txt)
        if end_iso:
            try:
                end_d = datetime.fromisoformat(end_iso).date()
                if end_d < today:
                    continue
                rem_days = max(0, (end_d - today).days)
                dl_label = f"Son gün: {end_d.strftime('%d.%m.%Y')}"
            except ValueError:
                rem_days, dl_label, end_iso = 7, "Kariyer Kapısı · Canlı Alım", ""
        else:
            rem_days, dl_label = 7, "Kariyer Kapısı · Canlı Alım"

        cand_lines = [
            ln for ln in lines
            if len(ln) >= 12
            and tr_lower(ln) not in skip_words
            and not re.fullmatch(r"\d{1,2}\s+\w+\s+20\d{2}", ln)
        ]
        if not cand_lines:
            continue
        raw_title = max(cand_lines, key=len)[:220]

        if " - " in raw_title:
            parts = raw_title.split(" - ", 1)
            inst_clean = tr_title(parts[0].strip())
            headline = tr_title(parts[1].strip())
            title = f"{inst_clean} — {headline}"
        else:
            inst_clean = extract_institution_from_title(raw_title) or (tr_title(cand_lines[0][:90]) if len(cand_lines) > 1 else "Kamu Kurumu")
            title = tr_title(raw_title)

        uid_key = ascii_fold(f"{rel_url}|{inst_clean}|{title}")[:120]
        if uid_key in seen_keys:
            continue
        seen_keys.add(uid_key)

        if rel_url:
            full_url = rel_url if rel_url.startswith("http") else ("https://kariyerkapisi.gov.tr/" + rel_url.lstrip("/"))
        else:
            full_url = url

        tl = tr_lower(title)
        is_worker = any(k in tl for k in ("işçi", "isci", "işkur", "iskur"))
        is_kpss = any(k in tl for k in ("kpss", "4/b", "sözleşmeli", "memur", "uzman yardımcısı", "müfettiş yardımcısı", "arff"))
        city = detect_city_from_title(title) or "Türkiye Geneli"

        item_id = "kk-" + hashlib.md5(uid_key.encode("utf-8")).hexdigest()[:10]
        items.append({
            "id": item_id,
            "exam": "KPSS" if is_kpss and not is_worker else "SINAVSIZ",
            "isScoreExempt": not is_kpss or is_worker,
            "sourceLabel": "Kariyer Kapısı · Canlı Alım",
            "title": title,
            "institution": inst_clean,
            "city": city,
            "district": "",
            "eduLevel": "Tüm Düzeyler",
            "scoreType": "Sürekli İşçi / İŞKUR" if is_worker else ("KPSS Puanlı / Sözleşmeli" if is_kpss else "İlan Şartlı / Canlı Alım"),
            "qualCodes": [],
            "specialConditions": ["Kariyer Kapısı üzerinden güncel alım — kesin şartlar ve başvuru için resmî ilanı kontrol ediniz."],
            "requiresDriverLicense": False,
            "requiresComputerCert": False,
            "requiresManualDocCheck": True,
            "lastCutoff": None,
            "deadlineDays": rem_days,
            "deadlineText": dl_label,
            "publishedDate": today.isoformat(),
            "applicationEndDate": end_iso,
            "isUpdated": False,
            "isNew": True,
            "isLivePublic": True,
            "officialUrl": full_url,
        })

    print(f"[KK] Tamamlandı: {len(items)} aktif Kariyer Kapısı ilanı okundu.", flush=True)
    return items


def merge_kariyer_kapisi_into_pool(rg_items, kk_items):
    """Kariyer Kapisi ilanlarini Resmî Gazete havuzuyla cift kayit olusturmadan birlestirir."""
    if not kk_items:
        return rg_items
    merged = list(rg_items)
    # Mevcut RG ogelerinin kurum/anahtar haritasi (bitis tarihi eksik olanlari tamamlamak icin)
    idx_by_key = {}
    idx_by_inst = {}
    for i, it in enumerate(merged):
        k = _kk_norm_key(it.get("institution", ""), it.get("title", ""))
        if k:
            idx_by_key[k] = i
        ik = ascii_fold(it.get("institution", "")).strip()
        if len(ik) >= 8:
            idx_by_inst.setdefault(ik, []).append(i)

    added = 0
    enriched = 0
    for kk in kk_items:
        k_key = _kk_norm_key(kk.get("institution", ""), kk.get("title", ""))
        if k_key in idx_by_key:
            tgt = merged[idx_by_key[k_key]]
            if not tgt.get("applicationEndDate") and kk.get("applicationEndDate"):
                tgt["applicationEndDate"] = kk["applicationEndDate"]
                tgt["deadlineDays"] = kk["deadlineDays"]
                tgt["deadlineText"] = kk["deadlineText"]
                enriched += 1
            continue
        # Aynı kurum + cok benzer ilk kelime eşleşmesi varsa tarih/bilgi zenginlestir
        ik = ascii_fold(kk.get("institution", "")).strip()
        matched_idx = None
        if ik in idx_by_inst:
            kk_words = set(w for w in ascii_fold(kk.get("title", "")).split() if len(w) > 3)
            for ci in idx_by_inst[ik]:
                rg_words = set(w for w in ascii_fold(merged[ci].get("title", "")).split() if len(w) > 3)
                if len(kk_words & rg_words) >= 3:
                    matched_idx = ci
                    break
        if matched_idx is not None:
            tgt = merged[matched_idx]
            if not tgt.get("applicationEndDate") and kk.get("applicationEndDate"):
                tgt["applicationEndDate"] = kk["applicationEndDate"]
                tgt["deadlineDays"] = kk["deadlineDays"]
                tgt["deadlineText"] = kk["deadlineText"]
                enriched += 1
            continue
        merged.append(kk)
        added += 1

    print(f"[KK] Birleştirme: +{added} yeni ilan, {enriched} mevcut RG ilanına bitiş tarihi eklendi.", flush=True)
    return merged


def fetch_public_announcements_and_jobs():
    announcements = []
    live_public_jobs = []
    seen_titles = set()
    complete = True
    guide_found = False
    guide_title = ""
    guide_url = ""

    # 1) ÖSYM Duyurular (tr_lower ile büyük harfli KILAVUZ/YERLEŞTİRME/SONUÇ başlıkları yakalanır)
    try:
        html_osym = http_get_text("https://osym.gov.tr/")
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
                # Başlıktan aktif tercih dönemi çıkarılmaz. Tarihler doğrulanana kadar duyuru olarak kalır.

            announcements.append({"source": tag, "title": title, "url": full_url})
            if len([a for a in announcements if a["source"].startswith("ÖSYM")]) >= 8:
                break
    except Exception as e:
        complete = False
        print(f"[ÖSYM Duyuru] hata: {e}")

    # 2) Resmî Gazete Son 7 Gün Çeşitli İlanlar (-4.htm + paralel PDF tarama + önbellek + süre limiti)
    import time
    from concurrent.futures import ThreadPoolExecutor, as_completed

    existing_live_path = os.path.join(DATA_DIR, "canli_kamu_ilanlari.json")
    scanned_cache_path = os.path.join(DATA_DIR, "rg_taranan_pdfler.json")
    existing_live = []
    try:
        with open(existing_live_path, encoding="utf-8") as f:
            data_tmp = json.load(f)
            if isinstance(data_tmp, list):
                existing_live = data_tmp
    except (OSError, ValueError):
        existing_live = []

    scanned_urls = set()
    try:
        with open(scanned_cache_path, encoding="utf-8") as f:
            sc_tmp = json.load(f)
            if isinstance(sc_tmp, list):
                scanned_urls = set(sc_tmp)
    except (OSError, ValueError):
        scanned_urls = set()

    known_urls = {it.get("officialUrl"): it for it in existing_live if it.get("officialUrl")}
    for ku in known_urls:
        scanned_urls.add(ku)

    tr_now = datetime.now(timezone(timedelta(hours=3)))
    rg_days_checked = 0
    rg_start = time.monotonic()
    RG_TIME_BUDGET = 120  # saniye — iş akışı asla zaman aşımına düşmesin

    # Önce son 7 günün indeks sayfalarını çekip taranmamış PDF adaylarını topla
    candidates = []
    for days_ago in range(0, 7):
        if time.monotonic() - rg_start > RG_TIME_BUDGET:
            break
        dt = tr_now - timedelta(days=days_ago)
        pub_iso = dt.strftime("%Y-%m-%d")
        archive_url = f"https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/{dt.year}/{dt.month:02d}/{dt.strftime('%Y%m%d')}-4.htm"
        try:
            raw_bytes = http_get_bytes(archive_url, timeout=8, retries=2)
            try:
                page_html = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                page_html = raw_bytes.decode("windows-1254", errors="replace")
            rg_days_checked += 1
        except Exception as e:
            print(f"[RG {pub_iso}] indeks atlandı: {e}", flush=True)
            continue

        links = re.findall(r"""<a[^>]+href=["']([^"']+\.pdf)["'][^>]*>(.*?)</a>""", page_html, re.I | re.S)
        for href, raw_text in links:
            full_url = urllib.parse.urljoin(archive_url, href)
            if not full_url.lower().startswith("https://"):
                continue
            if full_url in known_urls:
                prev_it = known_urls[full_url]
                if prev_it.get("title") and prev_it["title"] not in seen_titles:
                    seen_titles.add(prev_it["title"])
                    announcements.append({"source": "Resmî Gazete", "title": prev_it["title"], "url": full_url})
                continue
            if full_url in scanned_urls:
                continue
            inst_clean = clean_institution_heading(clean_text(raw_text))
            candidates.append((dt, pub_iso, full_url, inst_clean))

    candidates = candidates[:90]
    print(f"[RG] {rg_days_checked} gün okundu, {len(candidates)} yeni PDF taranacak.", flush=True)

    def _fetch_and_parse(cand):
        dt, pub_iso, full_url, inst_clean = cand
        try:
            pdf_bytes = http_get_bytes(full_url, timeout=6, retries=1)
            pdf_text = extract_rg_pdf_summary(pdf_bytes)
            return cand, pdf_text, True
        except Exception:
            return cand, "", False

    newly_scanned = []
    if candidates:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = [pool.submit(_fetch_and_parse, c) for c in candidates]
            for fut in as_completed(futs):
                if time.monotonic() - rg_start > RG_TIME_BUDGET:
                    break
                cand, pdf_text, ok = fut.result()
                dt, pub_iso, full_url, inst_clean = cand
                if ok:
                    newly_scanned.append(full_url)
                if not ok or not is_recruitment_pdf(inst_clean, pdf_text):
                    continue

                title = build_rg_headline(inst_clean, pdf_text)
                if title in seen_titles:
                    continue
                seen_titles.add(title)

                low_all = tr_lower(title + " " + pdf_text)
                is_worker = any(k in low_all for k in ("sürekli işçi", "işçi alım", "kamu işçisi", "işçi alınacak"))
                is_kpss = ("kpss" in low_all) and not is_worker
                is_ekpss = "ekpss" in low_all
                is_iskur = ("işkur" in low_all) or ("iskur" in low_all) or ("esube.iskur" in low_all)
                exam_tag = "EKPSS" if is_ekpss else ("KPSS" if is_kpss else "SINAVSIZ")

                dl_label, dl_end_iso = parse_tr_date_range(pdf_text)
                if not dl_label:
                    dl_label = f"Resmî Gazete ({dt.strftime('%d.%m.%Y')})"

                if dl_end_iso:
                    try:
                        if datetime.fromisoformat(dl_end_iso).date() < tr_now.date():
                            continue
                    except ValueError:
                        pass

                rem_days = 7
                if dl_end_iso:
                    try:
                        rem_days = max(0, (datetime.fromisoformat(dl_end_iso).date() - tr_now.date()).days)
                    except ValueError:
                        rem_days = 7

                conds = [f"Resmî Gazete ({dt.strftime('%d.%m.%Y')}) tarihli canlı kamu alım ilanı"]
                if is_iskur:
                    conds.append("Başvurular İŞKUR e-Şube (esube.iskur.gov.tr) üzerinden alınmaktadır")
                if dl_label and "Resmî Gazete" not in dl_label:
                    conds.append(f"Başvuru tarihleri: {dl_label}")

                city = detect_city_from_title(inst_clean + " " + title)
                job_id = "rg-" + hashlib.md5((full_url + title).encode("utf-8")).hexdigest()[:10]
                item = {
                    "id": job_id,
                    "exam": exam_tag,
                    "isScoreExempt": not is_kpss and not is_ekpss,
                    "sourceLabel": "Resmî Gazete · İŞKUR" if is_iskur else "Resmî Gazete · Canlı Alım",
                    "title": title,
                    "institution": inst_clean,
                    "city": city,
                    "district": "",
                    "eduLevel": "Tüm Düzeyler",
                    "scoreType": "Sürekli İşçi / İŞKUR" if is_worker else ("KPSS Puanlı / Sözleşmeli" if is_kpss else "İlan Şartlı / Canlı Alım"),
                    "qualCodes": [],
                    "specialConditions": conds,
                    "requiresDriverLicense": False,
                    "requiresComputerCert": False,
                    "requiresManualDocCheck": True,
                    "lastCutoff": None,
                    "deadlineDays": rem_days,
                    "deadlineText": dl_label,
                    "publishedDate": pub_iso,
                    "applicationEndDate": dl_end_iso,
                    "isUpdated": False,
                    "isNew": True,
                    "isLivePublic": True,
                    "officialUrl": full_url,
                }
                live_public_jobs.append(item)
                announcements.append({"source": "Resmî Gazete", "title": title, "url": full_url})

    if newly_scanned:
        scanned_urls.update(newly_scanned)
        # Son 600 taranmış URL'yi sakla (hafif kalsın)
        cache_list = sorted(scanned_urls)[-600:]
        try:
            with open(scanned_cache_path, "w", encoding="utf-8") as f:
                json.dump(cache_list, f, ensure_ascii=False, separators=(",", ":"))
        except OSError:
            pass

    if rg_days_checked == 0:
        complete = False
    live_public_jobs = merge_live_public_pool(live_public_jobs, existing_live, max_days=14, max_items=120)
    try:
        kk_items = fetch_kariyer_kapisi_listings()
        try:
            probe_extra_public_sources()
        except Exception as _pe:
            print(f'[PROBE] Atlandı: {_pe}', flush=True)
        if kk_items:
            live_public_jobs = merge_kariyer_kapisi_into_pool(live_public_jobs, kk_items)
            live_public_jobs = live_public_jobs[:120]
    except Exception as exc:
        print(f"[KK] Güvenli atlama: {exc}", flush=True)
    print(f"[RG] Bitti ({time.monotonic() - rg_start:.1f}s): {len(live_public_jobs)} aktif canlı ilan.", flush=True)

    today_iso = datetime.now(timezone.utc).date().isoformat()
    for it in live_public_jobs:
        it["fetched_at"] = today_iso

    return {
        "_complete": complete,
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

    complete = pub_ann.pop("_complete", False)
    now = datetime.now(timezone.utc).isoformat()
    def read_existing(name, default):
        try:
            with open(os.path.join(DATA_DIR, name), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return default
    def atomic_write(name, value):
        path = os.path.join(DATA_DIR, name)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(path + ".tmp", path)
    old_ann = read_existing("kamu_duyurulari.json", {})
    if live_pub_jobs:
        atomic_write("canli_kamu_ilanlari.json", live_pub_jobs)
    if complete and pub_ann.get("announcements"):
        pub_ann["last_success_at"] = now
        atomic_write("kamu_duyurulari.json", pub_ann)
    else:
        old_ann["last_attempt_at"] = now
        old_ann["stale"] = True
        if live_pub_jobs:
            old_ann["live_job_count"] = len(live_pub_jobs)
        atomic_write("kamu_duyurulari.json", old_ann)
        print("Bazı kaynaklar eksik veya zaman aşımına uğradı; canlı Resmî Gazete ilanları ayrıca korundu/güncellendi.")
    status_data["last_attempt_at"] = now
    status_data["public_update_complete"] = complete and bool(pub_ann.get("announcements"))
    atomic_write("kaynak_durumu.json", status_data)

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
    if all_jobs and clean_jobs:
        atomic_write("ozel_ilanlar.json", clean_jobs)
    else:
        print("Yeni özel ilan alınamadı; önceki dosya korundu.")

    print(
        f"Tamamlandı: {len(status_data['sources'])} kamu kaynağı, "
        f"{len(live_pub_jobs)} canlı kamu/işçi ilanı, "
        f"{len(clean_jobs)} tekil canlı özel ilan (7 günlük taze havuz) yazıldı."
    )


if __name__ == "__main__":
    main()
