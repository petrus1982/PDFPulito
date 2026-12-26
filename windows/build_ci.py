"""Rebuild the unsigned Windows release from a Git checkout and hash-pinned upstream inputs.
Never signs, uploads, or publishes a release. Run on a standard Windows x64 hosted runner.
"""
from __future__ import annotations
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = {
    'source.zip': ('https://github.com/petrus1982/PDFPulito/releases/download/v1.0.0-rc.1/PDFPulito_1.0.0_Sorgenti.zip', 'e2f7771d290596f9994e13461f2e5f1ec36c4a7c48fbc9331d40654c43ec488b'),
    'python.tar.gz': ('https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz', '51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da'),
    'jre.zip': ('https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jre_x64_windows_hotspot_21.0.13.1_2.zip', 'e15ee1e54a5a3b38027a09cedfa87bc3348d7dd3ce50866dd3d9671d7fffc6c1'),
    'nsis.zip': ('https://downloads.sourceforge.net/project/nsis/NSIS%203/3.11/nsis-3.11.zip', 'c7d27f780ddb6cffb4730138cd1591e841f4b7edb155856901cdf5f214394fa1'),
    'numpy-2.3.5-cp312-cp312-win_amd64.whl': ('https://files.pythonhosted.org/packages/2d/57/8aeaf160312f7f489dea47ab61e430b5cb051f59a98ae68b7133ce8fa06a/numpy-2.3.5-cp312-cp312-win_amd64.whl', '86945f2ee6d10cdfd67bcb4069c1662dd711f7e2a4343db5cecec06b87cf31aa'),
    'pillow-13.0.0-cp312-cp312-win_amd64.whl': ('https://files.pythonhosted.org/packages/ff/cd/73a79ecdc822076002eb24b5e1e4a530b0bb5310fcb6d239abbec877110b/pillow-13.0.0-cp312-cp312-win_amd64.whl', 'ff3fe9eb621fbb9db4c4be33ab946f6bac5f98ab50ca8d3260503653656c961b'),
    'pymupdf-1.26.6-cp310-abi3-win_amd64.whl': ('https://files.pythonhosted.org/packages/f9/e8/989f4eaa369c7166dc24f0eaa3023f13788c40ff1b96701f7047421554a8/pymupdf-1.26.6-cp310-abi3-win_amd64.whl', 'ce02ca96ed0d1acfd00331a4d41a34c98584d034155b06fd4ec0f051718de7ba'),
}
ASSETS = {
    'assets/fonts/DejaVuSans.ttf': '57f73e11f51999432bf7ab22ce55b6f945d5eca1bf824404cfa9ec2e3718c84e',
    'tessdata/eng.traineddata': '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2',
    'tessdata/ita.traineddata': 'b8f89e1e785118dac4d51ae042c029a64edb5c3ee42ef73027a6d412748d8827',
    'validator/cli-1.30.4.jar': '61f833f6766ca277784fe70b2048161b2ca65ee0de2f3ba092b822ba883c63ac',
}
# Explicit application allowlist: do not copy any old executable or arbitrary archive code.
APP_FILES = '''app.py archive_security.py bootstrap.py cli.py compare_convert.py diagnostics.py engine.py optimize.py optimize_cli.py optimize_ui.py organizer.py organizer_cli.py organizer_ui.py print_cli.py print_layout.py print_ui.py productivity.py productivity_cli.py productivity_ui.py profiles.py release_ui.py restoration.py security_cli.py security_ui.py version.py i18n.py i18n_en.json ui_i18n.py studio_tools.py desktop_tools.py update_check.py Diagnostica_PDFPulito.bat GUIDA_RAPIDA.txt GUIDA_RAPIDA_EN.txt README_EN.md COLLAUDO_110.md DEVELOPMENT_120.md RC_NOTES.md LICENSE THIRD_PARTY.md requirements.txt'''.split()


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def verify(path, expected):
    actual = digest(path)
    if actual != expected:
        raise ValueError(f'SHA-256 mismatch: {path.name}: {actual}')
    print(f'Verified {path.name}: {actual}', flush=True)


