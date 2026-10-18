# Uriel MVP: corroboration engine

## Integrated local application

### Version 2: presentation workflow

The original installation is preserved in the outer `Version 1 Uriel` folder;
leave that copy untouched. The working UI now opens at Cases, compares exactly
two evidence items supplied through empty source slots, shows live analysis in a focused dialog, and automatically
opens side-by-side source flags when the real model finishes. The queue screen
is removed; backend processing and saved results are retained. A prominent
lawyer-review status distinguishes unreviewed, confirmed, discarded, and outdated
findings. See the outer `PITCH_DEMO.md` for a recording walkthrough and fictional
sample files. Whiteboard and removed-evidence actions are under More case tools.
New comparisons include High, Medium or Low model confidence per relationship;
older results show Not recorded. Ratings are not measured accuracy and do not
replace lawyer review. DOCX uploads are supported; DOC must first be saved as DOCX.
Word source references are logical text sections, not printed page numbers.

On this installed Windows workspace, double-click **Uriel.exe** in the outer
project folder. It starts Uriel on your connected home Wi-Fi or Ethernet IPv4 address, opens your browser, and provides **Open workspace**
and **Stop server** buttons. Closing its window gracefully stops a server it
started; an already-running server is reused and left running. Keep the executable
beside the nested project folder. It requires the existing Python environment,
Ollama/model, and OCR installation; it is not a standalone installer. Other devices
on the same home network use the address shown in its window.
It prefers Wi-Fi, binds only the chosen home address, and excludes VPN adapters. The helper
`scripts/enable-lan.ps1 -InterfaceAlias 'Wi-Fi'` configures a narrow Windows firewall rule when run by an
administrator. See the
outer `START_URIEL.md` for details and rebuilding instructions.

The EXE serves Uriel at the home-network address displayed in its window. The PowerShell
launcher defaults to **http://127.0.0.1:8000** for access on this computer only.
Read the startup notice, acknowledge it, and create a case. In **Corroborate**,
upload a file into each source slot or choose existing case evidence, then press
**Corroborate these sources**. Past results are under **Comparison history**.
Review findings side by side after analysis
against the quoted source pages, save notes, confirm/dismiss findings, and download
the confirmed findings as Markdown. Case whiteboards, original files, extracted
facts, comparisons, reviews, and audit activity persist on disk.

### Startup terms and privacy notice

On each fresh page load, review the startup notice and check its acknowledgment
before opening the workspace. **Leave workspace** keeps case data unloaded through
the normal entry flow. The full notice expands on the page and has a printable
copy at `/terms.html`, also linked from Settings → Privacy. Operator and contact
details are explicit MVP placeholders. Replace them before real-data use.

This is a frontend acknowledgment, not authentication, consent from people named
in evidence, or a compliance certification. Reachable APIs remain unprotected.
Use fictional or properly de-identified evaluation data until appropriate legal
authority and security safeguards are established. See the outer
`PRIVACY_AND_TERMS_RESEARCH.md` for primary sources, code findings, and priorities.

Full text is maintained in `frontend/notice-content.html`; the summary and version
are in `scripts/build_frontend.py`. Rebuild after changes. No acknowledgment
identity, timestamp, or IP tracking was added. External Google Fonts requests
were removed from the generated interface; system font fallbacks are used.

### Editing a case name

Open a case and choose **Edit case name**, enter the new name (1–200 characters),
then choose **Save changes**. The saved name updates throughout the workspace and
future summary exports. Evidence, findings, reviews and whiteboard data stay with
the same case. Choose **Cancel** to discard the edit. Renames appear in activity.

### Removing evidence from a case

Choose **Remove from case** next to an evidence item, then confirm **Remove evidence**.
The item leaves the case, Evidence Store and active counts. Comparisons and findings
that depend on it leave the active case and findings summary. Related whiteboard
nodes/connections are removed, and queued comparisons involving the item are cancelled.
A running comparison must finish before the item can be removed.

