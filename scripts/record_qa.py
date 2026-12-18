"""Record browser-test evidence without treating sampled poses as production approval."""
from pathlib import Path
import argparse
import json
import shutil

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--qa-dir',type=Path,default=ROOT/'export/qa');args=parser.parse_args()
status=ROOT/'public/assets/animation_status.json'
rows=json.loads(status.read_text());qa=json.loads((args.qa_dir/'browser-validation.json').read_text());ground=json.loads((args.qa_dir/'ground-samples.json').read_text())
passed={r['id']:r for r in qa['clips']}; boot={r['id']:r for r in ground['ground']}
assert not qa['errors']
assert {r['id'] for r in rows if r.get('pack')}==set(passed)==set(boot)
for r in rows:
    p=passed.get(r['id']); g=boot.get(r['id'])
    if p:
        assert p['name']==g['name']==r['name'] and p['tracks']>0
        r.update(testStatus='Tested', browserTracks=p['tracks'], bootSamplesMm=g['lowestBootSampleMm'])
    else:
        r.update(testStatus='Not run')
status.write_text(json.dumps(rows,indent=2)+'\n')
for f in ('browser-validation.json','ground-samples.json'):
    shutil.copyfile(args.qa_dir/f,ROOT/'docs'/f)
print(f'{len(passed)} clips browser-tested; quality status remains Needs_Polish.')
