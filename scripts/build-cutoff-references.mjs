// Rebuild comparable historical references from official ÖSYM PDFs.
// Usage: npm install --no-save --ignore-scripts pdfjs-dist@4.10.38
// node scripts/build-cutoff-references.mjs [--cache-dir PATH] [--check]
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import quality from '../quality.js';
const {jobSignature,normalizeType}=quality;
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const pdf=await import(process.env.PDFJS_MODULE || 'pdfjs-dist/legacy/build/pdf.mjs');
const args=process.argv.slice(2), cacheIndex=args.indexOf('--cache-dir');
const cacheDir=cacheIndex<0?null:path.resolve(args[cacheIndex+1]);
const check=args.includes('--check');
const norm=v=>String(v||'').toLocaleUpperCase('tr-TR').replace(/İ/g,'I').replace(/ı/g,'I')
  .normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^A-Z0-9]+/g,' ').trim().replace(/\s+/g,' ');
const contains=(text,part)=>!!norm(part)&&(' '+norm(text)+' ').includes(' '+norm(part)+' ');
const baseTitle=t=>String(t||'').replace(/\s*\((?:Yardımcı Hizmetler|Genel İdare Hizmetleri|Teknik Hizmetler|Sağlık Hizmetleri|Eğitim ve Öğretim Hizmetleri|Avukatlık Hizmetleri|Din Hizmetleri|Emniyet Hizmetleri)\)\s*$/i,'');
const codeSet=a=>[...new Set((a||[]).map(String))].sort().join(',');
const employment=j=>(j.specialConditions||[]).find(s=>s.startsWith('İstihdam:'))?.slice(9).trim()||'';
const anchors=a=>a.filter(x=>/^\d{9}$/.test(x.str.trim())&&x.transform[4]<90);
async function readPdf(url,name) {
  const u=new URL(url);
  if(u.protocol!=='https:'||!/(^|\.)osym\.gov\.tr$/i.test(u.hostname))throw Error('ÖSYM HTTPS kaynağı gerekli');
  if(cacheDir)return fs.readFile(path.join(cacheDir,name));
  const response=await fetch(url,{signal:AbortSignal.timeout(60000)});
  if(!response.ok)throw Error('PDF indirilemedi '+response.status);
  const b=Buffer.from(await response.arrayBuffer());
  if(b.subarray(0,5).toString()!=='%PDF-')throw Error('PDF bekleniyordu');
  return b;
}
async function itemsAt(doc,p) {
  return (await (await doc.getPage(p)).getTextContent()).items.filter(x=>x.str?.trim());
}
const open=b=>pdf.getDocument({data:new Uint8Array(b),verbosity:0}).promise;
async function guideRows(bytes) {
  const doc=await open(bytes), out=new Map(), duplicate=new Set();
  for(let p=1;p<=doc.numPages;p++) {
    const a=await itemsAt(doc,p), header=a.find(x=>/^(ADET|AD[İI]T)$/i.test(x.str.trim()));
    if(!header)continue;
    for(const anchor of anchors(a)) {
      const id=anchor.str.trim(), row=a.filter(x=>Math.abs(x.transform[5]-anchor.transform[5])<1.5);
      const quals=row.filter(x=>x.transform[4]>header.transform[4]+9&&/^\d{3,4}$/.test(x.str.trim())).map(x=>x.str.trim());
      if(out.has(id)){duplicate.add(id);continue;}
      out.set(id,{text:row.map(x=>x.str).join(' '),quals:codeSet(quals),page:p});
    }
  }
  for(const id of duplicate)out.delete(id);
  return out;
}
async function resultRows(bytes) {
  const doc=await open(bytes), out=new Map(), duplicate=new Set();
  for(let p=1;p<=doc.numPages;p++) {
    const a=await itemsAt(doc,p);
    for(const anchor of anchors(a)) {
      const id=anchor.str.trim(), row=a.filter(x=>Math.abs(x.transform[5]-anchor.transform[5])<1.5)
        .sort((x,y)=>x.transform[4]-y.transform[4]);
      const identity=row.find(x=>x.transform[4]>90&&x.str.includes(' / '));
      const raw=row.find(x=>x.transform[4]>690&&/^\d{1,3},\d{5}$/.test(x.str.trim()));
      if(!identity||!raw)continue;
      const after=row.filter(x=>x.transform[4]>identity.transform[4]&&x.transform[4]<550&&!/^\d+$/.test(x.str.trim()));
      if(after.length!==1)continue;
      const parts=identity.str.trim().split(' / ');
      if(parts.length<2)continue;
      if(out.has(id)){duplicate.add(id);continue;}
      out.set(id,{institution:parts[0],city:parts[1],title:after[0].str.trim(),raw:raw.str.trim(),page:p});
    }
  }
  for(const id of duplicate)out.delete(id);
  return out;
}
const sources=JSON.parse(await fs.readFile(path.join(root,'scripts/cutoff-sources.json'),'utf8'));
const jobs=JSON.parse(await fs.readFile(path.join(root,'data/osym_kadrolar.json'),'utf8'));
const previousCount=jobs.filter(j=>['official-comparable','same-period-code'].includes(j.cutoffEvidence?.matchMethod)).length;
// Clear generated references on every run. Legacy lastCutoff values remain available for audit.
for(const j of jobs)if(['official-comparable','same-period-code'].includes(j.cutoffEvidence?.matchMethod))delete j.cutoffEvidence;
const report=[];
for(const s of sources) {
  const [gb,rb]=await Promise.all([readPdf(s.guide,s.guideFile),readPdf(s.result,s.resultFile)]);
  const [guides,results]=await Promise.all([guideRows(gb),resultRows(rb)]);
  const index=new Map();
  for(const [id,r] of results) {
    const g=guides.get(id), n=Number(r.raw.replace(',','.'));
    if(!g||!g.quals||!(n>0&&n<=100)||!contains(g.text,r.city)||!contains(g.text,r.title))continue;
    const key=[norm(r.institution),norm(r.title),norm(r.city),g.quals].join('|');
    if(!index.has(key))index.set(key,[]);
    index.get(key).push({id,r,g});
  }
  let matched=0,ambiguous=0,unmatched=0;
  for(const j of jobs) {
    if(j.exam!==s.exam||j.eduLevel!==s.eduLevel||normalizeType(j.scoreType)!==s.scoreType||j.isScoreExempt)continue;
    const comparable=s.mode==='comparable'&&!!s.targetLabel&&String(j.sourceLabel).includes(s.targetLabel);
    const samePeriod=s.mode==='same-period'&&!!s.targetLabel&&String(j.sourceLabel).includes(s.targetLabel);
    if(!comparable&&!samePeriod)continue;
    const key=[norm(j.institution),norm(baseTitle(j.title)),norm(j.city),codeSet(j.qualCodes)].join('|');
    const options=(index.get(key)||[]).filter(({id,g})=>(!samePeriod||j.id==='osym-'+id)&&
      j.district&&contains(g.text,j.district)&&(!comparable||!employment(j)||contains(g.text,employment(j))));
    if(options.length!==1){if(options.length)ambiguous++;else unmatched++;continue;}
    const {id,r,g}=options[0], raw=Number(r.raw.replace(',','.')), score=Math.round(raw*100)/100;
    j.cutoffEvidence={verified:true,matchMethod:comparable?'official-comparable':'same-period-code',period:s.period,
      exam:s.exam,eduLevel:s.eduLevel,scoreType:s.scoreType,source:s.result,guideSource:s.guide,
      sourceJobCode:id,targetJobId:j.id,targetSignature:jobSignature(j),score,rawScore:r.raw,
      guidePage:g.page,resultPage:r.page,guideSha256:crypto.createHash('sha256').update(gb).digest('hex'),
      resultSha256:crypto.createHash('sha256').update(rb).digest('hex')};
    j.lastCutoff=score;
    matched++;
  }
  report.push({period:s.period,eduLevel:s.eduLevel,guideCodes:guides.size,resultCodes:results.size,matched,ambiguous,unmatched});
}
const output=JSON.stringify(jobs,null,2)+'\n';
console.log(JSON.stringify(report,null,2));
if(!check) {
  const total=report.reduce((n,r)=>n+r.matched,0);
  if(!total || (total<previousCount&&!args.includes('--allow-decrease')))
    throw Error('Eşleşme sayısı azaldı. Belgeleri inceleyin ve gerekirse --allow-decrease kullanın.');
  await fs.writeFile(path.join(root,'data/osym_kadrolar.json.tmp'),output);
  await fs.rename(path.join(root,'data/osym_kadrolar.json.tmp'),path.join(root,'data/osym_kadrolar.json'));
  await fs.writeFile(path.join(root,'data/cutoff-report.json'),JSON.stringify({sources:report},null,2)+'\n');
}