Removal is reversible: the original file, extracted text, text revisions, saved
comparisons and review notes remain on disk. Open the case's **Removed evidence**
button and choose **Restore** to return an item. Saved whiteboard nodes and edges are
restored when the other endpoints still exist. Cancelled comparisons stay cancelled;
select evidence and queue a new comparison when needed. Removing evidence does not
permanently delete its files.

### OCR review and accuracy checks

1. Open a case and choose **View** on an evidence item. The viewer shows the original
   page beside the saved text. PDF image previews are rendered at 300 DPI; uploaded
   images retain their original resolution.
2. New scanned uploads use 300-DPI PDF rendering, EXIF orientation, a white background
   for transparency, contrast normalization, and conservative small-angle deskewing.
   Original files are unchanged. These operations can help particular scans but do
   not guarantee improved recognition on every document.
3. For an older upload, choose **Run improved OCR**. This adds a separate OCR revision
   with word scores. It does not erase earlier OCR or reviewer corrections; the new
   OCR becomes the active text and needs review again.
4. Expand **Show unedited OCR from the latest run**. Words scoring below 70 are
   highlighted, and numbers / common negatives are underlined as review hints.
   Tesseract scores are not calibrated accuracy probabilities; high-scoring words
   can be wrong too. Check names, dates, times, amounts, and negation against the scan.
5. Correct **Text to use for analysis**, enter a review note, check the confirmation
   box, and choose **Save reviewed text**. The saved revision becomes the text used
   by future extraction and comparison. **Text history** retains previous text and
   notes; the original OCR and uploaded file remain intact. Unsaved edits are guarded
   against accidental modal closing and page switching.
6. After saving or rerunning OCR, re-extract facts and rerun comparisons. Existing
   results are marked outdated. Outdated comparisons cannot be newly confirmed and
   do not contribute to current findings summaries, even if previously confirmed.
   This preserves historical results without presenting them as analysis of new text.

Text revisions are append-only records in `page_versions` in the local SQLite
database. Concurrent reviews use a revision check; a stale editor cannot overwrite
a newer page. This is a local history, not an authenticated or tamper-proof audit.

Measure recognition against checked reference transcriptions:

```powershell
.venv\Scripts\python.exe scripts\benchmark_ocr.py data\ocr_benchmark\manifest.json --output data\qa\ocr-benchmark.json
```

The tool compares the previous 200-DPI grayscale pipeline with the new pipeline,
reporting character error rate, word error rate, and missing critical strings.
Whitespace is normalized; punctuation and case count as errors. Error rates may
exceed 100% when OCR inserts many extra characters/words.

The bundled manifest contains only two fictional English fixtures. Their current
baseline and updated error rates are equal; one `I`/`|` confusion remains. These are
regression checks, not a product accuracy estimate. Add representative English,
Filipino, and mixed-language scans with independently checked `.txt` references
before making accuracy claims. Each manifest entry has `input`, `reference`, an
optional `label`, and optional `critical_terms`, with file paths relative to the manifest.

Configuration: `URIEL_OCR_DPI` (default 300), `URIEL_OCR_PREPROCESS` (1 or 0),
`URIEL_OCR_LOW_CONFIDENCE` (default 70). Changing settings affects new OCR runs,
not saved results. The faster language models are unchanged; `tessdata_best` can
be evaluated separately with `URIEL_TESSDATA_DIR` before adopting it.

From the outer project directory on this Windows computer:

```powershell
.\start.ps1
```

Or from this directory:

```powershell
.\scripts\start.ps1
# Optional different local port:
.\scripts\start.ps1 -Port 8001
```

The launcher uses `.venv\Scripts\python.exe`, starts the installed Ollama service
when needed, and binds the application to **127.0.0.1**. Stop the app with Ctrl+C.
The included fictional documents in `data/sample_case`, `data/hard_case`, and
`data/sample_scans` can be uploaded through the interface. The original rich UI's
sample cases and scripted confidence scores are excluded from the live application.

