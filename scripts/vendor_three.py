"""Retrieve only pinned browser modules and MIT license from the official registry."""
import base64, hashlib, io, json, tarfile, urllib.request
from pathlib import Path
root = Path(__file__).resolve().parents[1]
version = '0.180.0'
url = f'https://registry.npmjs.org/three/{version}'
meta = json.load(urllib.request.urlopen(url))
archive = urllib.request.urlopen(meta['dist']['tarball']).read()
assert 'sha512-' + base64.b64encode(hashlib.sha512(archive).digest()).decode() == meta['dist']['integrity']
target = root / 'vendor' / 'three'
target.mkdir(parents=True, exist_ok=True)
files = {}
with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as tar:
    for name in ['build/three.module.min.js', 'build/three.core.min.js', 'LICENSE']:
        data = tar.extractfile('package/' + name).read()
        output = target / Path(name).name
        output.write_bytes(data)
        files[output.name] = hashlib.sha256(data).hexdigest()
receipt = {'version': version, 'registry': url, 'tarball': meta['dist']['tarball'], 'integrity_verified': meta['dist']['integrity'], 'archive_sha256': hashlib.sha256(archive).hexdigest(), 'files_sha256': files}
(target / 'provenance.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))
