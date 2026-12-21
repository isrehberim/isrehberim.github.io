const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const q = require('../quality.js');
const job = {id:'osym-123456789',exam:'KPSS',eduLevel:'Ön Lisans',scoreType:'KPSS P93',
  title:'Memur',institution:'Kurum',city:'Ankara',qualCodes:['3001']};
const profile = {eduLevel:'Ön Lisans',kpssType:'P93',kpssScore:80,qualCodes:'3001',genderPref:'ALL'};

test('puan aralığı ve biçimi', () => {
  for (const v of ['',null,0,-1,101,'NaN','1e2','80.123']) assert.equal(q.score(v),null);
  assert.equal(q.score('82,45'),82.45);
  assert.equal(q.score(100),100);
});
test('puan türü ve öğrenim düzeyi birlikte doğrulanır', () => {
  assert.equal(q.profileScore(profile,'KPSS','Ön Lisans'),80);
  assert.equal(q.profileScore(profile,'KPSS','Lisans'),null);
  assert.equal(q.profileScore({...profile,kpssType:'P3'},'KPSS','Ön Lisans'),null);
});
test('mezuniyet ve bilinmeyen koşullar', () => {
  assert.equal(q.eligibility(job,profile).status,'eligible');
  assert.equal(q.eligibility(job,{...profile,qualCodes:'4001'}).status,'ineligible');
  assert.equal(q.eligibility({...job,qualCodes:['3001','9999']},profile).status,'check');
  assert.equal(q.eligibility({...job,requiresManualDocCheck:true},profile).status,'check');
  assert.equal(q.eligibility({...job,isLivePublic:true},profile).status,'check');
  assert.equal(q.eligibility({...job,qualCodes:['3001','1101']},profile).status,'check');
  assert.equal(q.eligibility({...job,qualCodes:['3001','1101']},{...profile,genderPref:'Kadın'}).status,'ineligible');
});
test('belgeler birbirinin yerine geçmez', () => {
  const computer = {...job,qualCodes:['3001','6225']};
  assert.equal(q.eligibility(computer,{...profile,hasDriverLicense:true}).status,'check');
  assert.equal(q.eligibility(computer,{...profile,hasComputerCert:true}).status,'eligible');
  const driver = {...job,qualCodes:['3001','6514']};
  assert.equal(q.eligibility(driver,{...profile,hasDriverLicense:true}).status,'check');
  assert.equal(q.eligibility({...job,qualCodes:['3001','7247']},{...profile,reportWorkClear:true}).status,'eligible');
});
test('taban puanı yalnızca eşleşen resmî inceleme ile kullanılır', () => {
  const evidence = {verified:true,source:'https://www.osym.gov.tr/sonuc',period:'2024/2',
    sourceJobCode:'987654321',targetJobId:job.id,matchMethod:'reviewed',exam:'KPSS',
    eduLevel:'Ön Lisans',scoreType:'P93',score:81.25};
  assert.equal(q.cutoff({...job,lastCutoff:75}),null);
  assert.equal(q.cutoff({...job,cutoffEvidence:evidence}),81.25);
  for (const change of [{source:'https://osym.gov.tr.example.org/'},{targetJobId:'other'},
    {scoreType:'P3'},{verified:false},{score:101},{matchMethod:'similar'}])
    assert.equal(q.cutoff({...job,cutoffEvidence:{...evidence,...change}}),null);
});
test('içe aktarma kimlik ve alanları denetler', () => {
  assert.equal(q.validImport([job]),'');
  assert.ok(q.validImport([job,job]));
  assert.ok(q.validImport([{...job,scoreType:'P3'}]));
  assert.ok(q.validImport([{...job,qualCodes:[]}]));
  assert.ok(q.validImport([{...job,officialUrl:'javascript:alert(1)'}]));
});
test('paketteki tüm kadrolar ve profil düzeyleri', () => {
  const jobs = JSON.parse(fs.readFileSync(path.join(__dirname,'../data/osym_kadrolar.json'),'utf8'));
  assert.equal(q.validImport(jobs),'');
  for (const [exam,levels] of Object.entries(q.types)) for (const [edu,type] of Object.entries(levels)) {
    const p = {...profile,eduLevel:edu,qualCodes:({'Kura':'1001','Ortaöğretim':'2001','Ön Lisans':'3001','Lisans':'4001'})[edu],
      [exam === 'KPSS' ? 'kpssType' : 'ekpssType']:type};
    const candidates = jobs.filter(j => j.exam === exam && j.eduLevel === edu);
    assert.ok(candidates.length, exam + edu);
    for (const j of candidates) {
      const result = q.eligibility(j,p);
      assert.ok(['eligible','check','ineligible'].includes(result.status));
      if (result.status === 'eligible') assert.equal(q.normalizeType(j.scoreType),type);
    }
  }
});
