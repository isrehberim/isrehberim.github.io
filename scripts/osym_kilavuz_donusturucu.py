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
    t = (first_page_text or "").upper()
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
    else:
        edu = "Lisans"
        score_type = "EKPSSP3" if exam == "EKPSS" else "P3"
    return exam, edu, score_type


def load_exact_cutoff_map(prev_json_path: str) -> dict:
    if not prev_json_path or not os.path.exists(prev_json_path):
        return {}
    try:
        with open(prev_json_path, "r", encoding="utf-8") as f:
            prev_items = json.load(f)
    except Exception:
        return {}
    cutoff_map = {}
    for item in prev_items:
        lc = item.get("lastCutoff")
        if not isinstance(lc, (int, float)) or lc <= 0:
            continue
        key = (
            norm_key(item.get("exam", "")),
            norm_key(item.get("eduLevel", "")),
            norm_key(item.get("institution", "")),
            norm_key(item.get("title", "")),
            norm_key(item.get("city", "")),
        )
        # Birebir eşleşmede en güncel/düşük tabanı sakla
        if key not in cutoff_map or lc < cutoff_map[key]:
            cutoff_map[key] = float(lc)
    return cutoff_map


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
                    if not osym_code.isdigit() or len(osym_code) < 6:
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
                    exact_key = (
                        norm_key(exam),
                        norm_key(edu),
                        norm_key(institution),
                        norm_key(full_title),
                        norm_key(city),
                    )
                    last_cutoff = None if is_kura else exact_cutoffs.get(exact_key)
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
                        "isNewOpening": (not is_kura and last_cutoff is None),
                        "deadlineDays": 10,
                        "isUpdated": False,
                        "isNew": True,
                        "officialUrl": "https://ais.osym.gov.tr/",
                    })

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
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
