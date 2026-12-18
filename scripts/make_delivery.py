"""Create a downloadable release from completed exports and verified browser QA outputs."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]
report=ROOT/'export/qa'
zip_path=ROOT/'export/kinetic-motion-lab.zip'

def write_tree(archive,source,dest):
    assert source.is_dir(), source
    for path in sorted(source.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            archive.write(path,Path(dest)/path.relative_to(source))

def main():
    assert (ROOT/'dist/index.html').exists(), 'Build preview first with npm run build'
    rows=json.loads((ROOT/'public/assets/animation_status.json').read_text())
    tested=sum(r.get('testStatus')=='Tested' for r in rows)
    assert tested==sum('pack' in r for r in rows)>0, 'Record QA with scripts/record_qa.py'
    assert len(list((ROOT/'export/individual-animations').glob('*.glb')))==tested
    assert len(list((report/'contact-sheets').glob('*.jpg')))==(tested+9)//10
    assert (ROOT/'dist/assets/animation_status.json').read_bytes()==(ROOT/'public/assets/animation_status.json').read_bytes()
    with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name in ('README.md','army3.fbx','index.html','package.json','package-lock.json','vite.config.js'):
            archive.write(ROOT/name,name)
        for folder in ('src','scripts','tests','docs','public','source'):
            write_tree(archive,ROOT/folder,folder)
        write_tree(archive,ROOT/'dist','preview')
        write_tree(archive,ROOT/'export/individual-animations','individual-animations')
        write_tree(archive,report,'qa')
    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        print(f'{len(archive.namelist())} files; {zip_path.stat().st_size:,} bytes')
    with zip_path.open('rb') as handle:
        print(f'SHA-256 {hashlib.file_digest(handle,"sha256").hexdigest()}')

if __name__=='__main__':main()
