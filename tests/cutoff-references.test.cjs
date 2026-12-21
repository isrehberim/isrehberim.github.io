const {test}=require('node:test');
const assert=require('node:assert/strict');
const q=require('../quality.js');
const jobs=require('../data/osym_kadrolar.json');

test('kaynaklı referanslar yalnızca aynı hedef ve geçerli puanla kullanılır',()=>{
  const refs=jobs.filter(j=>j.cutoffEvidence);
  assert.ok(refs.length>0);
  for(const j of refs) {
    assert.notEqual(q.cutoff(j),null,j.id);
    assert.equal(q.cutoff({...j,city:'Değişti'}),null,j.id);
    assert.equal(q.cutoff({...j,cutoffEvidence:{...j.cutoffEvidence,source:'https://example.com/'}}),null);
    assert.equal(q.cutoff({...j,cutoffEvidence:{...j.cutoffEvidence,guideSource:'http://osym.gov.tr/'}}),null);
  }
});
test('ön lisans karşılaştırması ve geçmiş puansız kayıtlar bulunur',()=>{
  const scope=jobs.filter(j=>j.exam==='KPSS'&&j.eduLevel==='Ön Lisans');
  assert.ok(scope.some(j=>q.cutoff(j)!==null&&j.cutoffEvidence.period==='2026/1'));
  assert.ok(scope.some(j=>q.cutoff(j)===null));
});
test('eski ve kaynaksız puan karşılaştırmaya girmez',()=>{
  assert.equal(q.cutoff({id:'osym-123456789',lastCutoff:80}),null);
});
