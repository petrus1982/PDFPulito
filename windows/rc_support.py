"""Audit the final-version portable, record exact source, and package publication material."""
import hashlib, json, os, shutil, subprocess, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main(project,out,setup,portable):
    out,setup,portable=map(lambda p:Path(p).resolve(),(out,setup,portable))
    support=out/'rc-support';support.mkdir(exist_ok=True)
    source=support/f'{project}_Final_Source.zip'
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if revision!=os.environ.get('GITHUB_SHA',revision):raise RuntimeError('Source revision mismatch')
    subprocess.run(['git','archive','--format=zip','--prefix='+project+'/', '-o',str(source),revision],cwd=ROOT,check=True)
    with zipfile.ZipFile(source) as z:
        if z.testzip() is not None:raise RuntimeError('Source archive damaged')
    with zipfile.ZipFile(portable) as z:
        if z.testzip() is not None:raise RuntimeError('Portable damaged')
        names=z.namelist()
        notices=[n for n in names if any(t in Path(n).name.lower() for t in ('license','notice','copying','copyright','license.terms'))]
        low=[n.lower() for n in names]
        if project=='PDFPulito':
            checks={
                'application AGPL license':any(n.endswith('/license') and n.count('/')==1 for n in low),
                'PyMuPDF AGPL notice':any('pymupdf-' in n.lower() and Path(n).name.lower() in ('copying','license','license.txt','copying.txt') and b'gnu affero' in z.read(n).lower() and (b'gpl' in z.read(n).lower() or b'general public license' in z.read(n).lower()) for n in names),
                'Pillow notices':any('pillow-' in n and 'license' in n for n in low),
                'NumPy notices':any('numpy-' in n and 'license' in n for n in low),
                'Python license':any('/python/' in n and 'license' in Path(n).name for n in low),
                'OCR model license':any('/tessdata/' in n and 'license' in n for n in low),
                'OCR English model':any(n.endswith('/eng.traineddata') for n in low),
                'OCR Italian model':any(n.endswith('/ita.traineddata') for n in low),
                'font license':any('/fonts/' in n and 'license' in n for n in low),
                'Java legal directory':any('/jre/legal/' in n for n in low),
                'veraPDF JAR':any(n.endswith('/cli-1.30.4.jar') for n in low),
                'corresponding source information':any('verifica_dipendenze_1.0.0.md' in n for n in low),
            }
        else:
            checks={'application MIT license':'license' in low}
            for component in ('pillow','pyinstaller','reportlab','charset-normalizer','python'):
                checks[component+' notices']=any(n.startswith('third_party_licenses/'+component+'/') for n in low)
            checks['NSIS notices']=any(n.startswith('third_party_licenses/nsis-') for n in low)
            checks['bilingual PDF guide']='manuale_user_guide.pdf' in low
        report={'project':project,'source_commit':revision,'portable_files':sum(not n.endswith('/') for n in names),'checks':checks,'license_notice_paths':notices,'limitation':'Inventory of files and notices, not legal certification or an exhaustive vulnerability scan.'}
        (support/'LICENSE_INVENTORY.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report['checks'],indent=2),flush=True)
        if not all(checks.values()):raise RuntimeError('License/required file inventory incomplete: '+str([k for k,v in checks.items() if not v]))
        if project=='FotoSfoltimento':
            (support/'build-dependencies.txt').write_bytes(z.read('build-dependencies.txt'))
            for name in ('gui-test.json','self-test.json','Manuale_User_Guide.pdf'):
                (support/name).write_bytes(z.read(name))
    (support/'SOURCE_REVISION.txt').write_text(f'https://github.com/petrus1982/{project}/tree/{revision}\n',encoding='utf-8')
    shutil.copy2(ROOT/'RC_NOTES.md',support/'RC_NOTES.md')
    guidefiles=('GUIDA_RAPIDA.txt','GUIDA_RAPIDA_EN.txt','MANUALE_IT.md','README_EN.md') if project=='PDFPulito' else ('GUIDE_DEV_IT.txt','GUIDE_DEV_EN.txt')
    for name in guidefiles:shutil.copy2(ROOT/name,support/name)
    (support/'SHA256.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in (setup,portable,source)),encoding='utf-8')
    print((support/'SHA256.txt').read_text(encoding='utf-8'),flush=True)
    dest=out/(project+'_Stable_Preparation_Kit.zip')
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in sorted(support.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(support).as_posix())
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        print('Publication kit entries:',z.namelist(),flush=True)
    print(f'{sha(dest)}  {dest.name}',flush=True)

if __name__=='__main__':main(*sys.argv[1:])
