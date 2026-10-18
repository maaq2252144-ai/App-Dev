/* Review original pages and save separate text revisions. */
let evidenceReview = null, evidenceRequest = 0;
async function viewEvidence(exhibit) {
  if (evidenceReview?.dirty) { evidenceMessage('Save or discard edits before opening another document.'); return; }
  const e=findEvidence(exhibit); if(!e)return;
  const request=++evidenceRequest;
  $id('evidenceModalTitle').textContent=`${e.exhibit} · ${e.file}`;
  $id('evidenceModal').querySelector('.modal').classList.add('ocr-review-modal');
  $id('evidenceModalBody').textContent='Loading evidence for text review…';
  $id('evidenceModal').classList.add('show');
  try {
    const doc=await api(`/documents/${e.id}`); if(request!==evidenceRequest)return;
    evidenceReview={doc,page:doc.pages[0].page,dirty:false,busy:false}; renderEvidenceReview();
  }catch(error){$id('evidenceModalBody').textContent=error.message;}
}
function evidenceMessage(text){if($id('textReviewMessage'))$id('textReviewMessage').textContent=text;}
function confidencePassage(page){
  if(!page.words?.length)return `<pre>${esc(page.ocr_text)}</pre>`;
  let previous='',html='';
  for(const word of page.words){
    const line=word.line.join(':'); if(previous&&previous!==line)html+='<br>';
    const critical=/\d/.test(word.text)||/^(not|no|never|hindi|wala|huwag)[.,:;!?]?$/i.test(word.text);
    const classes=[word.uncertain?'ocr-uncertain':'',critical?'ocr-critical':''].filter(Boolean).join(' ');
    html+=`<span class="${classes}" title="Tesseract recognition score: ${esc(word.confidence)} / 100; not a probability of correctness">${esc(word.text)}</span> `;
    previous=line;
  }return html;
}
function renderEvidenceReview(){
  const s=evidenceReview,d=s.doc,p=d.pages.find(p=>p.page===s.page),image=fileExtension(d.filename)!=='txt',meta=p.ocr;
  $id('evidenceModalBody').innerHTML=`<div class="ocr-toolbar">
    <a class="btn" href="/api/workspace/evidence/${d.id}/file" target="_blank" rel="noopener">Open original file</a>
    <label>Page <select id="reviewPageNumber" onchange="switchEvidencePage(this.value)">${d.pages.map(page=>`<option value="${page.page}" ${page.page===p.page?'selected':''}>${page.page}</option>`).join('')}</select></label>
    <span class="file-sub">${p.reviewed?'Reviewer checked':'Needs text review'} · revision ${p.revision} · ${esc(p.method)}</span>
    ${image?'<button class="btn" id="rerunOcrButton" onclick="rerunPageOcr()">Run improved OCR</button>':''}
    <button class="btn primary" id="extractReviewedFacts" onclick="extractEvidence(${d.id},this)">Extract facts</button>
    </div><p class="file-sub">Analysis uses the latest saved text revision. Original files and earlier text are preserved. Text changes make earlier facts and comparisons outdated.</p>
    <div class="ocr-review-grid"><section class="ocr-source-pane"><h4>Original page ${p.page}</h4>
    ${image?`<div class="ocr-image-scroll"><img src="/api/workspace/evidence/${d.id}/pages/${p.page}/image" alt="Original evidence, page ${p.page}" loading="lazy"></div>`:`<pre class="source-quote">${esc(p.original_text)}</pre>`}
    <a href="/api/workspace/evidence/${d.id}/file" target="_blank" rel="noopener">Open the original at full size</a></section>
    <section class="ocr-text-pane"><h4>OCR and text review</h4>
    ${meta?`<p class="file-sub">${esc(meta.languages)} · ${meta.render_dpi?meta.render_dpi+' DPI PDF render · ':''}${meta.preprocessed?'image cleanup enabled':'original image'} · rotation ${meta.deskew_degrees}° · ${meta.uncertain_words} uncertain word(s)</p>`:`<p class="file-sub">${p.method==='ocr'?'Confidence details are unavailable for this older upload. Run improved OCR to generate them.':'Text was read from the document directly.'}</p>`}
    <p class="ocr-legend"><span class="ocr-uncertain">Uncertain recognition</span><span class="ocr-critical">Numbers / negatives to check</span></p>
    <p class="file-sub">Highlights are review hints; unmarked words can also be wrong. Check names, dates, times, amounts and words such as “not” or “hindi.”</p>
    <details><summary>Show unedited OCR from the latest run</summary><div class="ocr-recognition">${confidencePassage(p)}</div></details>
    <form class="ocr-correction-form" onsubmit="event.preventDefault();savePageText()">
    <label for="reviewedPageText">Text to use for analysis</label><textarea id="reviewedPageText" required oninput="markTextDirty()">${esc(p.text)}</textarea>
    <label for="textReviewNote">Review note</label><input id="textReviewNote" required maxlength="2000" oninput="markTextDirty()" placeholder="Describe corrections, or note that you checked the text against the original">
    <label class="ocr-attestation"><input id="textReviewChecked" type="checkbox" required onchange="markTextDirty()"> I compared this page with the original, including important names, numbers and negatives.</label>
    <div class="ocr-toolbar"><button class="btn primary" id="saveReviewedText" type="submit">Save reviewed text</button><button class="btn" type="button" onclick="discardTextEdits()">Discard unsaved edits</button><button class="btn" type="button" onclick="showPageHistory()">Text history</button></div></form>
    <p id="textReviewMessage" role="status"></p><div id="textReviewHistory"></div></section></div><section id="factsResult"></section>`;
  if(d.facts_result)renderFacts($id('factsResult'),d.facts_result);
}
function markTextDirty(){
  if(!evidenceReview||evidenceReview.busy)return;
  const p=evidenceReview.doc.pages.find(p=>p.page===evidenceReview.page);
  evidenceReview.dirty=$id('reviewedPageText').value!==p.text || Boolean($id('textReviewNote').value.trim()) || $id('textReviewChecked').checked;
  $id('extractReviewedFacts').disabled=evidenceReview.dirty;
  if($id('rerunOcrButton'))$id('rerunOcrButton').disabled=evidenceReview.dirty;
  evidenceMessage(evidenceReview.dirty?'Unsaved edits. Save reviewed text before extracting facts.':'');
}
function switchEvidencePage(number){
  if(evidenceReview.dirty||evidenceReview.busy){$id('reviewPageNumber').value=evidenceReview.page;evidenceMessage('Save or discard edits before switching pages.');return;}
  evidenceReview.page=Number(number);renderEvidenceReview();
}
function discardTextEdits(){if(evidenceReview.busy)return;evidenceReview.dirty=false;renderEvidenceReview();}
function closeEvidenceModal(){
  if(evidenceReview?.dirty||evidenceReview?.busy){evidenceMessage('Save or discard edits, or wait for the operation before closing.');return;}
  evidenceRequest++;evidenceReview=null;$id('evidenceModal').classList.remove('show');
  $id('evidenceModal').querySelector('.modal').classList.remove('ocr-review-modal');
}
function setTextReviewBusy(busy){evidenceReview.busy=busy;for(const c of $id('evidenceModalBody').querySelectorAll('button,input,textarea,select'))c.disabled=busy;}
async function savePageText(){
  const s=evidenceReview,p=s.doc.pages.find(p=>p.page===s.page);
  const payload={text:$id('reviewedPageText').value,base_revision:p.revision,note:$id('textReviewNote').value};
  setTextReviewBusy(true);evidenceMessage('Saving a separate reviewed text revision…');
  try{const d=await post(`/workspace/evidence/${s.doc.id}/pages/${p.page}/review`,payload);finishTextRevision(s,d,'Reviewed text saved. Re-extract facts and rerun earlier comparisons to use this revision.');await refreshWorkspace();}
  catch(error){setTextReviewBusy(false);markTextDirty();evidenceMessage(error.message);}
}
function finishTextRevision(s,d,message){
  d.facts_result=s.doc.facts_result;if(d.facts_result)d.facts_result.stale=true;
  s.doc=d;s.dirty=false;s.busy=false;renderEvidenceReview();evidenceMessage(message);
}
async function rerunPageOcr(){
  const s=evidenceReview;if(s.dirty){evidenceMessage('Save or discard edits first.');return;}
  const p=s.doc.pages.find(p=>p.page===s.page);setTextReviewBusy(true);
  evidenceMessage('Reading the original with improved OCR. Previous revisions will remain in text history…');
  try{const d=await post(`/workspace/evidence/${s.doc.id}/pages/${p.page}/ocr`,{base_revision:p.revision});finishTextRevision(s,d,'New OCR revision saved. Compare it with the original before marking it reviewed.');await refreshWorkspace();}
  catch(error){setTextReviewBusy(false);evidenceMessage(error.message);}
}
async function showPageHistory(){
  const s=evidenceReview,number=s.page;
  try{const out=await api(`/workspace/evidence/${s.doc.id}/pages/${number}/history`);if(evidenceReview!==s||s.page!==number)return;
    $id('textReviewHistory').innerHTML='<h4>Preserved text history</h4>'+out.versions.map(v=>`<details><summary>Revision ${v.id} · ${v.kind==='review'?'Reviewer text':'OCR run'} · ${esc(v.created)} UTC</summary><p>${esc(v.note)}</p><pre>${esc(v.text)}</pre></details>`).join('')+`<details><summary>Original text from first upload</summary><pre>${esc(out.original_text)}</pre></details>`;
  }catch(error){evidenceMessage(error.message);}
}
window.addEventListener('beforeunload',event=>{if(evidenceReview?.dirty){event.preventDefault();event.returnValue='';}});
