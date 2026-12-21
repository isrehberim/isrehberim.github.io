#!/usr/bin/env python3
"""
ÖSYM EKPSS & KPSS Tercih Kılavuzu PDF -> Uygulama JSON Dönüştürücüsü
Kullanım:
  python3 osym_kilavuz_donusturucu.py <girdi_kilavuz.pdf> [cikti_kadrolar.json] [--onceki-taban data/osym_kadrolar.json]
"""

import argparse
import json
import os
import re
import sys
from urllib.parse import urlsplit
import pdfplumber

SERVICE_CLASS_MAP = {
    "TH": "Teknik Hizmetler",
    "GİH": "Genel İdare Hizmetleri",
    "SH": "Sağlık Hizmetleri",
    "AH": "Avukatlık Hizmetleri",
    "YH": "Yardımcı Hizmetler",
    "YİH": "Yardımcı Hizmetler",
    "EÖH": "Eğitim ve Öğretim Hizmetleri",
    "DH": "Din Hizmetleri",
    "EMH": "Emniyet Hizmetleri",
}

ABBREV_MAP = [
    (r"\bÜNİ\.", "ÜNİVERSİTESİ"),
    (r"\bGN\.\s*MD\.", "GENEL MÜDÜRLÜĞÜ"),
    (r"\bBAK\.", "BAKANLIĞI"),
    (r"\bBŞK\.", "BAŞKANLIĞI"),
    (r"\bİL\s+ÖZ\.\s*İD\.", "İL ÖZEL İDARESİ"),
]


def tr_lower(text: str) -> str:
    return (text or "").replace("I", "ı").replace("İ", "i").lower().strip()


def norm_key(text: str) -> str:
    return re.sub(r"\s+", " ", tr_lower(text))


def tr_title(text: str) -> str:
    if not text:
        return ""
    s = re.sub(r"\s+", " ", text).strip()
    for pat, repl in ABBREV_MAP:
        s = re.sub(pat, repl, s, flags=re.IGNORECASE)
    words = s.split(" ")
    out = []
    for w in words:
        if w in {"VE", "İLE", "VEYA"}:
            out.append(w.lower())
        elif w.startswith("(") and w.endswith(")"):
            out.append(w)
        else:
            first = w[0].upper() if w else ""
            rest = w[1:].replace("I", "ı").replace("İ", "i").lower() if len(w) > 1 else ""
            out.append(first + rest)
    return " ".join(out)


def detect_meta(first_page_text: str):
    t = (first_page_text or "").replace("i", "İ").replace("ı", "I").upper()
    if "KPSS" not in t:
        raise ValueError("Sınav türü ilk sayfadan doğrulanamadı.")
    exam = "EKPSS" if "EKPSS" in t else "KPSS"
    if "ORTAÖĞRETİM" in t:
        edu = "Ortaöğretim"
        score_type = "EKPSSP1" if exam == "EKPSS" else "P94"
    elif "ÖN LİSANS" in t or "ÖNLİSANS" in t:
        edu = "Ön Lisans"
        score_type = "EKPSSP2" if exam == "EKPSS" else "P93"
    elif "İLKOKUL" in t or "ORTAOKUL" in t or "KURA" in t:
        edu = "Kura"
        score_type = "Sınavsız · Noter Kurası"
    elif "LİSANS" in t or "LISANS" in t:
        edu = "Lisans"
        score_type = "EKPSSP3" if exam == "EKPSS" else "P3"
    else:
        raise ValueError("Öğrenim düzeyi ilk sayfadan doğrulanamadı.")
    return exam, edu, score_type


def load_exact_cutoff_map(prev_json_path: str) -> dict:
    """Only explicitly reviewed, source-backed evidence may be carried forward."""
    if not prev_json_path or not os.path.exists(prev_json_path):
        return {}
    try:
        with open(prev_json_path, encoding="utf-8") as f:
            rows = json.load(f)
    except (OSError, ValueError):
        return {}
    result = {}
    for item in rows if isinstance(rows, list) else []:
        if not isinstance(item, dict):
            continue
        evidence = item.get("cutoffEvidence") or {}
        if not isinstance(evidence, dict):
            continue
        try:
            source = urlsplit(evidence.get("source", ""))
            value = float(evidence.get("score", 0))
        except (TypeError, ValueError):
            continue
        if not (evidence.get("verified") is True and evidence.get("matchMethod") == "reviewed"
                and source.scheme == "https" and (source.hostname == "osym.gov.tr" or (source.hostname or "").endswith(".osym.gov.tr"))
                and 0 < value <= 100 and evidence.get("period") and re.fullmatch(r"\d{9}", str(evidence.get("sourceJobCode", "")))
                and evidence.get("targetJobId") == item.get("id")):
            continue
        result[item["id"]] = evidence
    return result

