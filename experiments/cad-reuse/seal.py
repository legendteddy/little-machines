# SPDX-License-Identifier: GPL-3.0-or-later
"""Reuse Q11's owner-recipient CMS transport; original Q05 synthetic bytes only."""
import hashlib,io,json,os,pathlib,subprocess,tarfile
root=pathlib.Path(__file__).resolve().parents[2]
cert=pathlib.Path(__file__).with_name('recipient.pem')
sha=lambda b:hashlib.sha256(b).hexdigest()
run=lambda args:subprocess.check_output(args,timeout=30)
der=run(['openssl','x509','-in',str(cert),'-outform','DER'])
assert sha(der)=='e05e120a53e8fef09408d2862ae91fa1010ee36015ba7ef13eff219aac378bc3'
run(['openssl','x509','-in',str(cert),'-checkend','0','-noout'])
git=lambda rev:run(['git','-C',str(root),'rev-parse',rev]).decode().strip()
manifest={'schema':'cad-reuse-synthetic-v1','commit':git('HEAD'),'tree':git('HEAD^{tree}'),'run_id':os.environ['GITHUB_RUN_ID'],'run_attempt':os.environ['GITHUB_RUN_ATTEMPT'],'recipient_der_sha256':sha(der),'classification':'original synthetic diagnostic bytes only; unqualified','files':{},'missing':[],'engine':{}}
for label,p in [('native',root/'experiments/cad-reuse/acadrust/target/release/lm-acadrust-probe'),('wasm',pathlib.Path('/tmp/reuse-web/engine_bg.wasm')),('glue',pathlib.Path('/tmp/reuse-web/engine.js')),('decoder',pathlib.Path('/tmp/decoder/dwg2dxf/dwg2dxf'))]:
    if p.is_file():manifest['engine'][label]={'sha256':sha(p.read_bytes()),'bytes':p.stat().st_size}
items={}
for label,d in [('native',pathlib.Path('/tmp/acad-out')),('browser',pathlib.Path('/tmp/browser-out'))]:
    for case in ('geometry','ocs','blocks','paper_objects'):
        for suffix in ('.source.dxf','.dxf','.dwg'):
            name=f'{label}/{case}{suffix}';p=d/(case+suffix)
            if not p.is_file():manifest['missing'].append(name);continue
            assert not p.is_symlink() and 0<p.stat().st_size<=16*1024**2
            raw=p.read_bytes();items[name]=raw;manifest['files'][name]={'sha256':sha(raw),'bytes':len(raw)}
assert any(n.endswith('.dwg') for n in items),'no synthetic DWG bytes'
assert sum(map(len,items.values()))<=64*1024**2
for case in ('geometry','ocs','blocks','paper_objects'):
    a,b=(manifest['files'].get(f'{x}/{case}.source.dxf') for x in ('native','browser'))
    if a and b:assert a==b
sealed=pathlib.Path('/tmp/reuse-sealed');sealed.mkdir()
archive=sealed.parent/'reuse-private.tar.gz';cipher=sealed/'reuse.cms'
with tarfile.open(archive,'x:gz') as t:
    for name,raw in sorted({**items,'manifest.json':json.dumps(manifest,sort_keys=True).encode()}.items()):
        info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;t.addfile(info,io.BytesIO(raw))
subprocess.run(['openssl','cms','-encrypt','-binary','-aes-256-gcm','-in',str(archive),'-outform','DER','-out',str(cipher),str(cert)],check=True,timeout=60)
archive.unlink()
print(json.dumps({'manifest':manifest,'ciphertext':{'sha256':sha(cipher.read_bytes()),'bytes':cipher.stat().st_size}},sort_keys=True),flush=True)
