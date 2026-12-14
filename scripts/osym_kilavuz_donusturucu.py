#!/usr/bin/env python3
"""
ÖSYM EKPSS & KPSS Tercih Kılavuzu PDF -> Uygulama JSON Dönüştürücüsü
Kullanım:
  python3 osym_kilavuz_donusturucu.py <girdi_kilavuz.pdf> [cikti_kadrolar.json]
"""

import json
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
            # Türkçe İ/I uyumlu basit baş harf büyütme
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


def convert_pdf(pdf_path: str, out_json: str):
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

                    title_parts = [role_title]
                    if employment and employment.lower() not in role_title.lower():
                        title_parts.append(employment)
                    if svc_full:
                        title_parts.append(svc_full)

                    full_title = f"{role_title}"
                    if svc_full:
                        full_title += f" ({svc_full})"
                    elif employment:
                        full_title += f" ({employment})"

                    loc = f"{city} / {district}" if district and district.lower() != "merkez" else city

                    requires_driver = "6514" in qual_codes or "6506" in qual_codes
                    requires_comp = "6225" in qual_codes
                    special_notes = [f"ÖSYM Kodu: {osym_code}", f"Kontenjan: {quota} kişi"]
                    if employment:
                        special_notes.append(f"İstihdam: {employment}")
                    if any(c.startswith("7") for c in qual_codes):
                        special_notes.append("7xxx özel şart kodlarını kılavuzdan kontrol ediniz")

                    records.append({
                        "id": f"osym-{osym_code}",
                        "exam": exam,
                        "isScoreExempt": exam == "EKPSS" and edu == "Kura",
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
                        "requiresManualDocCheck": any(c.startswith("7") for c in qual_codes),
                        "lastCutoff": None,
                        "deadlineDays": 10,
                        "isUpdated": False,
                        "isNew": True,
                        "officialUrl": "https://ais.osym.gov.tr/",
                    })

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"Toplam {len(records)} ÖSYM kadrosu dönüştürüldü -> {out_json}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Kullanım: python3 osym_kilavuz_donusturucu.py <kilavuz.pdf> [cikti.json]")
        sys.exit(1)
    pdf_in = sys.argv[1]
    json_out = sys.argv[2] if len(sys.argv) >= 3 else "osym_kadrolar.json"
    convert_pdf(pdf_in, json_out)
