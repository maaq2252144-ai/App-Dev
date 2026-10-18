import hashlib
from pathlib import Path

root = Path(__file__).resolve().parents[3]
backup = root / 'Version 1 Uriel'
lines = []
for path in sorted(p for p in backup.rglob('*') if p.is_file()):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    lines.append(f'{digest.hexdigest()}  {path.relative_to(backup)}')
(root / 'VERSION_1_MANIFEST.sha256').write_text('\n'.join(lines) + '\n', encoding='utf-8')
html = (backup / 'uriel-mvp/frontend/index.html').read_text(encoding='utf-8')
assert 'id="t-queue"' in html and 'showcase.js' not in html
print(f'Preserved {len(lines)} files: SHA-256 manifest saved outside Version 1; original queue UI intact; Version 2 absent.')