def convert_pdf(pdf_path: str, out_json: str, prev_json_path: str = ""):
    exact_cutoffs = load_exact_cutoff_map(prev_json_path)
    matched_count = 0
    new_opening_count = 0
    records = []

    with pdfplumber.open(pdf_path) as pdf:
        first_text = pdf.pages[0].extract_text() if pdf.pages else ""
        exam, edu, score_type = detect_meta(first_text)

        for page in pdf.pages:
            tables = page.extract_tables() or []
            for table in tables:
                for row in table:
                    if not row or not row[0]:
                        continue
                    osym_code = re.sub(r"\s+", "", str(row[0]))
                    if not osym_code.isdigit() or len(osym_code) != 9:
                        continue

                    institution = tr_title(row[2] if len(row) > 2 else "")
                    employment = tr_title(row[3] if len(row) > 3 else "")
                    role_title = tr_title(row[4] if len(row) > 4 else "")
                    city = tr_title(row[5] if len(row) > 5 else "")
                    district = tr_title(row[6] if len(row) > 6 else "")
                    svc_raw = (row[8] or "").strip() if len(row) > 8 else ""
                    svc_full = SERVICE_CLASS_MAP.get(svc_raw, svc_raw)
                    quota = (row[10] or "1").strip() if len(row) > 10 else "1"

                    qual_codes = []
                    for cell in row[11:]:
                        if cell:
                            for token in re.findall(r"\d{4}", str(cell)):
                                if token not in qual_codes:
                                    qual_codes.append(token)

                    full_title = f"{role_title}"
                    if svc_full:
                        full_title += f" ({svc_full})"
                    elif employment:
                        full_title += f" ({employment})"

                    loc = f"{city} / {district}" if district and district.lower() != "merkez" else city

                    requires_driver = any(c in qual_codes for c in ("6506", "6510", "6514", "6516"))
                    requires_comp = "6225" in qual_codes
                    special_notes = [f"ÖSYM Kodu: {osym_code}", f"Kontenjan: {quota} kişi"]
                    if employment:
                        special_notes.append(f"İstihdam: {employment}")
                    if any(c.startswith("7") for c in qual_codes):
                        special_notes.append("7xxx özel şart kodlarını kılavuzdan kontrol ediniz")

                    is_kura = exam == "EKPSS" and edu == "Kura"
                    evidence = exact_cutoffs.get(f"osym-{osym_code}")
                    # Reused code alone is insufficient. Check all current dimensions.
                    if evidence and (evidence.get("exam") != exam or evidence.get("eduLevel") != edu
                            or evidence.get("scoreType") != score_type
                            or evidence.get("institution") != institution
                            or evidence.get("title") != full_title or evidence.get("city") != city
                            or evidence.get("district") != loc
                            or sorted(evidence.get("qualCodes", [])) != sorted(qual_codes)):
                        evidence = None
                    last_cutoff = None if is_kura or not evidence else evidence.get("score")
                    if not is_kura:
                        if last_cutoff is not None:
                            matched_count += 1
                        else:
                            new_opening_count += 1

                    records.append({
                        "id": f"osym-{osym_code}",
                        "exam": exam,
                        "isScoreExempt": is_kura,
                        "sourceLabel": f"ÖSYM {exam} Kılavuzu (PDF)",
                        "title": full_title,
                        "institution": institution,
                        "city": city,
                        "district": loc,
                        "eduLevel": edu,
                        "scoreType": score_type,
                        "qualCodes": qual_codes,
                        "specialConditions": special_notes,
                        "requiresDriverLicense": requires_driver,
                        "requiresComputerCert": requires_comp,
                        "requiresManualDocCheck": False,
                        "lastCutoff": last_cutoff,
                        "cutoffEvidence": evidence if last_cutoff is not None else None,
                        "isNewOpening": False,
                        "deadlineDays": 10,
                        "isUpdated": False,
                        "isNew": True,
                        "officialUrl": "https://ais.osym.gov.tr/",
                    })

    if not records or len({r["id"] for r in records}) != len(records) or any(not r["qualCodes"] or not r["institution"] or not r["title"] or not r["city"] for r in records):
        raise ValueError("Dönüşüm eksik veya yinelenen kayıt içeriyor. Önceki dosya korundu.")
    with open(out_json + ".tmp", "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    os.replace(out_json + ".tmp", out_json)
    print(
        f"Toplam {len(records)} ÖSYM kadrosu dönüştürüldü -> {out_json} "
        f"(Birebir önceki taban aktarılan: {matched_count}, Yeni açılan/tabansız: {new_opening_count})"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ÖSYM Tercih Kılavuzu PDF -> JSON Dönüştürücü")
    parser.add_argument("pdf_in", help="Girdi ÖSYM PDF kılavuz dosyası")
    parser.add_argument("json_out", nargs="?", default="osym_kadrolar.json", help="Çıktı JSON dosyası")
    parser.add_argument("--onceki-taban", dest="prev_json", default="", help="Önceki dönem osym_kadrolar.json (birebir eşleşenlere gerçek taban aktarılır)")
    args = parser.parse_args()
    convert_pdf(args.pdf_in, args.json_out, args.prev_json)
