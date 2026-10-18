/* Live local workspace. Strings entering HTML are escaped; evidence IDs come from the server. */
STATE.data = {cases: []};
let pollTimer, healthTimer, refreshing = false, refreshGeneration = 0;
const pendingBoards = new Map();
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const $id = id => document.getElementById(id);
function activityEntry(activity) {
  const iso = activity.time.replace(' ', 'T') + 'Z';
  const time = new Date(iso);
  const dateLabel = time.toLocaleDateString(undefined, {month:'short',day:'numeric',year:'numeric'});
  const timeLabel = time.toLocaleTimeString(undefined, {hour:'numeric',minute:'2-digit',second:'2-digit'});
  return `<div class="activity-item activity-entry"><time class="activity-time" datetime="${esc(iso)}"><span>${esc(dateLabel)}</span><span>${esc(timeLabel)}</span></time><span class="activity-description">${esc(activity.text)}</span></div>`;
}

async function api(path, options = {}) {
  const response = await fetch('/api' + path, options);
  const out = await response.json();
  if (!response.ok) throw new Error(typeof out.detail === 'string' ? out.detail : JSON.stringify(out.detail || out));
  return out;
}
const post = (path, body) => api(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
function fail(error) { showProcessToast('Action could not complete', error.message); }
function showProcessToast(title, status) {
  const toast = document.createElement('div'); toast.className = 'process-toast';
  const heading = document.createElement('strong'), detail = document.createElement('p');
  heading.textContent = title; detail.textContent = status; toast.append(heading,detail);
  $id('toastStack').append(toast); setTimeout(() => toast.remove(), 9000);
}
function closeAction() { $id('actionModal').classList.remove('show'); }
function action(title, body) { $id('actionTitle').textContent = title; $id('actionBody').innerHTML = body; $id('actionModal').classList.add('show'); }

async function enterApp() {
  if (!startupNoticeAcknowledged()) {
    $id('entryError').textContent = 'Read the notice and check the acknowledgment before opening the workspace.';
    $id('noticeAcknowledgment').focus();
    return;
  }
  const entryButton = $id('openWorkspace'); entryButton.disabled = true;
  try {
    await refreshWorkspace();
    goTo('cases');
    $id('screen-login').style.display = 'none';
    $id('app-shell').classList.add('active');
    await checkHealth();
    clearInterval(pollTimer); clearInterval(healthTimer);
    pollTimer = setInterval(() => refreshWorkspace().catch(fail), 2500);
    healthTimer = setInterval(checkHealth, 30000);
  } catch (error) { $id('entryError').textContent = error.message; }
  finally { entryButton.disabled = !startupNoticeAcknowledged(); }
}

async function refreshWorkspace(force = false) {
  if (refreshing && !force) return;
  const generation = ++refreshGeneration;
  refreshing = true;
  try {
    const data = await api('/workspace');
    if (generation !== refreshGeneration) return;
    // Preserve an unsaved board during polling; save requests are serialized per case.
    for (const c of data.cases) if (pendingBoards.has(c.id)) c.whiteboard = pendingBoards.get(c.id).board;
    STATE.data = data; STATE.auditLog = data.audit;
    renderDashStats(); renderCaseGrid(); renderEvidenceStore(); renderWhiteboardIndex(); renderAuditLog();
    if (STATE.currentCaseId && findCase(STATE.currentCaseId)) {
      renderCaseEvidence(); renderQueue(); renderFlagged(); renderSummary();
      const c = findCase(STATE.currentCaseId);
      $id('cdName').textContent = c.name;
      $id('cdNum').textContent = `${c.number} · ${c.court}`;
      $id('wbTitle').textContent = `${c.name} · Whiteboard`;
      $id('cdMeta').textContent = `${c.status} · ${c.team.join(', ')} · ${c.evidence.length} evidence items · ${c.flags.length} unreviewed findings`;
    }
    renderProcesses();
    if (typeof syncShowcase === 'function') syncShowcase();
  } catch (error) {
    if (generation === refreshGeneration && typeof comparisonConnectionLost === 'function') comparisonConnectionLost(error);
    throw error;
  } finally { if (generation === refreshGeneration) refreshing = false; }
}

async function checkHealth() {
  try {
    const h = await api('/health');
    const model = h.ollama.ok ? `Model ready: ${h.ollama.model}` : `Model unavailable: ${h.ollama.detail}`;
    const ocr = h.ocr.ok ? `OCR ready: ${h.ocr.using}` : `OCR needs setup: ${h.ocr.detail || 'missing ' + (h.ocr.missing || []).join(', ')}`;
    $id('backendHealth').textContent = `${model} · ${ocr}`;
    $id('backendHealth').className = h.ok ? 'live-ok' : 'live-error';
  } catch (error) { $id('backendHealth').textContent = error.message; }
}

function openNewCase() {
  action('New case', `<form class="live-form" onsubmit="event.preventDefault();createCase(this)">
    <label>Case name<input name="name" required maxlength="200" placeholder="People v. …"></label>
    <label>Case / docket number<input name="number" maxlength="100"></label>
    <label>Court / branch<input name="court" maxlength="200"></label>
    <button class="btn primary" type="submit">Create case</button><div class="live-error" role="alert" id="actionError"></div></form>`);
}
async function createCase(form) {
  const button = form.querySelector('button'); button.disabled = true;
  try {
    const values = new FormData(form);
    const c = await post('/workspace/cases', Object.fromEntries(values));
    await refreshWorkspace(); closeAction(); openCase(c.id);
  } catch (error) { $id('actionError').textContent = error.message; }
  finally { button.disabled = false; }
}
function openEditCaseName(caseId = STATE.currentCaseId) {
  const c = findCase(caseId); if (!c) return;
  action('Edit case name', `<form class="live-form" onsubmit="event.preventDefault();saveCaseName(this,'${c.id}')">
    <label>Case name<input name="name" required maxlength="200" value="${esc(c.name)}"></label>
    <div class="evidence-actions"><button class="btn primary" type="submit">Save changes</button><button class="btn" type="button" onclick="closeAction()">Cancel</button></div>
    <div class="live-error" role="alert" id="actionError"></div></form>`);
  $id('actionBody').querySelector('input').focus();
}
async function saveCaseName(form, caseId) {
  const name = form.elements.name.value.trim();
  if (!name) { $id('actionError').textContent = 'Case name is required'; return; }
  const buttons = form.querySelectorAll('button'); buttons.forEach(button => button.disabled = true);
  try {
    await api(`/workspace/cases/${caseId}`, {method:'PATCH', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name})});
    await refreshWorkspace(true); closeAction();
    showProcessToast('Case name updated', name);
  } catch (error) { if ($id('actionError')) $id('actionError').textContent = error.message; else fail(error); }
  finally { buttons.forEach(button => button.disabled = false); }
}
function openUpload(caseId) {
  if (!STATE.data.cases.length) { openNewCase(); return; }
  action('Add evidence', `<form class="live-form" onsubmit="event.preventDefault();uploadEvidence(this)">
    <label>Case<select name="case_id">${STATE.data.cases.map(c => `<option value="${c.id}" ${c.id === caseId ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select></label>
    <label>Evidence files<input name="files" type="file" multiple required accept=".txt,.docx,.pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp"></label>
    <p>TXT, PDF or images · up to 20 MB each. Scanned pages use English + Filipino OCR. Uploading reads text; select View → Extract facts for AI extraction.</p>
    <button class="btn primary" type="submit">Upload and read evidence</button><div role="status" id="uploadStatus"></div><div class="live-error" role="alert" id="actionError"></div></form>`);
}
async function uploadEvidence(form) {
  const button = form.querySelector('button'); button.disabled = true;
  const caseId = form.elements.case_id.value, errors = [];
  try {
    for (const file of form.elements.files.files) {
      $id('uploadStatus').textContent = `Reading ${file.name}…`;
      if (file.size > 20 * 1024 * 1024) { errors.push(`${file.name}: exceeds 20 MB`); continue; }
      const body = new FormData(); body.append('file', file);
      try { await api(`/workspace/cases/${caseId}/evidence`, {method:'POST', body}); }
      catch (error) { errors.push(`${file.name}: ${error.message}`); }
    }
    await refreshWorkspace(); openCase(caseId);
    if (errors.length) { $id('actionError').textContent = errors.join('\n'); $id('uploadStatus').textContent = 'Finished. Files with errors were not added.'; }
    else closeAction();
  } finally { button.disabled = false; }
}

function evidenceTags(e) { return [e.format, e.ocr ? 'OCR text' : 'text layer', 'searchable text', ...(e.needs_text_review ? ['review needed'] : e.reviewed_pages ? ['reviewer checked'] : [])]; }
function renderFileTags(e) { return `<div class="file-tags">${evidenceTags(e).map(t => `<span class="file-tag">${esc(t)}</span>`).join('')}</div>`; }
function evidenceRow(e, showCase) {
  const selected = selectedEvidenceIds().includes(e.exhibit);
  const caseId = showCase ? e.caseId : STATE.currentCaseId;
  return `<tr>${showCase ? '' : `<td><input type="checkbox" ${selected ? 'checked' : ''} onchange="toggleEvidenceSelection('${e.exhibit}',this.checked)" aria-label="Select ${e.exhibit}"></td>`}
    <td><span class="exhibit-tag">${e.exhibit}</span></td><td><div class="file-name">${esc(e.file)}</div><div class="file-sub">${esc(e.sub)}</div>${renderFileTags(e)}</td>
    ${showCase ? `<td>${esc(e.caseName)}</td>` : ''}<td>${esc(e.format)}</td><td>${e.needs_text_review ? 'Needs OCR review' : e.reviewed_pages ? 'Reviewed text' : 'Text ready'}</td><td><div class="evidence-actions"><button class="btn small" onclick="viewEvidence('${e.exhibit}')">View</button><button class="btn danger small" onclick="confirmEvidenceRemoval('${caseId}',${e.id})">Remove from case</button></div></td></tr>`;
}
function confirmEvidenceRemoval(caseId, docId) {
  const c = findCase(caseId), e = c?.evidence.find(e => e.id === docId);
  if (!e) return;
  if (typeof evidenceReview !== 'undefined' && evidenceReview?.doc.id === docId) {
    if (evidenceReview.dirty || evidenceReview.busy) { fail(new Error('Save or discard your text review before removing this evidence.')); return; }
    closeEvidenceModal();
  }
  action('Remove evidence from case', `<p><strong>${esc(e.exhibit)} · ${esc(e.file)}</strong></p><p>Remove this item from ${esc(c.name)}?</p>
    <p>Its comparisons and findings will leave the active case and summaries. Related whiteboard nodes and connections will be removed, and queued comparisons will be cancelled.</p>
    <p>The original file, extracted text and review history stay saved. You can restore the item from <strong>Removed evidence</strong>. A running comparison must finish first.</p>
    <div class="evidence-actions"><button class="btn" onclick="closeAction()">Keep evidence</button><button class="btn danger" onclick="removeCaseEvidence('${caseId}',${docId},this)">Remove evidence</button></div><p class="live-error" id="actionError" role="alert"></p>`);
}
async function removeCaseEvidence(caseId, docId, button) {
  button.disabled = true;
  try {
    if (pendingBoards.has(caseId)) await pendingBoards.get(caseId).promise;
    await api(`/workspace/cases/${caseId}/evidence/${docId}`, {method:'DELETE'});
    const exhibit = `EX-${String(docId).padStart(4,'0')}`;
    STATE.selectedEvidenceByCase[caseId] = (STATE.selectedEvidenceByCase[caseId] || []).filter(id => id !== exhibit);
    closeAction(); await refreshWorkspace(true);
    showProcessToast('Evidence removed from case', 'Open Removed evidence to restore it. Original files and review history are preserved.');
  } catch(error) { if ($id('actionError')) $id('actionError').textContent = error.message; else fail(error); }
  finally { button.disabled = false; }
}
async function openRemovedEvidence(caseId) {
  const c = findCase(caseId); if (!c) return;
  action('Removed evidence', '<p>Loading removed evidence…</p>');
  try {
    const items = await api(`/workspace/cases/${caseId}/removed-evidence`);
    if (!$id('actionModal').classList.contains('show')) return;
    $id('actionBody').innerHTML = `<p>Removed from ${esc(c.name)}. Original files, text revisions and reviews are retained.</p><p>Restore returns the item and its past analysis to the case. Saved whiteboard nodes return with any connections to nodes still on the board. Cancelled comparisons stay cancelled; queue a new comparison if needed.</p>
      <div class="queue-list">${items.map(e => `<div class="queue-item"><div><strong>EX-${String(e.id).padStart(4,'0')}</strong><div>${esc(e.filename)}</div><div class="file-sub">Removed ${esc(new Date(e.removed_at.replace(' ','T')+'Z').toLocaleString())}</div></div><button class="btn small" onclick="restoreCaseEvidence('${caseId}',${e.id},this)">Restore</button></div>`).join('') || '<p class="empty-note">No removed evidence in this case.</p>'}</div><p class="live-error" id="actionError" role="alert"></p>`;
  } catch(error) { $id('actionBody').textContent = error.message; }
}
async function restoreCaseEvidence(caseId, docId, button) {
  button.disabled = true;
  try {
    if (pendingBoards.has(caseId)) await pendingBoards.get(caseId).promise;
    await post(`/workspace/cases/${caseId}/evidence/${docId}/restore`);
    await refreshWorkspace(true); await openRemovedEvidence(caseId);
    showProcessToast('Evidence restored', 'The item and its saved review history are back in the case.');
  } catch(error) { if ($id('actionError')) $id('actionError').textContent = error.message; else fail(error); }
  finally { button.disabled = false; }
}
function renderCaseGrid() {
  const query = ($id('caseSearch').value || '').toLowerCase(), key = $id('caseSort').value;
  let cases = STATE.data.cases.filter(c => `${c.name} ${c.number}`.toLowerCase().includes(query));
  cases.sort((a,b) => key === 'evidence' ? b.evidence.length-a.evidence.length : key === 'flagged' ? b.flags.length-a.flags.length : String(a[key] || a.name).localeCompare(String(b[key] || b.name)));
  $id('caseGrid').innerHTML = cases.map(c => `<div class="case-card" role="button" tabindex="0" onkeydown="if(event.key==='Enter')openCase('${c.id}')" onclick="openCase('${c.id}')"><div class="cnum mono">${esc(c.number)} · ${esc(c.court)}</div><h4>${esc(c.name)}</h4><div>${c.evidence.length} evidence items · ${c.flags.length} unreviewed findings</div></div>`).join('') || '<div class="empty-note">Create a case to start adding evidence.</div>';
}
function openCase(id) {
  const c = findCase(id); if (!c) return;
  STATE.currentCaseId = id;
  $id('cdNum').textContent = `${c.number} · ${c.court}`; $id('cdName').textContent = c.name;
  $id('cdMeta').textContent = `${c.status} · ${c.team.join(', ')} · ${c.evidence.length} evidence items`;
  goTo('case-detail'); goToTab('t-evidence'); renderCaseEvidence(); renderQueue(); renderFlagged(); renderSummary();
}
function renderProcesses() {
  const jobs = STATE.data.cases.flatMap(c => c.queue.filter(q => ['queued','processing'].includes(q.status)).map(q => ({...q, caseName:c.name})));
  $id('liveProcesses').innerHTML = jobs.map(q => `<div class="activity-item">${esc(q.caseName)} · ${q.tags.join(' / ')} · ${q.status === 'queued' ? 'Queued' : 'Comparing with local model…'}</div>`).join('') || '<div class="empty-note">No background comparisons running.</div>';
  $id('liveActivity').innerHTML = STATE.auditLog.slice(0,6).map(activityEntry).join('') || '<div class="empty-note">Your saved activity will appear here.</div>';
}
async function viewEvidence(exhibit) {
  const e = findEvidence(exhibit); if (!e) return;
  $id('evidenceModalTitle').textContent = `${e.exhibit} · ${e.file}`;
  $id('evidenceModalBody').textContent = 'Loading source text…'; $id('evidenceModal').classList.add('show');
  try {
    const d = await api(`/documents/${e.id}`);
    const fileUrl = `/api/workspace/evidence/${e.id}/file`;
    $id('evidenceModalBody').innerHTML = `<a class="btn" href="${fileUrl}" target="_blank" rel="noopener">Open original file</a>
      <button class="btn primary" onclick="extractEvidence(${e.id},this)">Extract facts</button><div id="factsResult"></div>
      ${d.pages.map(p => `<h4>Page ${p.page} · ${esc(p.method)}</h4><pre class="source-quote">${esc(p.text)}</pre>`).join('')}`;
    if (d.facts_result) renderFacts($id('factsResult'), d.facts_result);
  } catch (error) { $id('evidenceModalBody').textContent = error.message; }
}
function closeEvidenceModal() { $id('evidenceModal').classList.remove('show'); }
async function extractEvidence(id, button) {
  button.disabled = true; const target = $id('factsResult'); target.textContent = 'Extracting with the local model…';
  try {
    const out = await post(`/extract/${id}`);
    if (typeof evidenceReview !== 'undefined' && evidenceReview?.doc.id === id) {
      out.stale = out.text_version !== evidenceReview.doc.text_version;
      evidenceReview.doc.facts_result = out;
    }
    renderFacts(target,out);
  } catch (error) { target.textContent = error.message; }
  finally { button.disabled = false; }
}
function renderFacts(target, out) {
  const warning = out.stale ? '<p class="source-outdated">Source text changed. These facts belong to an earlier revision. Extract facts again before using them.</p>' : '';
  target.innerHTML = `<p>${out.facts.length} verified facts · ${out.dropped_unverified} unverified quotes discarded${out.truncated ? ' · Document exceeds model input limit; only the beginning was analyzed' : ''}.</p>` + out.facts.map(f => `<div class="source-quote"><strong>p. ${f.page}</strong> · ${esc(f.confidence)} model confidence<br>${esc(f.quote)}<br>Who: ${esc(f.who)} · Where: ${esc(f.where)} · When: ${esc(f.when)}<br>${f.flags.map(esc).join(', ')}</div>`).join('');
  if (warning) target.insertAdjacentHTML('afterbegin', warning);
}
async function startCorroborationScan(c, ids) {
  const selected = c.evidence.filter(e => ids.includes(e.exhibit));
  if (selected.length < 2 || selected.length > 8) { fail(new Error('Choose 2–8 evidence items.')); return; }
  try {
    await post(`/workspace/cases/${c.id}/comparisons`, {document_ids:selected.map(e => e.id)});
    STATE.selectedEvidenceByCase[c.id] = []; await refreshWorkspace(); goToTab('t-queue');
    showProcessToast('Comparison queued', 'Each pair will be processed in order. You can keep working.');
  } catch (error) { fail(error); }
}
function renderQueue() {
  const c = findCase(STATE.currentCaseId); if (!c) return;
  $id('queueList').innerHTML = c.queue.map(q => `<div class="queue-item"><div class="qtags">${q.tags.map(t => `<span class="exhibit-tag">${t}</span>`).join('')}</div><strong>${esc(q.label)}</strong>
    <div class="queue-note">${esc(q.note)}</div>${q.stale ? '<p class="source-outdated">Outdated: source text changed. Select the evidence again to run a new comparison.</p>' : ''}${q.truncated ? '<p class="live-error">Input limit reached: only the beginning of these documents was compared.</p>' : ''}
    ${q.status === 'failed' ? `<button class="btn" onclick="retryComparison('${q.id}')">Retry</button>` : q.status === 'completed' ? `<button class="btn small" onclick="goToTab('t-flagged')">Review findings</button><button class="btn small" onclick="addQueueResultToWhiteboard('${c.id}','${q.id}')">Add to whiteboard</button>` : ''}</div>`).join('') || '<div class="empty-note">Select two evidence items to queue a comparison.</div>';
}
function openPairPrompt() {
  const c = findCase(STATE.currentCaseId); if (!c) return;
  const selected = selectedEvidenceIds();
  $id('evidenceSet').innerHTML = c.evidence.map(e => `<option value="${e.exhibit}" ${selected.includes(e.exhibit) ? 'selected' : ''}>${e.exhibit} · ${esc(e.file)}</option>`).join('');
  $id('pairHint').textContent = 'Choose 2–8 exhibits. Each distinct pair will be queued in order.';
  $id('pairModal').classList.add('show');
}
async function retryComparison(id) { try { await post(`/workspace/jobs/${id}/retry`); await refreshWorkspace(); } catch(error) { fail(error); } }
function renderFlagged() {
  const c = findCase(STATE.currentCaseId); if (!c) return;
  $id('flaggedList').innerHTML = c.findings.map((f,i) => `<div class="flag-row"><div class="flag-body"><p><strong>${esc(f.type)}</strong> · ${f.stale ? 'Outdated — rerun comparison' : esc(f.review || 'Unreviewed')}</p><p>${esc(f.text)}</p>
    <div class="flag-meta">${f.tags.join(' / ')} <button class="btn small" onclick="reviewFinding('${c.id}',${i})">Review sources</button></div></div></div>`).join('') || '<div class="empty-note">No findings yet. Completed comparisons with no overlapping claims are shown in the queue.</div>';
}
function reviewFinding(caseId, i) {
  const c = findCase(caseId), f = c.findings[i]; if (!f) return;
  STATE.reviewTarget = {caseId, jobId:f.job_id, index:f.index};
  $id('flagReviewTitle').textContent = `${f.type} · ${f.tags.join(' / ')}`;
  $id('flagReviewBody').innerHTML = `${f.stale ? '<p class="source-outdated">These quotations belong to an earlier text revision. This finding is excluded from current summaries. Run a new comparison before confirming it.</p>' : ''}<p>${esc(f.text)}</p><p>Status: ${esc(f.review || 'Unreviewed')}. Relationship suggested by the model; quotations match the saved text revision used for this comparison.</p>
    ${['a','b'].map((key,n) => `<h4>${f.tags[n]} · page ${f[key].page}</h4><blockquote class="source-quote">${esc(f[key].quote)}</blockquote><button class="btn small" onclick="viewEvidence('${f.tags[n]}')">View source document</button>`).join('')}
    <label for="flagReviewNote" style="display:block;margin:16px 0 8px">Reviewer notes</label><textarea id="flagReviewNote" style="width:100%;min-height:100px;padding:10px;font:inherit">${esc(f.note)}</textarea>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:16px"><button class="btn" onclick="saveReview(null,this)">Save note</button><button class="btn primary" ${f.stale ? 'disabled' : ''} onclick="saveReview('confirm',this)">Confirm finding</button><button class="btn" onclick="saveReview('dismiss',this)">Dismiss</button><button class="btn" onclick="addFindingToWhiteboard()">Add to whiteboard</button></div><p class="live-error" id="reviewError" role="alert"></p>`;
  $id('flagReviewModal').classList.add('show');
}
function closeFlagReviewModal() { $id('flagReviewModal').classList.remove('show'); }
async function saveReview(decision, button) {
  button.disabled = true; const t = STATE.reviewTarget;
  try {
    await post(`/workspace/jobs/${t.jobId}/links/${t.index}/review`, {decision, note:$id('flagReviewNote').value});
    await refreshWorkspace(); closeFlagReviewModal();
  } catch(error) { $id('reviewError').textContent = error.message; }
  finally { button.disabled = false; }
}
function addFindingToWhiteboard() {
  const t = STATE.reviewTarget; addQueueResultToWhiteboard(t.caseId,t.jobId); closeFlagReviewModal();
}
function renderSummary() {
  const c = findCase(STATE.currentCaseId); if (!c) return;
  $id('summaryBox').innerHTML = `<div class="section-title">Working summary · draft for lawyer review</div><p>Only confirmed findings from current text revisions are included. Source quotes and reviewer notes are included in the download.</p>${c.findings.some(f => f.stale) ? '<p class="source-outdated">Findings from earlier text revisions are excluded. Rerun their comparisons after reviewing the updated source text.</p>' : ''}
    <h4>Confirmed contradictions</h4><ul>${c.summary.contradictions.map(t => `<li>${esc(t)}</li>`).join('') || '<li>None confirmed yet.</li>'}</ul>
    <h4>Confirmed corroborations</h4><ul>${c.summary.corroborations.map(t => `<li>${esc(t)}</li>`).join('') || '<li>None confirmed yet.</li>'}</ul>
    <a class="btn primary" href="/api/workspace/cases/${c.id}/summary" download="findings.md">Download findings (.md)</a>`;
}
function renderWhiteboardIndex() {
  $id('wbGrid').innerHTML = STATE.data.cases.map(c => `<div class="wb-card" onclick="openWhiteboard('${c.id}')"><div class="wb-info"><h4>${esc(c.name)}</h4><div>${c.whiteboard.nodes.length} nodes</div></div></div>`).join('') || '<p>Create a case to open its whiteboard.</p>';
}
function openWhiteboard(caseId) {
  STATE.currentCaseId = caseId; const c = findCase(caseId); if (!c) return;
  $id('wbTitle').textContent = `${c.name} · Whiteboard`;
  $id('wbEviList').innerHTML = c.evidence.map(e => `<div class="evi-mini"><span class="exhibit-tag">${e.exhibit}</span><span>${esc(e.file)}</span><button class="add-node-btn" onclick="addEvidenceNode('${e.exhibit}')">+</button></div>`).join('');
  goTo('whiteboard-canvas'); waitForContainerSize(() => mountWhiteboardGraph(c));
}
function addEvidenceNode(exhibit) { const e = findEvidence(exhibit); if (e) addNode(exhibit,e.file); }
function saveWhiteboard(caseId) {
  const c = findCase(caseId); if (!c) return;
  const previous = pendingBoards.get(caseId);
  const board = structuredClone(c.whiteboard);
  // Queue writes so an earlier drag cannot overwrite a later edit.
  const promise = (previous?.promise || Promise.resolve()).catch(() => {}).then(() => api(`/workspace/cases/${caseId}/whiteboard`, {method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(board)}));
  pendingBoards.set(caseId,{board,promise});
  promise.then(() => { if (pendingBoards.get(caseId)?.promise === promise) pendingBoards.delete(caseId); }).catch(error => { fail(error); });
}
function addAudit() {} // Domain actions are recorded by the server rather than by UI navigation.
function renderAuditLog(filter = '') {
  $id('auditList').innerHTML = STATE.auditLog.filter(a => a.text.toLowerCase().includes(filter.toLowerCase())).map(activityEntry).join('') || '<div class="empty-note">No matching saved activity.</div>';
}
window.addEventListener('unhandledrejection', event => { event.preventDefault(); fail(event.reason instanceof Error ? event.reason : new Error(String(event.reason))); });
