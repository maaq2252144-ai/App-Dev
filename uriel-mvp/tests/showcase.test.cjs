const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function harness() {
  let writes = 0, html = '';
  const content = {};
  Object.defineProperty(content, 'innerHTML', {get:()=>html, set:value=>{html=value;writes++;}});
  const job = {id:'job-a',tags:['EX-0001','EX-0002'],status:'processing',note:'',stale:false};
  const finding = {job_id:'job-a',index:0,type:'contradiction',text:'Different locations',tags:job.tags,a:{page:1,quote:'Ben was at the warehouse.'},b:{page:1,quote:'Ben was at the house.'},review:null,note:'',stale:false};
  const c = {id:'case-a',queue:[job],findings:[finding],evidence:[{exhibit:'EX-0001',id:1,file:'A.txt'},{exhibit:'EX-0002',id:2,file:'B.txt'}]};
  const overlay = {addEventListener(){},classList:{add(){},remove(){}},querySelector:()=>({focus(){}})};
  const context = vm.createContext({
    document:{createElement:()=>overlay,body:{append(){},classList:{add(){},remove(){}}}},
    STATE:{currentCaseId:null},findCase:id=>id===c.id?c:null,
    evidenceRow:()=>'',renderCaseEvidence(){},toggleEvidenceSelection(){},openCase(){},goToTab(){},
    esc:value=>String(value??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch])),
    $id:id=>id==='comparisonContent'?content:null,showProcessToast(){},fixture:c,
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../frontend/showcase.js'),'utf8'),context);
  vm.runInContext("comparisonView={caseId:'case-a',jobId:'job-a',pair:fixture.evidence,index:0,visible:true};",context);
  return {context,c,job,finding,html:()=>html,writes:()=>writes,run:code=>vm.runInContext(code,context)};
}

test('actual job completion opens source flags without auto-confirming',()=>{
  const h=harness();h.run('syncShowcase()');assert.match(h.html(),/Corroborating your evidence/);
  h.job.status='completed';h.run('syncShowcase()');
  assert.match(h.html(),/Corroboration complete/);assert.match(h.html(),/Needs lawyer review/);
  assert.match(h.html(),/Confirm discrepancy/);assert.match(h.html(),/Discard flag/);
  assert.equal(h.finding.review,null);
});
test('a fresh job with identical output still renders its result',()=>{
  const h=harness();h.job.status='completed';h.run('syncShowcase()');const before=h.writes();
  h.job.id='job-b';h.finding.job_id='job-b';h.run("comparisonView.jobId='job-b';syncShowcase()");
  assert.ok(h.writes()>before);assert.match(h.html(),/Needs lawyer review/);
});
test('outdated findings cannot be confirmed in the guided UI',()=>{
  const h=harness();h.job.status='completed';h.job.stale=h.finding.stale=true;h.run('syncShowcase()');
  assert.match(h.html(),/Outdated/);assert.match(h.html(),/disabled onclick="saveComparisonDecision\('confirm'/);
});
test('connection failure does not claim analysis finished and can recover',()=>{
  const h=harness();h.run('syncShowcase();comparisonConnectionLost()');assert.match(h.html(),/Waiting to reconnect/);
  assert.doesNotMatch(h.html(),/Corroboration complete/);
  h.job.status='completed';h.run('syncShowcase()');assert.match(h.html(),/Corroboration complete/);
});
test('word highlighting preserves whitespace and escapes source HTML',()=>{
  const h=harness();const quote='<img src=x> Ben\nwas at the warehouse.';
  const html=h.context.passageDifference(quote,'Ben was at the house.');
  assert.doesNotMatch(html,/<img/);assert.match(html,/&lt;img/);assert.match(html,/Ben\nwas/);
});
test('retry is offered only for failed jobs, not removed or cancelled jobs',()=>{
  const h=harness();h.job.status='cancelled';h.run("renderComparisonFailure('Cancelled')");
  assert.doesNotMatch(h.html(),/Retry comparison/);
  h.job.status='failed';h.run("renderComparisonFailure('Model unavailable')");assert.match(h.html(),/Retry comparison/);
});
test('confidence is labeled per finding and older results have no invented rating',()=>{
  const h=harness();h.job.status='completed';h.finding.confidence='high';h.run('syncShowcase()');
  assert.match(h.html(),/Model confidence: High/);assert.match(h.html(),/not a probability/);
  delete h.finding.confidence;h.run("comparisonSignature='';syncShowcase()");
  assert.match(h.html(),/Model confidence: Not recorded/);assert.equal(h.finding.review,null);
});
