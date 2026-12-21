/* Pure, conservative decision helpers. User declarations never constitute official verification. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.IRQuality = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const types = {
    EKPSS: { 'Kura': 'Kura', 'Ortaöğretim': 'EKPSSP1', 'Ön Lisans': 'EKPSSP2', 'Lisans': 'EKPSSP3' },
    KPSS: { 'Ortaöğretim': 'P94', 'Ön Lisans': 'P93', 'Lisans': 'P3' }
  };
  const codes = v => String(v || '').split(/[,;\s]+/).filter(Boolean);
  const normalizeType = v => String(v || '').replace(/^KPSS\s*/i, '').trim();
  function score(v) {
    if (v === '' || v == null) return null;
    const text = String(v).trim().replace(',', '.');
    if (!/^\d+(?:\.\d{1,2})?$/.test(text)) return null;
    const n = Number(text);
    return Number.isFinite(n) && n > 0 && n <= 100 ? n : null;
  }
  function profileScore(p, exam, edu) {
    const expected = types[exam] && types[exam][edu];
    const prefix = exam === 'KPSS' ? 'kpss' : 'ekpss';
    if (!expected || expected === 'Kura' || normalizeType(p[prefix + 'Type']) !== expected) return null;
    return score(p[prefix + 'Score']);
  }
  function jobSignature(j) {
    return JSON.stringify([j.exam,j.eduLevel,normalizeType(j.scoreType),j.title,j.institution,
      j.city,j.district || '',[...new Set((j.qualCodes || []).map(String))].sort(),
      [...(j.specialConditions || [])].sort()]);
  }
  function officialUrl(value) {
    try {
      const u = new URL(value);
      return u.protocol === 'https:' && /(^|\.)osym\.gov\.tr$/i.test(u.hostname) && !u.username && !u.password;
    } catch (_) { return false; }
  }
  function cutoff(job) {
    const c = job.cutoffEvidence;
    if (!c || c.verified !== true || !officialUrl(c.source) || !c.period || !/^\d{9}$/.test(c.sourceJobCode || '') || c.targetJobId !== job.id ||
        c.exam !== job.exam || c.eduLevel !== job.eduLevel || normalizeType(c.scoreType) !== normalizeType(job.scoreType)) return null;
    if (c.matchMethod === 'official-comparable' || c.matchMethod === 'same-period-code') {
      if (!officialUrl(c.guideSource) || c.targetSignature !== jobSignature(job) ||
          !/^\d{1,3},\d{5}$/.test(c.rawScore || '') ||
          Math.round(Number(c.rawScore.replace(',','.')) * 100) / 100 !== c.score) return null;
      if (c.matchMethod === 'same-period-code' && job.id !== 'osym-' + c.sourceJobCode) return null;
    } else if (c.matchMethod !== 'reviewed') return null;
    return score(c.score);
  }
  function eligibility(j, p) {
    const no = reason => ({status:'ineligible', label:'Uygun Değil', reason});
    const check = reason => ({status:'check', label:'Kontrol Gerekli', reason});
    const yes = () => ({status:'eligible', label:'Beyanla Uyumlu', reason:'Girilen bilgiler temel koşullarla uyumlu. Resmî kılavuzu ayrıca kontrol edin.'});
    if (Array.isArray(j.qualCodes) && j.qualCodes.map(String).includes('6551') && p.hasSecurityCard !== true)
      return {...no('Özel güvenlik kimlik kartı (6551) gerekiyor. Profilinizde kartınızın olduğu belirtilmediği için bu kadro otomatik listeye alınmaz.'), hardBlock:true};
    if (j.isLivePublic || j.exam === 'SINAVSIZ' || !Array.isArray(j.qualCodes) || !j.qualCodes.length) return check('İlanın tüm şartlarını resmî kaynaktan kontrol edin.');
    if (!types[j.exam] || !types[j.exam][j.eduLevel]) return check('Sınav ve öğrenim düzeyi doğrulanmalı.');
    if (p.eduLevel !== j.eduLevel) return no('Sınavın öğrenim düzeyi kadroyla eşleşmiyor.');
    const expected = types[j.exam][j.eduLevel];
    if (normalizeType(j.scoreType) !== expected || normalizeType(p[j.exam === 'KPSS' ? 'kpssType' : 'ekpssType']) !== expected)
      return check('Puan türünü ve öğrenim düzeyini doğrulayın.');
    const own = new Set(codes(p.qualCodes));
    const required = [...new Set(j.qualCodes.map(String))];
    const degrees = required.filter(c => /^[1-4]\d{3}$/.test(c) && !['1101','1103','1000'].includes(c));
    if (degrees.length && !degrees.some(c => own.has(c))) return no('Mezuniyet nitelik kodu eşleşmiyor.');
    if (!degrees.length) return check('Mezuniyet koşulunu kılavuzdan doğrulayın.');
    const gender = j.genderCondition || (required.includes('1101') ? 'Erkek' : required.includes('1103') ? 'Kadın' : '');
    if (gender && (!p.genderPref || p.genderPref === 'ALL')) return check('Cinsiyet koşulunu ilandan doğrulayın.');
    if (gender && gender !== p.genderPref) return no('Cinsiyet koşulu eşleşmiyor.');
    const special = required.filter(c => !degrees.includes(c) && !['999','1000','1101','1103'].includes(c));
    const pending = [];
    const metadata = /^(ÖSYM Kodu|Kontenjan|SBB Kayıt No|İstihdam|Teşkilat|Derece|Hizmet Sınıfı|Birim):|^\d+-EKPSS Yerleştirme:/i;
    if (Array.isArray(j.specialConditions) && j.specialConditions.some(s => typeof s !== 'string' || !metadata.test(s))) pending.push('ilanın ek koşulları');
    for (const c of special) {
      let ok = false;
      if (c === '6225') ok = p.hasComputerCert === true;
      else if (c === '6506') ok = p.hasDriverLicense === true;
      else if (c === '6551') ok = p.hasSecurityCard === true;
      else if (c === '7257') ok = p.canTravelField === true;
      else if (c === '7300' || c === '7248') ok = p.canWorkShift === true;
      else if (c === '7205') ok = p.hasLawLicense === true;
      else if (c === '7247') ok = p.reportWorkClear === true;
      else if (c === '6251' || c === '6297') ok = codes(p.confirmedSpecialCodes).includes(c);
      else ok = false;
      if (!ok) pending.push(c);
    }
    if (j.requiresManualDocCheck) pending.push('ilanın ek koşulları');
    if (j.requiresMilitaryCheck && p.militaryStatus !== 'ok') pending.push('askerlik');
    if (j.requiresShiftWork && !p.canWorkShift) pending.push('vardiya');
    if (j.requiresFieldTravel && !p.canTravelField) pending.push('arazi / seyahat');
    if ((required.includes('7247') || j.requiresWorkReport) && p.reportWorkClear !== true) pending.push('çalışma koşulları');
    if (pending.length) return check('Resmî ilandan doğrulayın · ' + [...new Set(pending)].join(', '));
    return yes();
  }
  function validImport(rows) {
    if (!Array.isArray(rows) || !rows.length) return 'Liste boş veya dizi değil.';
    const ids = new Set();
    for (let i=0; i<rows.length; i++) {
      const r=rows[i], fail = msg => `${i+1}. kayıt · ${msg}`;
      if (!r || typeof r !== 'object' || Array.isArray(r)) return fail('Geçersiz kayıt.');
      if (!/^osym-\d{9}$/.test(r.id || '') || ids.has(r.id)) return fail('Kimlik geçersiz veya yinelenmiş.');
      ids.add(r.id);
      if (!types[r.exam] || !types[r.exam][r.eduLevel] || normalizeType(r.scoreType) !== types[r.exam][r.eduLevel]) return fail('Sınav, düzey veya puan türü geçersiz.');
      if (['title','institution','city'].some(k => typeof r[k] !== 'string' || !r[k].trim())) return fail('Kurum, unvan ve il gerekli.');
      if (!Array.isArray(r.qualCodes) || !r.qualCodes.length || r.qualCodes.some(c => !/^\d{3,4}$/.test(String(c)))) return fail('Nitelik kodları geçersiz.');
      if (r.specialConditions != null && (!Array.isArray(r.specialConditions) || r.specialConditions.some(c => typeof c !== 'string'))) return fail('Özel koşullar geçersiz.');
      if (r.cutoffEvidence != null && (typeof r.cutoffEvidence !== 'object' || Array.isArray(r.cutoffEvidence))) return fail('Taban kaynağı geçersiz.');
      if (r.officialUrl && !/^https:\/\//i.test(r.officialUrl)) return fail('Bağlantı HTTPS olmalı.');
      if (r.lastCutoff != null && score(r.lastCutoff) === null) return fail('Taban puanı geçersiz.');
    }
    return '';
  }
  return {types, codes, normalizeType, score, profileScore, jobSignature, officialUrl, cutoff, eligibility, validImport};
});
