/* Version 2: actual server jobs and persisted reviews, presented as a guided comparison. */
let comparisonView = null, comparisonSubmitting = false, comparisonReviewBusy = false;
let comparisonSignature = '', comparisonFocus = null;
const comparisonDrafts = new Map();
let pairInputsBusy = false;
const originalOpenComparisonCase = openCase;
openCase = function(id) { originalOpenComparisonCase(id); goToTab('t-flagged'); };
const originalEvidenceRow = evidenceRow;
evidenceRow = function(e, showCase) {
  const html = originalEvidenceRow(e, showCase);
  return html.replace(/(<button class="btn danger small"[^>]+>Remove from case<\/button>)/,
    '<details class="evidence-more"><summary>More</summary>$1</details>');
};

const comparisonOverlay = document.createElement('div');
comparisonOverlay.id = 'comparisonOverlay';
comparisonOverlay.className = 'comparison-overlay';
comparisonOverlay.innerHTML = '<section class="comparison-dialog" role="dialog" aria-modal="true" aria-labelledby="comparisonTitle" tabindex="-1"><div id="comparisonContent"></div></section>';
document.body.append(comparisonOverlay);
comparisonOverlay.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !comparisonReviewBusy) { event.preventDefault(); closeComparison(); }
  if (event.key !== 'Tab') return;
  const controls = [...comparisonOverlay.querySelectorAll('button:not(:disabled),a[href],textarea,[tabindex="0"]')].filter(el => el.getClientRects().length);
  const first = controls[0], last = controls.at(-1);
  if (event.shiftKey && (document.activeElement === first || !controls.includes(document.activeElement))) { event.preventDefault(); last?.focus(); }
  else if (!event.shiftKey && (document.activeElement === last || !controls.includes(document.activeElement))) { event.preventDefault(); first?.focus(); }
});

