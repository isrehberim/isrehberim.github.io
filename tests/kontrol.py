#!/usr/bin/env python3
"""İşRehberim — hafif otomatik kalite, sözdizimi, veri ve uygunluk kontrolü."""
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ERRORS = []


def check(cond, msg):
    if cond:
        print(f"[OK] {msg}")
    else:
        print(f"[HATA] {msg}")
        ERRORS.append(msg)


def check_html_and_scripts():
    index_path = os.path.join(ROOT, "index.html")
    check(os.path.exists(index_path), "index.html mevcut")
    with open(index_path, encoding="utf-8") as f:
        html = f.read()

    scripts = re.findall(
        r"<script(?![^>]*\bsrc=)(?![^>]*type=['\"]application/ld\+json['\"])[^>]*>([\s\S]*?)</script>",
        html,
        re.I,
    )
    check(len(scripts) >= 1, f"index.html içinde {len(scripts)} satır içi JS bloğu bulundu")
    for i, js in enumerate(scripts):
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(js)
            tmp_path = tf.name
        try:
            res = subprocess.run(["node", "--check", tmp_path], capture_output=True, text=True)
            check(res.returncode == 0, f"Satır içi script #{i} sözdizimi geçerli" + (f": {res.stderr.strip()}" if res.returncode != 0 else ""))
        finally:
            os.unlink(tmp_path)

    ids = [x for x in re.findall(r'\bid="([^"]+)"', html) if "${" not in x]
    dups = [k for k, v in Counter(ids).items() if v > 1]
    check(not dups, f"Tekrarlayan statik HTML ID yok ({len(set(ids))} benzersiz ID)" + (f" -> {dups}" if dups else ""))
    check("SCORE_IDS" in html and "MAX_SCORE = 100" in html, "0-100 puan otomatik düzeltme kuralı aktif")
    check("function guvenliUrl(" in html, "guvenliUrl() https filtresi mevcut")
    check("Madde 3.9" in html and "en az 2 dönem" not in html, "6225 SSS metni KPSS-2026/2 Madde 3.9 ile güncel")


def check_sw():
    sw_path = os.path.join(ROOT, "sw.js")
    check(os.path.exists(sw_path), "sw.js mevcut")
    res = subprocess.run(["node", "--check", sw_path], capture_output=True, text=True)
    check(res.returncode == 0, "sw.js sözdizimi geçerli" + (f": {res.stderr.strip()}" if res.returncode != 0 else ""))


def check_osym_data():
    data_path = os.path.join(ROOT, "data", "osym_kadrolar.json")
    check(os.path.exists(data_path), "data/osym_kadrolar.json mevcut")
    with open(data_path, encoding="utf-8") as f:
        rows = json.load(f)

    check(isinstance(rows, list) and len(rows) > 0, f"osym_kadrolar.json geçerli liste ({len(rows)} kadro)")

    ids = [r.get("id") for r in rows]
    dup_ids = [k for k, v in Counter(ids).items() if v > 1]
    check(not dup_ids, "Tekrarlayan kadro ID yok" + (f" -> {dup_ids[:5]}" if dup_ids else ""))

    bad_codes = [str(r.get("id")) for r in rows if not re.fullmatch(r"\d{9}", str(r.get("id", "")).replace("osym-", ""))]
    check(not bad_codes, "Tüm kadro kodları 9 haneli" + (f" -> {bad_codes[:5]}" if bad_codes else ""))

    bad_scores = []
    bad_null_type = []
    for r in rows:
        sc = r.get("lastCutoff")
        mt = r.get("cutoffMatchType")
        if mt in ("kura", "unfilled", "new") and sc is not None:
            bad_null_type.append((r.get("id"), mt, sc))
        if sc is not None:
            if not isinstance(sc, (int, float)) or not (0 < sc <= 100):
                bad_scores.append((r.get("id"), sc))

    check(not bad_scores, "Tüm lastCutoff puanları 0-100 aralığında" + (f" -> {bad_scores[:5]}" if bad_scores else ""))
    check(not bad_null_type, "Kura / Boş Kontenjan / Yeni kadrolarda yanlış puan yok" + (f" -> {bad_null_type[:5]}" if bad_null_type else ""))


def check_eligibility_general_codes():
    """Genel mezuniyet kodu (1001/2001/3001/4001) boş veya 4531 iken herkese açık kadrolar elenmemeli."""
    index_path = os.path.join(ROOT, "index.html")
    data_path = os.path.join(ROOT, "data", "osym_kadrolar.json")
    with open(index_path, encoding="utf-8") as f:
        html = f.read()

    m_split = re.search(r"function trLower\([\s\S]*?\n    \}", html)
    m_codes = re.search(r"function splitQualCodes\([\s\S]*?\n    \}", html)
    m_elig = re.search(r"function computeEligibility\([\s\S]*?\n    \}", html)
    check(bool(m_elig and m_codes and m_split), "computeEligibility / splitQualCodes / trLower bulundu")
    if not (m_elig and m_codes and m_split):
        return

    node_test = f"""
const fs = require('fs');
const rows = JSON.parse(fs.readFileSync({json.dumps(data_path)}, 'utf8'));
{m_split.group(0)}
{m_codes.group(0)}
{m_elig.group(0)}

const checks = [
  {{ edu: 'Kura', code: '1001', qual: '' }},
  {{ edu: 'Ortaöğretim', code: '2001', qual: '' }},
  {{ edu: 'Ön Lisans', code: '3001', qual: '' }},
  {{ edu: 'Lisans', code: '4001', qual: '4531' }},
];
let bad = [];
for (const c of checks) {{
  const matches = rows.filter(r => r.eduLevel === c.edu && (r.qualCodes || []).includes(c.code));
  for (const job of matches) {{
    const res = computeEligibility(job, {{ eduLevel: c.edu, qualCodes: c.qual }});
    if (res.status === 'ineligible' && /eşleşmiyor/.test(res.reason || '')) {{
      bad.push({{ id: job.id, edu: c.edu, reason: res.reason }});
    }}
  }}
}}
if (bad.length > 0) {{
  console.error('ELENEN GENEL KADRO:', bad.length, bad.slice(0, 5));
  process.exit(1);
}}
console.log('GENEL_KOD_TEST_OK');
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
        tf.write(node_test)
        tmp_path = tf.name
    try:
        res = subprocess.run(["node", tmp_path], capture_output=True, text=True)
        check(res.returncode == 0 and "GENEL_KOD_TEST_OK" in res.stdout, "Genel kod (1001/2001/3001/4001) uygunluk testi geçti" + (f": {res.stderr.strip()}" if res.returncode != 0 else ""))
    finally:
        os.unlink(tmp_path)


def check_sitemap():
    sm_path = os.path.join(ROOT, "sitemap.xml")
    check(os.path.exists(sm_path), "sitemap.xml mevcut")
    try:
        ET.parse(sm_path)
        check(True, "sitemap.xml geçerli XML")
    except ET.ParseError as exc:
        check(False, f"sitemap.xml XML hatası: {exc}")


if __name__ == "__main__":
    check_html_and_scripts()
    check_sw()
    check_osym_data()
    check_eligibility_general_codes()
    check_sitemap()
    if ERRORS:
        print(f"\nToplam {len(ERRORS)} hata bulundu.")
        sys.exit(1)
    print("\nTüm kontroller başarıyla geçti.")