def download(directory, name):
    url, expected = INPUTS[name]
    path = directory / name
    if not path.exists():
        part = path.with_suffix(path.suffix + '.part')
        with urllib.request.urlopen(url, timeout=180) as r, part.open('wb') as f:
            shutil.copyfileobj(r, f)
        verify(part, expected)
        part.replace(path)
    verify(path, expected)
    return path


def extract_assets(source, root):
    with zipfile.ZipFile(source) as z:
        for name, expected in ASSETS.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.write_bytes(z.read('PDFPulito/' + name))
            verify(target, expected)


def extract_zip(zpath, target, prefix):
    # The archive itself has a verified digest; still refuse paths outside the expected root.
    with zipfile.ZipFile(zpath) as z:
        for item in z.infolist():
            if not item.filename.startswith(prefix):
                raise ValueError(f'Unexpected zip entry: {item.filename}')
            rel = item.filename[len(prefix):]
            if not rel:
                continue
            parts = rel.rstrip('/').split('/')
            if any(not x or x in ('.', '..') or '\\' in x or ':' in x for x in parts):
                raise ValueError(f'Unsafe zip entry: {item.filename}')
            dest = target.joinpath(*parts)
            if item.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as src, dest.open('wb') as dst:
                    shutil.copyfileobj(src, dst)


def run(cmd, *, cwd=ROOT, env=None, timeout=600):
    print('> ' + ' '.join(map(str, cmd)), flush=True)
    subprocess.run([str(x) for x in cmd], cwd=cwd, env=env, check=True, timeout=timeout)