function renderQueue() {} // Jobs remain in the backend; there is no queue screen.
function findingLabel(f) { return f.type === 'contradiction' ? 'Potential discrepancy' : f.type === 'corroboration' ? 'Sources agree' : 'Relationship unclear'; }
function confidenceLabel(f) { return ({high:'High',medium:'Medium',low:'Low'})[f.confidence] || 'Not recorded'; }
function decisionLabel(f) { return f.stale ? 'Outdated — compare again' : f.review === 'confirm' ? 'Confirmed by lawyer' : f.review === 'dismiss' ? 'Discarded by lawyer' : 'Needs lawyer review'; }
function orderedFindings(c, jobId) { return c.findings.filter(f => f.job_id === jobId).sort((a,b) => (a.type !== 'contradiction') - (b.type !== 'contradiction') || a.index - b.index); }
function comparisonStatus(c, job) {
  const findings = orderedFindings(c, job.id);
  const pending = findings.filter(f => !f.review && !f.stale).length;
  return job.stale ? 'Source text changed — compare again' : pending ? `${pending} flag${pending === 1 ? '' : 's'} awaiting lawyer review` : findings.length ? `${findings.filter(f => f.review === 'confirm').length} confirmed · ${findings.filter(f => f.review === 'dismiss').length} discarded` : 'No source-linked relationships found';
}
function renderComparisonLaunch() {
  const c = findCase(STATE.currentCaseId), target = $id('comparisonLaunch'); if (!c || !target) return;
  const selected = selectedEvidenceIds();
  const running = c.queue.find(q => ['queued','processing'].includes(q.status));
  target.innerHTML = `<div class="comparison-launch"><div><div class="workflow-steps"><span class="active">1 · Select two sources</span><span>2 · Corroborate</span><span>3 · Lawyer review</span></div><h3>What do these sources say differently?</h3><p id="comparisonSelectionStatus" role="status">${selected.length === 2 ? 'Two sources selected. Ready to compare.' : `Select exactly two evidence items below (${selected.length}/2 selected).`}</p></div><button class="btn primary compare-start" ${selected.length !== 2 || comparisonSubmitting || running ? 'disabled' : ''} onclick="corroborateSelectedEvidence()">Corroborate two sources <span aria-hidden="true">→</span></button></div>${running ? `<button class="comparison-resume" onclick="openComparison('${c.id}','${running.id}')"><span class="small-spinner" aria-hidden="true"></span> Corroborating two sources · View progress</button>` : ''}`;
}
const originalRenderCaseEvidence = renderCaseEvidence;
renderCaseEvidence = function() { originalRenderCaseEvidence(); renderComparisonLaunch(); };
const originalToggleEvidenceSelection = toggleEvidenceSelection;
toggleEvidenceSelection = function(exhibit, checked) {
  if (checked && selectedEvidenceIds().length >= 2) {
    showProcessToast('Two sources at a time', 'Deselect a source before choosing another.'); renderCaseEvidence(); return;
  }
  originalToggleEvidenceSelection(exhibit, checked); renderComparisonLaunch();
};
function corroborateSelectedEvidence() {
  const c = findCase(STATE.currentCaseId); if (c) startCorroborationScan(c, selectedEvidenceIds());
}
async function startCorroborationScan(c, ids) {
  if (comparisonSubmitting || c.queue.some(q => ['queued','processing'].includes(q.status))) return;
  const pair = c.evidence.filter(e => ids.includes(e.exhibit));
  if (pair.length !== 2) { showProcessToast('Choose two sources', 'Select exactly two evidence items to corroborate.'); return; }
  comparisonSubmitting = true;
  comparisonView = {caseId:c.id,jobId:null,pair,index:0,visible:true,error:null};
  showComparison(); renderComparisonProgress('Preparing comparison', 'Submitting these two sources for analysis.');
  renderComparisonLaunch();
  try {
    const out = await post(`/workspace/cases/${c.id}/comparisons`, {document_ids:pair.map(e => e.id)});
    comparisonView.jobId = out.job_ids[0];
    STATE.selectedEvidenceByCase[c.id] = [];
    await refreshWorkspace(true);
  } catch(error) { comparisonView.error = error.message; renderComparisonFailure(error.message); }
  finally { comparisonSubmitting = false; renderComparisonLaunch(); }
}
function showComparison() {
  comparisonView.visible = true;
  comparisonFocus = document.activeElement;
  comparisonOverlay.classList.add('show');
  document.body.classList.add('comparison-open');
  comparisonOverlay.querySelector('.comparison-dialog').focus();
}
function closeComparison() {
  if (comparisonReviewBusy) return;
  if (comparisonView) comparisonView.visible = false;
  comparisonOverlay.classList.remove('show'); document.body.classList.remove('comparison-open');
  if (comparisonFocus?.isConnected) comparisonFocus.focus();
}
function openComparison(caseId, jobId, index = 0) {
  const c = findCase(caseId), job = c?.queue.find(q => q.id === jobId); if (!job) return;
  comparisonView = {caseId,jobId,pair:job.tags.map(t => c.evidence.find(e => e.exhibit === t)).filter(Boolean),index,visible:true,error:null};
  comparisonSignature = ''; showComparison(); syncShowcase();
}
function comparisonTop(eyebrow, title) {
  return `<header class="comparison-heading"><div><div class="section-title">${eyebrow}</div><h2 id="comparisonTitle">${title}</h2></div><button class="btn small" ${comparisonReviewBusy ? 'disabled' : ''} onclick="closeComparison()" aria-label="Close comparison">Close</button></header>`;
}
function pairNames() { return (comparisonView?.pair || []).map(e => `<span>${esc(e.exhibit)}<strong>${esc(e.file)}</strong></span>`).join('<span class="pair-versus">↔</span>'); }
function renderComparisonProgress(title, detail) {
  $id('comparisonContent').innerHTML = comparisonTop('Evidence corroboration', title) + `<div class="comparison-progress" role="status" aria-live="polite"><div class="comparison-spinner" aria-hidden="true"></div><h3>Checking claims across both sources</h3><p>${esc(detail)}</p><div class="comparison-pair">${pairNames()}</div><div class="comparison-method">Saved passages → AI comparison → Source-linked flags</div><p class="comparison-note">This is a real model request. It may take a few minutes.<br>Findings will appear here automatically, ready for a lawyer to review.</p><button class="btn" onclick="closeComparison()">Keep working</button></div>`;
}
function renderComparisonFailure(message) {
  const canRetry = findCase(comparisonView.caseId)?.queue.some(q => q.id === comparisonView.jobId && q.status === 'failed');
  $id('comparisonContent').innerHTML = comparisonTop('Comparison needs attention', 'Could not finish corroboration') + `<div class="comparison-empty"><p role="alert">${esc(message)}</p><p>No finding has been confirmed. Your sources remain saved.</p>${canRetry ? '<button class="btn primary" onclick="retryShowcaseComparison(this)">Retry comparison</button>' : ''}<button class="btn" onclick="closeComparison()">Back to evidence</button></div>`;
}
function comparisonConnectionLost() {
  if (!comparisonView?.visible || !comparisonView.jobId || comparisonView.lastStatus === 'completed') return;
  comparisonSignature = '';
  $id('comparisonContent').innerHTML = comparisonTop('Connection interrupted', 'Waiting to reconnect') + '<div class="comparison-empty" role="status"><p>The server cannot currently be reached. Your comparison may still be running.</p><p>Uriel will reconnect automatically. Do not submit the same comparison again while its status is unknown.</p><button class="btn" onclick="closeComparison()">Keep working</button></div>';
}
async function retryShowcaseComparison(button) {
  button.disabled = true;
  try { await post(`/workspace/jobs/${comparisonView.jobId}/retry`); comparisonSignature = ''; await refreshWorkspace(true); }
  catch(error) { renderComparisonFailure(error.message); }
}
function syncShowcase() {
  renderComparisonLaunch();
  if (!comparisonView?.jobId || comparisonReviewBusy) return;
  const c = findCase(comparisonView.caseId), job = c?.queue.find(q => q.id === comparisonView.jobId);
  if (!job) { if (comparisonView.visible) renderComparisonFailure('These sources are no longer active in this case. Restore them before comparing again.'); return; }
  const findings = orderedFindings(c, job.id);
  const signature = JSON.stringify([job.id,job.status,job.note,job.stale,comparisonView.index,findings.map(f => [f.review,f.note,f.stale])]);
  if (signature === comparisonSignature) return;
  comparisonSignature = signature;
  if (!comparisonView.visible) {
    if (job.status === 'completed' && comparisonView.lastStatus !== 'completed') showProcessToast('Corroboration complete', 'Open Comparison history to inspect both sources. No flag is confirmed automatically.');
    comparisonView.lastStatus = job.status; return;
  }
  comparisonView.lastStatus = job.status;
  if (job.status === 'failed' || job.status === 'cancelled') { renderComparisonFailure(job.note); return; }
  if (job.status !== 'completed') {
    renderComparisonProgress(job.status === 'processing' ? 'Corroborating your evidence' : 'Preparing comparison', job.status === 'processing' ? 'The local model is comparing the saved source passages.' : 'Waiting for the analysis worker to be available.'); return;
  }
  renderComparisonResult(c,job,findings);
}
function passageDifference(quote, other) {
  const normalize = word => word.toLocaleLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
  const words = new Set(other.split(/\s+/).map(normalize).filter(Boolean));
  return quote.split(/(\s+)/).map(word => normalize(word) && !words.has(normalize(word)) ? `<mark>${esc(word)}</mark>` : esc(word)).join('');
}
function renderComparisonResult(c, job, findings) {
  const discrepancies = findings.filter(f => f.type === 'contradiction').length;
  const intro = comparisonTop('Analysis finished · lawyer decision required', 'Corroboration complete');
  if (!findings.length) {
    $id('comparisonContent').innerHTML = intro + `<div class="comparison-empty"><div class="completion-symbol">✓</div><h3>No source-linked flags found</h3><p>This comparison did not identify a verified relationship between these passages. That does not prove the sources agree or that either account is true.</p>${job.truncated ? '<p class="source-outdated">Input was truncated. Only part of each document was analyzed.</p>' : ''}<div class="comparison-pair">${pairNames()}</div><button class="btn primary" onclick="closeComparison()">Back to evidence</button></div>`; return;
  }
  comparisonView.index = Math.min(comparisonView.index, findings.length - 1);
  const f = findings[comparisonView.index], key = `${f.job_id}:${f.index}`;
  STATE.reviewTarget = {caseId:c.id,jobId:f.job_id,index:f.index};
  const draft = comparisonDrafts.get(key) ?? f.note;
  const decisionClass = f.stale ? 'outdated' : f.review === 'confirm' ? 'confirmed' : f.review === 'dismiss' ? 'discarded' : 'pending';
  $id('comparisonContent').innerHTML = intro + `<div class="comparison-result">
    <div class="comparison-result-count"><strong>${discrepancies} potential discrepanc${discrepancies === 1 ? 'y' : 'ies'}</strong><span>${findings.length} source-linked relationship${findings.length === 1 ? '' : 's'} · Flag ${comparisonView.index+1} of ${findings.length}</span></div>
    <div class="lawyer-decision ${decisionClass}" role="status"><strong>${esc(decisionLabel(f))}</strong><p>${f.stale ? 'Source text changed. Rerun this comparison before confirming it.' : !f.review ? 'AI suggested this flag. A lawyer must confirm or discard it before it becomes a reviewed finding.' : f.review === 'confirm' ? 'The lawyer accepted this relationship. Confirmation does not establish that either source is true.' : 'The lawyer discarded this suggestion. It is excluded from confirmed findings.'}</p></div>
    <div class="finding-explanation"><span class="finding-kind">${findingLabel(f)}</span><h3>${esc(f.text)}</h3><p class="model-confidence"><strong>Model confidence: ${confidenceLabel(f)}</strong><span>Assessment of this relationship, not a probability or a measure of witness truthfulness. Lawyer review is still required.</span></p></div>
    ${job.truncated ? '<p class="source-outdated">Only the beginning of these documents was analyzed because of the model input limit.</p>' : ''}
    <div class="source-comparison">${['a','b'].map((side,n) => {
      const evidence = c.evidence.find(e => e.exhibit === f.tags[n]);
      return `<article class="source-panel"><header><span class="section-title">Source ${n+1} · ${esc(f.tags[n])} · ${evidence?.file?.toLowerCase().endsWith('.docx') ? 'Word text section' : 'Page'} ${f[side].page}</span><h4>${esc(evidence?.file || f.tags[n])}</h4></header><blockquote>${passageDifference(f[side].quote,f[n ? 'a' : 'b'].quote)}</blockquote>${evidence ? `<a href="/api/workspace/evidence/${evidence.id}/file" target="_blank" rel="noopener noreferrer">Open original source ↗</a>` : ''}</article>`;
    }).join('')}</div>
    <p class="comparison-note">Highlighted words differ between these excerpts. Verify the original pages and surrounding context.</p>
    <details class="comparison-notes" ${draft ? 'open' : ''}><summary>Lawyer's note <span>(optional)</span></summary><label class="review-note-label" for="comparisonReviewNote">Reasoning for the decision</label><textarea id="comparisonReviewNote" maxlength="10000" placeholder="Record the reasoning for your decision…" oninput="rememberComparisonNote(this.value)">${esc(draft)}</textarea><button class="btn small" onclick="saveComparisonDecision(null,this)">Save note only</button></details>
    <div class="review-decision-actions"><button class="btn primary" ${f.stale ? 'disabled' : ''} onclick="saveComparisonDecision('confirm',this)">Confirm ${f.type === 'contradiction' ? 'discrepancy' : 'relationship'}</button><button class="btn" onclick="saveComparisonDecision('dismiss',this)">Discard flag</button><span>No decision is made automatically.</span></div>
    <p id="comparisonReviewError" class="live-error" role="alert"></p>
    <footer class="comparison-pagination"><button class="btn small" ${comparisonView.index === 0 ? 'disabled' : ''} onclick="stepComparison(-1)">← Previous flag</button><button class="btn small" ${comparisonView.index === findings.length-1 ? 'disabled' : ''} onclick="stepComparison(1)">Next flag →</button><button class="btn small" onclick="finishComparisonReview()">New comparison</button></footer>
  </div>`;
}
function rememberComparisonNote(value) { const t = STATE.reviewTarget; if (t) comparisonDrafts.set(`${t.jobId}:${t.index}`,value); }
function stepComparison(delta) { if (comparisonReviewBusy) return; comparisonView.index += delta; comparisonSignature = ''; syncShowcase(); }
function finishComparisonReview() { if (comparisonReviewBusy) return; openCase(comparisonView.caseId); closeComparison(); }
async function saveComparisonDecision(decision, button) {
  if (comparisonReviewBusy) return;
  const target = {...STATE.reviewTarget}, note = $id('comparisonReviewNote').value;
  comparisonReviewBusy = true;
  comparisonOverlay.querySelectorAll('button').forEach(el => el.disabled = true);
  $id('comparisonReviewNote').disabled = true;
  button.textContent = 'Saving…';
  try {
    await post(`/workspace/jobs/${target.jobId}/links/${target.index}/review`, {decision,note});
    comparisonDrafts.delete(`${target.jobId}:${target.index}`);
    await refreshWorkspace(true);
    comparisonReviewBusy = false; comparisonSignature = ''; syncShowcase();
  } catch(error) {
    comparisonReviewBusy = false; comparisonSignature = ''; syncShowcase();
    $id('comparisonReviewError').textContent = error.message;
  }
}
function renderFlagged() {
  const c = findCase(STATE.currentCaseId); if (!c) return;
  const target = $id('flaggedList');
  // Preserve file inputs, selections and focus across the normal refresh poll.
  if (target.dataset.inputCase !== c.id) {
    target.dataset.inputCase = c.id;
    target.innerHTML = `<div class="review-intro"><span class="section-title">Start a new corroboration</span><h3>Give Uriel two sources to compare.</h3><p>Add the two evidence files yourself. Uriel analyzes them only when you press Corroborate.</p></div>
      <form id="pairInputForm" onsubmit="event.preventDefault();startInputCorroboration(this)">
        <div class="pair-input-grid">${[1,2].map(n => `<section class="pair-input-card"><span class="section-title">Source ${n}</span><h4>Choose your ${n === 1 ? 'first' : 'second'} evidence</h4><label for="pairFile${n}">Upload a file</label><input id="pairFile${n}" name="file${n}" type="file" accept=".txt,.docx,.pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp" onchange="changePairInput(${n},'file')"><div class="pair-input-or">or use evidence already in this case</div><label class="sr-only" for="pairExisting${n}">Existing source ${n}</label><select id="pairExisting${n}" name="existing${n}" onchange="changePairInput(${n},'existing')"><option value="">Choose existing evidence…</option></select><p>TXT, DOCX, PDF or image · up to 20 MB</p></section>`).join('')}</div>
        <div class="pair-input-footer"><div><strong>You choose the sources. The lawyer decides the finding.</strong><p>No result is generated or confirmed automatically.</p></div><button id="pairInputStart" class="btn primary" type="submit" disabled>Corroborate these sources →</button></div>
        <p id="pairInputStatus" role="status"></p><p id="pairInputError" class="live-error" role="alert"></p>
      </form><div class="pair-history-bar"><div id="pairInputRunning"></div><button class="btn small" id="comparisonHistoryButton" onclick="showComparisonHistory()">Comparison history</button></div>`;
  }
  for (const n of [1,2]) {
    const select = $id(`pairExisting${n}`), signature = JSON.stringify(c.evidence.map(e => [e.id,e.file]));
    if (select.dataset.options !== signature) {
      const value = select.value;
      select.innerHTML = '<option value="">Choose existing evidence…</option>' + c.evidence.map(e => `<option value="${e.id}">${esc(e.exhibit)} · ${esc(e.file)}</option>`).join('');
      select.value = value; select.dataset.options = signature;
    }
  }
  const running = c.queue.find(q => ['queued','processing'].includes(q.status));
  $id('pairInputStart').disabled = pairInputsBusy || comparisonSubmitting || !!running || ![1,2].every(n => $id(`pairFile${n}`).files.length || $id(`pairExisting${n}`).value);
  $id('pairInputRunning').innerHTML = running ? `<button class="btn" onclick="openComparison('${c.id}','${running.id}')">Corroboration in progress · Open</button>` : '';
  $id('comparisonHistoryButton').textContent = `Comparison history (${c.queue.length})`;
}
function changePairInput(n, type) {
  const file = $id(`pairFile${n}`), existing = $id(`pairExisting${n}`);
  if (type === 'file') existing.value = ''; else file.value = '';
  delete file.dataset.uploadedId;
  $id('pairInputError').textContent = ''; $id('pairInputStatus').textContent = '';
  renderFlagged();
}
async function startInputCorroboration(form) {
  if (pairInputsBusy || comparisonSubmitting) return;
  const caseId = STATE.currentCaseId;
  const slots = [1,2].map(n => ({input:$id(`pairFile${n}`),file:$id(`pairFile${n}`).files[0],existing:$id(`pairExisting${n}`).value}));
  const errorNode = $id('pairInputError'), statusNode = $id('pairInputStatus');
  errorNode.textContent = '';
  if (slots.some(s => !s.file && !s.existing)) { errorNode.textContent = 'Choose both sources first.'; return; }
  if (slots.every(s => s.existing) && slots[0].existing === slots[1].existing) { errorNode.textContent = 'Choose two different evidence items.'; return; }
  if (slots.some(s => s.file?.size > 20 * 1024 * 1024)) { errorNode.textContent = 'Each file must be 20 MB or smaller.'; return; }
  pairInputsBusy = true;
  form.querySelectorAll('input,select,button').forEach(el => el.disabled = true);
  try {
    const ids = [];
    for (const [index,slot] of slots.entries()) {
      if (slot.existing) { ids.push(Number(slot.existing)); continue; }
      if (slot.input.dataset.uploadedId) { ids.push(Number(slot.input.dataset.uploadedId)); continue; }
      statusNode.textContent = `Reading source ${index+1}: ${slot.file.name}…`;
      const body = new FormData(); body.append('file',slot.file);
      const saved = await api(`/workspace/cases/${caseId}/evidence`,{method:'POST',body});
      slot.input.dataset.uploadedId = String(saved.id); ids.push(saved.id);
    }
    await refreshWorkspace(true);
    const c = findCase(caseId), exhibits = ids.map(id => c.evidence.find(e => e.id === id)?.exhibit);
    if (exhibits.some(e => !e)) throw new Error('The uploaded sources could not be found. Refresh and choose them from existing evidence.');
    statusNode.textContent = 'Both sources are ready. Starting corroboration…';
    await startCorroborationScan(c,exhibits);
    form.reset(); slots.forEach(s => delete s.input.dataset.uploadedId); statusNode.textContent = '';
  } catch(error) { errorNode.textContent = error.message; }
  finally { pairInputsBusy = false; form.querySelectorAll('input,select,button').forEach(el => el.disabled = false); renderFlagged(); }
}
function showComparisonHistory() {
  const c = findCase(STATE.currentCaseId); if (!c) return;
  action('Previous comparisons', '<p>These are saved past results. Start a new comparison from the two-source input screen.</p>' +
    (c.queue.map(job => `<div class="comparison-history"><div><strong>${job.tags.map(esc).join(' ↔ ')}</strong><p>${job.status === 'completed' ? esc(comparisonStatus(c,job)) : esc(job.status)}</p></div><button class="btn" onclick="closeAction();openComparison('${c.id}','${job.id}')">${job.status === 'completed' ? 'Review side by side' : 'View comparison'}</button></div>`).join('') || '<p>No previous comparisons yet.</p>'));
}
function reviewFinding(caseId, index) {
  const c = findCase(caseId), f = c?.findings[index]; if (!f) return;
  openComparison(caseId,f.job_id,orderedFindings(c,f.job_id).findIndex(item => item.index === f.index));
}