### Fresh installation

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.\scripts\setup-ocr.ps1
ollama pull qwen2.5:7b
.\scripts\start.ps1
```

Tesseract is installed using `UB-Mannheim.TesseractOCR`. The setup helper downloads
the official `eng` and `fil` trained data to `.tools/tessdata`. The app discovers
Tesseract in Program Files even when it has not been added to PATH. It sets the
language-data directory for its own OCR process, so no machine-wide PATH or
language setting changes are needed. Health status shows the languages actually in
use and reports missing languages. Override paths with `URIEL_TESSERACT_CMD` and
`URIEL_TESSDATA_DIR` if your installation differs.

### Implemented scope and limits

- TXT, text PDFs, scanned PDFs, and common images (20 MB per upload); English +
  Filipino OCR. Audio, video, DOCX, spreadsheets, and forensic images are not
  processed in this MVP.
- Local Ollama/Qwen performs fact extraction and pairwise document comparison.
  The model selects numbered source passages; the server attaches their original
  text and page, preserving OCR spelling. Unknown references and quotes that
  cannot be located on a source page are discarded. This verifies
  provenance, not the correctness of the model's interpretation. No fabricated
  numeric comparison confidence is displayed.
- Only confirmed relationships enter the working summary. Confirmed and dismissed
  findings remain accessible for review. Source quotes and reviewer notes are
  included in exported findings.
- Select 2–8 documents; the server creates each distinct pair. A single worker
  processes them in sequence. Failed jobs can be retried. Queued/interrupted jobs
  resume after restarting. Run one Uvicorn worker for this local queue.
- Each document is limited to `URIEL_MAX_DOC_CHARS` (default 12,000 characters) per
  model request. Results report when the input was truncated. Whole-document OCR
  text remains available in the evidence viewer.
- Firm sign-in,
  permissions, encryption, notifications and regulatory audit controls remain
  outside the MVP. The local activity log is not a tamper-proof custody system.

### Files and development

- `../Uriel/` retains the original supplied UI assets and product documentation.
- `scripts/build_frontend.py` generates `frontend/index.html` and
  `frontend/uriel-app.js` from those assets, removing embedded demo data and
  simulations. `frontend/live.js` contains the live API integration. Rebuild with
  `.venv\Scripts\python.exe scripts/build_frontend.py` after changing the original
  assets. Generated files are already included, so rebuilding is not needed to run.
- `uriel/workspace.py` provides case/evidence storage, the queue, reviews,
  whiteboards, activity, and summary export under `/api/workspace`.
- Local records: `data/uriel.db`; original evidence: `data/uploads/`. Back up both
  together. Override the data directory with `URIEL_DATA`.
- The original `/cases/*` rules pipeline remains available separately. It is not
  the source of the live workspace's case records.

Validation:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check frontend/live.js
node --check frontend/uriel-app.js
```

Queue tests use a controlled model server; OCR tests use the installed Tesseract.
Real model quality requires separate evaluation on lawyer-reviewed examples.

---

Reads the documents of one case, pulls out claims (who was where, when), compares
them across documents, and flags what supports or contradicts what, with the exact
quote and page for every result. It never decides who is telling the truth.

## Run it

```bash
pip install -r requirements.txt

python3 scripts/run_eval.py                     # score the engine on the sample case
python3 scripts/run_eval.py data/hard_case      # a case the rule-based extractor fails on
python3 -m unittest discover -s tests -v        # tests

uvicorn uriel.api:app --reload                  # API at http://127.0.0.1:8000/docs
```

API flow: `PUT /cases/{id}/config` -> `POST /cases/{id}/documents` (one per file) ->
`POST /cases/{id}/analyze?extractor=rules|llm` -> `GET /cases/{id}/results` ->
`POST /cases/{id}/links/{link_id}/review` with `{"decision": "confirm" | "dismiss"}`.

## Connected stack (start here)

```
Browser (frontend/*.html)  ->  FastAPI (uriel/api.py)
   /api/documents        upload -> ingest.py -> OCR (ocr.py) if scanned -> SQLite (store.py)
   /api/extract/{id}     ONE file  -> facts.py        -> Ollama + Qwen (ollama.py)
   /api/corroborate      TWO files -> corroborate.py  -> Ollama + Qwen
   /api/health           checks Ollama, the model, and Tesseract
```

Setup:
```bash
# 1. Ollama + Qwen  (https://ollama.com)
ollama pull qwen2.5:7b                  # or any Qwen tag; then: export URIEL_OLLAMA_MODEL=<tag>
# 2. OCR: Tesseract binary + Filipino data
#    Windows: installer from github.com/UB-Mannheim/tesseract (tick Filipino) | Mac: brew install tesseract tesseract-lang
#    Ubuntu: sudo apt install tesseract-ocr tesseract-ocr-eng tesseract-ocr-fil
# 3. Python
pip install -r requirements.txt
uvicorn uriel.api:app --reload          # open http://127.0.0.1:8000 and check /api/health
```
The integrated HTML screens in `frontend/` call the `/api` routes with `fetch`.
Env vars: `URIEL_OLLAMA_URL`, `URIEL_OLLAMA_MODEL`, `URIEL_OCR_LANGS`, `URIEL_MAX_DOC_CHARS` (see `uriel/settings.py`).

Where to add the real logic later: prompts and flag rules in `facts.py`; the comparison prompt in `corroborate.py`;
OCR cleanup in `ocr.py`; storage in `store.py`. Scanned test files: `python scripts/make_scans.py <txt> <outdir>`.

## How the older rules pipeline works

| Stage | File | AI or code |
|---|---|---|
| Load documents into pages (txt, text-layer PDF) | `parsing.py` | code |
| Pull out claims: subject, place, quote | `extract_rules.py` or `extract_llm.py` | rules, or language model |
| Check every quote exists on its page; drop it if not | `extract_llm.py` | code |
| Resolve names and places from the case's lookup tables | `resolve.py` | code |
| Normalize times | `normalize.py` | code |
| Compare claim pairs, flag supports / contradicts / partial | `compare.py` | code |
| Status: contested, corroborated (2+ independent declarants), uncorroborated | `pipeline.py` | code |

Document header (first lines of each file): `DOCUMENT:`, `DECLARANT:`, `ROLE:`.
Case config (`case.json`): the event date, people with aliases, places with keywords.

## Use your own language model

Any OpenAI-compatible server works (Ollama, vLLM, LiteLLM):

```bash
export URIEL_LLM_BASE_URL=http://localhost:11434/v1   # Ollama default
export URIEL_LLM_MODEL=<model name your server exposes>
python3 scripts/run_eval.py data/sample_case llm
```

The model only returns JSON. Code throws away any claim whose quote is not on the page.
Use only public or invented documents with a model you do not control.

## What the numbers mean (read before putting them in a pitch)

- `sample_case` scores 1.0 because the documents were written to match the rules. That is
  a check that the plumbing works, not a measure of accuracy.
- `hard_case` scores 0.0 with the rule-based extractor. That is the honest picture: it only
  understands digit clock times and named places.
- Real accuracy numbers need cases you did not write for the engine, with an answer key
  checked by a lawyer. Run the language-model extractor on those and report the failures too.

## Older rules pipeline limits

1. **Time parsing is digits only.** "9 o'clock", "nine in the evening" and "alas-nuwebe ng gabi"
   are missed, and a claim is dropped if its time cannot be parsed. Fix: add word-number and
   Filipino hour parsing, or let the model return HH:MM and range-check it in code.
2. **Only place and time conflicts.** No amounts, actions, or who-did-what comparison yet.
3. **Independence is "different declarant".** It does not detect one witness repeating another.
4. **Same-person subject only.** Each claim has one subject; sentences naming several people keep the first.
5. **OCR is basic.** Skewed, faded or handwritten pages may need cleanup. The integrated app has been tested with English + Filipino language data; accuracy on representative Filipino documents still needs evaluation.
6. **No firm login or encryption.** The integrated app has a local activity log and restricted development CORS. Production access and custody controls remain future work.
7. **Documents in `data/` are fictional.** Have a lawyer or your mentor check any legal framing.