def main():
    if sys.platform != 'win32' or sys.maxsize < 2**32:
        raise SystemExit('Use Windows x64 with 64-bit Python 3.12.')
    if sys.version_info[:2] != (3, 12):
        raise SystemExit('Python 3.12 build driver required.')
    work = Path(os.environ['RUNNER_TEMP']) / 'PDFPulito-ci'
    work.mkdir(exist_ok=False)
    downloads = work / 'downloads'; downloads.mkdir()
    payload = work / 'PDFPulito'; payload.mkdir()
    output = work / 'output'; output.mkdir()
    paths = {name: download(downloads, name) for name in INPUTS}
    extract_assets(paths['source.zip'], ROOT)
    for name in APP_FILES:
        shutil.copy2(ROOT / name, payload / name)
    shutil.copy2(ROOT / 'MANUALE_IT.md', payload / 'README.md')
    (payload / 'docs').mkdir()
    shutil.copy2(ROOT / 'docs' / 'VERIFICA_DIPENDENZE_1.0.0.md', payload / 'docs')
    for folder in ('assets', 'tessdata', 'validator'):
        shutil.copytree(ROOT / folder, payload / folder)
    with tarfile.open(paths['python.tar.gz']) as t:
        t.extractall(payload, filter='data')
    extract_zip(paths['jre.zip'], payload / 'validator' / 'jre', 'jdk-21.0.13.1+2-jre/')
    extract_zip(paths['nsis.zip'], work / 'nsis', 'nsis-3.11/')
    for notice in (work / 'nsis').glob('*'):
        if notice.is_file() and any(x in notice.name.lower() for x in ('license','copying','notice')):
            shutil.copy2(notice, payload / 'docs' / ('NSIS-' + notice.name))
    py = payload / 'python' / 'python.exe'
    java = payload / 'validator' / 'jre' / 'bin' / 'java.exe'
    nsis = work / 'nsis' / 'makensis.exe'
    env = os.environ.copy()
    for key in ('PYTHONPATH', 'PYTHONHOME', 'TESSDATA_PREFIX'):
        env.pop(key, None)
    # Use a canonical, dedicated temporary path: Windows hosted runners may otherwise
    # supply an 8.3 alias that compares unequal to the resolved path in the race tests.
    test_temp = work / 'test-temp'; test_temp.mkdir()
    env['TEMP'] = env['TMP'] = env['TMPDIR'] = str(test_temp.resolve())
    env['PATH'] = str(java.parent) + os.pathsep + env['PATH']
    env['TCL_LIBRARY'] = str(payload / 'python' / 'tcl' / 'tcl8.6')
    env['TK_LIBRARY'] = str(payload / 'python' / 'tcl' / 'tk8.6')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PDFPULITO_LANGUAGE'] = 'it'
    run([py, '-I', '-B', '-m', 'pip', '--isolated', '--disable-pip-version-check', 'install', '--no-index', '--no-deps', '--no-compile', *[p for n,p in paths.items() if n.endswith('.whl')]], env=env)
    run([py, '--version'], env=env)
    run([java, '-version'], env=env)
    run([nsis, '/VERSION'])
    # Tests use checkout sources; verify the actual assembled payload separately.
    run([py, '-X', 'utf8', '-E', '-s', '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-v'], env=env, timeout=300)
    run([py, '-X', 'utf8', '-E', '-s', '-B', '-m', 'unittest', '-v', 'test_studio_dev', 'test_desktop_helpers', 'test_ocr_dev', 'test_polish_dev'], env={**env, 'PDFPULITO_REQUIRE_OCR':'1'})
    run([py, '-X', 'utf8', '-E', '-s', '-B', 'diagnostics.py'], cwd=payload, env=env)
    # Compile project-owned launcher and setup from source; never reuse binaries from a prior release.
    windows = ROOT / 'windows'
    run([nsis, '/INPUTCHARSET', 'UTF8', '/DOUTPUT=' + str(payload / 'PDFPulito.exe'), 'launcher.nsi'], cwd=windows)
    run([sys.executable, windows / 'uninstall_manifest.py', payload, windows / 'uninstall_payload.nsh'])
    setup = output / 'PDFPulito_1.2.0_Windows_Setup_unsigned.exe'
    run([nsis, '/INPUTCHARSET', 'UTF8', '/DPAYLOAD=' + str(payload), '/DOUTPUT=' + str(setup), 'installer.nsi'], cwd=windows)
    portable = output / 'PDFPulito_1.2.0_Windows_Portable_unsigned.zip'
    with zipfile.ZipFile(portable, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(payload.rglob('*')):
            if p.is_file():
                z.write(p, 'PDFPulito/' + p.relative_to(payload).as_posix())
    # Validate both package types without depending on 7-Zip's NSIS parser.
    # Compare every file in an actual silent installation with the portable payload.
    from verify_packages import manifest, pe_version
    pe_version(setup); pe_version(payload / 'PDFPulito.exe')
    expected = manifest(payload)
    with zipfile.ZipFile(portable) as z:
        if z.testzip() is not None or set(z.namelist()) != {'PDFPulito/' + n for n in expected}:
            raise RuntimeError('Portable ZIP integrity or entry mismatch')
        for name, sha in expected.items():
            with z.open('PDFPulito/' + name) as f:
                if hashlib.file_digest(f, 'sha256').digest() != sha:
                    raise RuntimeError('Portable hash mismatch: ' + name)
    print(f'Portable: {len(expected)} files verified', flush=True)
    # Test silent installation and uninstallation in this disposable runner, preserving user files.
    installed = work / 'test-install'
    run([setup, '/S', '/D=' + str(installed)])
    actual = manifest(installed)
    mismatch = [name for name, sha in expected.items() if actual.get(name) != sha]
    extras = set(actual) - set(expected)
    if mismatch or extras != {'PDFPulito.install-marker', 'Disinstalla.exe'}:
        raise RuntimeError(f'Installed payload mismatch: {mismatch}; extra files: {extras}')
    print(f'Installer: {len(expected)} installed files match exactly', flush=True)
    run([installed / 'python' / 'python.exe', '-X', 'utf8', '-E', '-s', '-B', 'diagnostics.py'], cwd=installed, env=env)
    marker = installed / 'user-preserved.txt'; marker.write_text('keep', encoding='utf-8')
    run([installed / 'Disinstalla.exe', '/S', '_?=' + str(installed)])
    if not marker.is_file() or marker.read_text(encoding='utf-8') != 'keep' or (installed / 'PDFPulito.exe').exists():
        raise RuntimeError('Uninstall preservation check failed')
    # Exercise an actual 1.1.0 -> 1.2.0 in-place Windows setup upgrade.
    # Authenticate the old official installer against its published SHA-256.
    import json
    req = urllib.request.Request('https://api.github.com/repos/petrus1982/PDFPulito/releases/tags/v1.1.0', headers={'User-Agent':'PDFPulito-upgrade-QA','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req,timeout=60) as response:
        release=json.load(response)
    assets=[a for a in release['assets'] if a['name'].lower()=='pdfpulito_1.1.0_windows_setup.exe']
    if len(assets)!=1: raise RuntimeError('Expected exactly one previous stable installer')
    old=work/'previous_setup.exe'
    with urllib.request.urlopen(assets[0]['browser_download_url'],timeout=180) as r,old.open('wb') as f: shutil.copyfileobj(r,f)
    verify(old,'81e677c82b2fb2a4dfda8b01b62b27805621b0ca885ce0c6da0d3aee72048a1f')
    upgrade=work/'upgrade-install'
    run([old,'/S','/D='+str(upgrade)])
    if not (upgrade/'PDFPulito.install-marker').is_file(): raise RuntimeError('Previous setup failed')
    user=upgrade/'user-preserved.txt';user.write_text('keep',encoding='utf-8')
    isolated=work/'upgrade-appdata';prefs=isolated/'PDFPulito'/'preferences.json'
    prefs.parent.mkdir(parents=True);prefs.write_text('{"language":"en","custom":"keep"}',encoding='utf-8')
    preview=isolated/'PDFPulito-dev'/'preferences.json';preview.parent.mkdir();preview.write_text('{"language":"it"}',encoding='utf-8')
    preview_before=preview.read_bytes()
    upgrade_env={**env,'APPDATA':str(isolated),'PDFPULITO_CONFIG_DIR':''}
    run([setup,'/S','/D='+str(upgrade)],env=upgrade_env)
    upgraded=manifest(upgrade)
    if any(upgraded.get(k)!=v for k,v in expected.items()):raise RuntimeError('Upgrade payload mismatch')
    run([upgrade/'python'/'python.exe','-X','utf8','-E','-s','-B','-c',"import i18n; assert i18n.load_preference()=='en'; i18n.save_preference('en')"],cwd=upgrade,env=upgrade_env)
    assert json.loads(prefs.read_text(encoding='utf-8'))=={'language':'en','custom':'keep'}
    assert preview.read_bytes()==preview_before and user.read_text(encoding='utf-8')=='keep'
    run([upgrade/'Disinstalla.exe','/S','_?='+str(upgrade)],env=upgrade_env)
    assert user.read_text(encoding='utf-8')=='keep' and prefs.is_file() and preview.read_bytes()==preview_before
    print('PASS: verified old 1.1.0 installer -> 1.2.0; stable preferences, preview preferences and unknown user file preserved.',flush=True)
    report = '\n'.join(f'{digest(p)}  {p.name}' for p in (setup, portable)) + '\n'
    (output / 'SHA256.txt').write_text(report, encoding='utf-8')
    print('Unsigned Windows build completed; no official release published.\n' + report, flush=True)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as f:
            f.write('## Unsigned Windows build\n\nSource commit: `' + os.environ.get('GITHUB_SHA','unknown') + '`\n\nTests, bundled diagnostics, installation/uninstallation and package integrity passed. No official release published.\n\n```text\n'+report+'```\n')

if __name__ == '__main__':
    main()
