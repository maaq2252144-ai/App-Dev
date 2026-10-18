"""Keep the supplied Uriel visual assets; replace prototype data and simulations."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT.parent / "Uriel"
DEST = ROOT / "frontend"


def cut(text, start, end):
    a, b = text.index(start), text.index(end, text.index(start))
    return text[:a] + text[b:]


def build():
    DEST.mkdir(exist_ok=True)
    js = (SOURCE / "uriel-app.js").read_text(encoding="utf-8")
    js = cut(js, "const EMBEDDED_DATA =", "  const STATE =")
    js = re.sub(r"auditLog: \[.*?\],", "auditLog: [],", js, count=1, flags=re.S)
    js = cut(js, "  // Case/evidence data is embedded", "  async function enterApp")
    js = "const dataReady = Promise.resolve();\n" + js
    js = cut(js, "  function renderQueue()", "  function showProcessToast")
    js = cut(js, "  // Scripted results", "  function submitEvidencePair")
    js = cut(js, "  function startCorroborationScan", "  function ensureWhiteboardEvidenceNode")
    js = cut(js, "  function renderSummary()", "  // ---- evidence store ----")
    # Persist real interactions in the graph, including drag-only changes.
    js = js.replace("const id = 'n' + (STATE.nodeCounter++);", "const id = 'n-' + crypto.randomUUID();")
    # Saved manual positions must not be overwritten by an automatic layout on reload.
    js = js.replace("runWhiteboardSimulation(graph, 130, renderer);", "syncWhiteboardBounds(renderer, graph);")
    js = js.replace("runWhiteboardSimulation(graph, 100, STATE.sigmaRenderer);", "syncWhiteboardBounds(STATE.sigmaRenderer, graph);")
    js = js.replace("x: (n.x || 0) / 60 + Math.cos(i) * 0.4,", "x: (n.x || 0) / 60,")
    js = js.replace("y: (n.y || 0) / 60 + Math.sin(i) * 0.4,", "y: (n.y || 0) / 60,")
    js = js.replace("allowInvalidContainer: true,", "allowInvalidContainer: true,\n        stagePadding: 80,")
    js = js.replace('No evidence matches. Try searching by exhibit, file name, or generated tags like timestamped video.',
                    'No evidence found. Add a TXT, PDF or image, or adjust your search.')
    js = js.replace("function endDrag(){", "function endDrag(){\n      if(draggedNode && dragMoved) saveWhiteboard(STATE.currentCaseId);")
    js = js.replace("if(!exists) c.whiteboard.connections.push([source, target]);",
                    "if(!exists) c.whiteboard.connections.push([source, target]);\n    saveWhiteboard(c.id);")
    js = js.replace("if(c) c.whiteboard.connections = [];", "if(c){ c.whiteboard.connections = []; saveWhiteboard(c.id); }")
    js = js.replace("addAudit(`Added ${exhibit} to the whiteboard`);", "saveWhiteboard(c.id);")
    js = js.replace("addAudit(`Deleted ${label} from the whiteboard`);", "saveWhiteboard(c.id);")
    js = js.replace("renderWhiteboardIndex();\n    showProcessToast('Whiteboard updated'", "saveWhiteboard(c.id);\n    renderWhiteboardIndex();\n    showProcessToast('Whiteboard updated'")
    (DEST / "uriel-app.js").write_text(js, encoding="utf-8")

    html = (SOURCE / "uriel-app.html").read_text(encoding="utf-8")
    # Keep startup disclosure entirely local, including its fonts and full text.
    html = re.sub(r'<link[^>]+href="https://fonts\.googleapis\.com[^"]*"[^>]*>\s*', '', html)
    notice_copy = (DEST / 'notice-content.html').read_text(encoding='utf-8')
    notice_version = 'Version 1.0 · 16 October 2026'
    startup = '''<div id="screen-login">
      <main class="login-card notice-card" aria-labelledby="noticeTitle">
        <div class="notice-brand"><div><h1>Uriel</h1><div class="sub">EVIDENCE CORROBORATION PLATFORM</div></div></div>
        <h2 id="noticeTitle">Before you open the workspace</h2>
        <p class="notice-version">Terms of use &amp; privacy notice · ''' + notice_version + '''</p>
        <p class="notice-intro">Case evidence can reveal deeply personal information. Please review how this experimental MVP handles it before continuing.</p>
        <div class="notice-warning"><strong>Evaluation use — use fictional or de-identified evidence.</strong><p>This MVP has no sign-in, case permissions, built-in HTTPS, or application-managed evidence encryption. Anyone who can reach the server can access or change its data. This notice is not a security control.</p></div>
        <div class="notice-points">
          <div><strong>Upload only what you are authorized to use</strong><p>Have a lawful basis and protect client confidentiality. Your acknowledgment is not consent from people named in evidence.</p></div>
          <div><strong>Know where your evidence goes</strong><p>Files and records stay on the server computer. AI requests send document text to its configured model service, local by default.</p></div>
          <div><strong>Check every finding against the source</strong><p>OCR and AI can be wrong or incomplete. Results require human review and are not legal advice or a decision about a person's rights.</p></div>
          <div><strong>Removing evidence does not erase it</strong><p>Files, revisions, and past analysis remain saved. The operator must manage retention, backups, and lawful disposal.</p></div>
        </div>
        <details class="notice-details"><summary>Read full terms &amp; privacy notice</summary>
          <div class="notice-copy-scroll" role="region" aria-label="Full notice text" tabindex="0">''' + notice_copy + '''</div>
        </details>
        <p class="notice-foot">MVP placeholders: [Operator / organization name] · [Privacy contact email]. Replace before real-data use. <a href="terms.html" target="_blank" rel="noopener noreferrer">Open printable notice</a>.</p>
        <form id="noticeForm" onsubmit="event.preventDefault();enterApp()">
          <label class="notice-ack"><input type="checkbox" id="noticeAcknowledgment" required onchange="updateNoticeAcknowledgment()"><span>I have read the notice and understand the data-handling limitations and my responsibility to use Uriel lawfully.</span></label>
          <div class="notice-actions"><button id="openWorkspace" class="btn primary" type="submit" disabled>Acknowledge &amp; open workspace</button><button class="btn" type="button" onclick="declineStartupNotice()">Leave workspace</button></div>
        </form>
        <div id="noticeDeclined" hidden role="status"><p>The workspace has not been opened. You can close this tab or review the notice again.</p><button id="reviewNotice" class="btn" onclick="reviewStartupNotice()">Review notice</button></div>
        <p class="live-error" id="entryError" role="alert"></p>
        <p class="notice-foot">Acknowledgment only · no waiver of rights · requested on each fresh page load</p>
      </main>
    </div>
    '''
    html = re.sub(r'<div id="screen-login">.*?(?=<!-- =+)', lambda _: startup, html, count=1, flags=re.S)
    html = re.sub(r'<div class="login-foot">.*?</div>', '<div class="login-foot">Local MVP · saved on this computer · no firm sign-in yet</div>', html, count=1)
    html = re.sub(r'<div class="drawer-foot">.*?</div>', '<div class="drawer-foot">Local reviewer<br>Uriel MVP</div>', html, count=1, flags=re.S)
    html = html.replace('Welcome back, Macki', 'Your evidence workspace')
    html = html.replace('<h2 id="cdName"></h2>', '<div class="case-name-row"><h2 id="cdName"></h2><button class="btn small" onclick="openEditCaseName(STATE.currentCaseId)">Edit case name</button></div>')
    html = re.sub(r'<div class="toggle-row"><div><div class="tt">Compact evidence tables</div>.*?</button></div>', '', html, flags=re.S)
    html = html.replace('<div class="avatar">SG</div>', '<div class="avatar">UR</div>')
    html = html.replace('<button class="btn small">＋ New</button>', '<button class="btn small" onclick="openNewCase()">＋ New case</button>')
    html = html.replace('<button class="btn gold">＋ New case</button>', '<button class="btn gold" onclick="openNewCase()">＋ New case</button>')
    html = html.replace('<button class="btn gold">＋ Add evidence</button>', '<button class="btn gold" onclick="openUpload(STATE.currentCaseId)">＋ Add evidence</button>')
    html = html.replace('<button class="btn" onclick="corroborateSelectedEvidence()">Corroborate selected</button>',
                        '<button class="btn" onclick="openRemovedEvidence(STATE.currentCaseId)">Removed evidence</button><button class="btn" onclick="corroborateSelectedEvidence()">Corroborate selected</button>')
    html = cut(html, '          <div class="proc-row">', '        </div>\n        <div class="card"')
    html = html.replace('<div class="section-title">Ongoing processes</div>', '<div class="section-title">Ongoing processes</div><div id="liveProcesses"></div>')
    html = cut(html, '          <div class="activity-item">', '        </div>\n      </div>\n    </section>')
    html = html.replace('<div class="section-title">Recent activity</div>', '<div class="section-title">Recent activity</div><div id="liveActivity"></div>')
    # Retain the existing settings navigation and appearance panel. Replace mock administrative controls.
    for panel in ('account', 'security', 'notif', 'firm', 'privacy'):
        pattern = r'(<div class="settings-panel(?: active)?" id="s-' + panel + r'">).*?(?=          <div class="settings-panel)'
        message = '<h3>Local MVP</h3><p>Firm accounts, permissions, notifications and retention policies are not configured in this local workspace.</p>'
        if panel == 'privacy':
            message = '<h3>Local data</h3><p>Case records and findings are saved in SQLite. Original evidence stays in data/uploads. This MVP has no authentication, case permissions, application-managed encryption, or built-in HTTPS.</p><p><a href="terms.html" target="_blank" rel="noopener noreferrer">Read terms of use &amp; privacy notice</a></p>'
        html = re.sub(pattern, lambda m: m[1] + message + '</div>\n', html, count=1, flags=re.S)
    html = html.replace('Choose two or more exhibits from this case. Uriel will queue a group comparison and surface corroborating or conflicting claims.',
                        'Choose 2–8 exhibits. Uriel queues each pair and verifies quoted text against both source documents.')
    # Version 2: comparison is a guided interaction rather than a queue screen.
    html = re.sub(r'\s*<button class="tab-btn" data-tab="t-queue">.*?</button>', '', html)
    html = re.sub(r'\s*<div class="tab-panel" id="t-queue">.*?(?=\s*<div class="tab-panel" id="t-flagged">)', '', html, count=1, flags=re.S)
    html = html.replace('>Flagged evidence</button>', '>Corroborate</button>')
    html = html.replace('>Findings summary</button>', '>Confirmed findings</button>')
    html = html.replace('<button class="btn" onclick="corroborateSelectedEvidence()">Corroborate selected</button>', '')
    html = html.replace('<button class="btn" onclick="openRemovedEvidence(STATE.currentCaseId)">Removed evidence</button>', '')
    html = html.replace('<button class="btn" onclick="openWhiteboard(STATE.currentCaseId)">Open case whiteboard</button>', '<details class="case-tools"><summary class="btn">More case tools</summary><div><button class="btn" onclick="openWhiteboard(STATE.currentCaseId)">Open case whiteboard</button><button class="btn" onclick="openRemovedEvidence(STATE.currentCaseId)">Removed evidence</button></div></details>')
    html = html.replace('<button class="btn primary" onclick="goToTab(\'t-summary\')">Summarize findings</button>', '')
    html = html.replace('<div class="tab-panel active" id="t-evidence">', '<div class="tab-panel active" id="t-evidence"><div id="comparisonLaunch"></div>')
    html = html.replace('<section class="screen" id="screen-cases">', '<section class="screen" id="screen-cases"><div class="showcase-intro"><span class="section-title">Evidence → comparison → lawyer review</span><h2>See where the evidence differs.</h2><p>Open a case, choose two sources, and review their claims side by side.</p></div>')
    html = html.replace('<script src="uriel-app.js"></script>', '<script src="uriel-app.js"></script>\n<script src="startup-notice.js"></script>\n<script src="live.js"></script>\n<script src="ocr-review.js"></script>\n<script src="showcase.js"></script>')
    html = html.replace('</head>', '<link rel="stylesheet" href="ocr-review.css"><link rel="stylesheet" href="startup-notice.css"><link rel="stylesheet" href="showcase.css"></head>')
    html = html.replace('</head>', '''<style>
      .source-quote{white-space:pre-wrap;overflow-wrap:anywhere;padding:14px;background:var(--greige);border-left:3px solid var(--gold);margin:10px 0}
      .live-form{display:grid;gap:14px}.live-form input,.live-form select{width:100%;padding:10px;font:inherit}
      .evidence-actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.btn:disabled{opacity:.55;cursor:wait}
      .case-name-row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.case-name-row h2{overflow-wrap:anywhere;min-width:0}
      html[data-theme="dark"] .btn.danger{color:#FFB4BC;border-color:#9F5260}
      #backendHealth{padding:12px 18px;border-bottom:1px solid var(--line);font-size:13px;overflow-wrap:anywhere}
      .live-error{color:#a12b37}.live-ok{color:#34724a}pre{white-space:pre-wrap;overflow-wrap:anywhere}
      @media(max-width:700px){.card{overflow-x:auto}.evi-table{min-width:650px}.modal{max-width:95vw}}
      </style></head>''')
    html = html.replace('<div class="content">', '<div id="backendHealth" role="status">Checking OCR and local model…</div><div class="content">')
    html = html.replace('</body>', '''<div class="modal-backdrop" id="actionModal" onclick="if(event.target===this)this.classList.remove('show')">
      <div class="modal"><div class="modal-head"><h3 id="actionTitle"></h3><button class="modal-close" onclick="document.getElementById('actionModal').classList.remove('show')" aria-label="Close">×</button></div>
      <div class="modal-body" id="actionBody"></div></div></div></body>''')
    (DEST / "index.html").write_text(html, encoding="utf-8")
    (DEST / 'terms.html').write_text('''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer"><title>Uriel — Terms of use &amp; privacy notice</title><link rel="stylesheet" href="startup-notice.css"></head><body class="notice-standalone"><main class="notice-document"><p class="notice-print-nav"><a href="/">Back to startup</a> · Use your browser's Print command to save a copy.</p><h1>Uriel: terms of use &amp; privacy notice</h1><p>''' + notice_version + '''</p>''' + notice_copy + '''</main></body></html>''', encoding='utf-8')
    print("Built frontend/index.html and frontend/uriel-app.js from Uriel assets; live.js supplies API integration.")


if __name__ == "__main__":
    build()
