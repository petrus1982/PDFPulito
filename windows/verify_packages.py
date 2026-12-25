"""Static package checking, not a Windows execution test.
Usage: python verify_packages.py PAYLOAD SETUP PORTABLE EXTRACTED_DIR 7ZZ
"""
import hashlib,struct,subprocess,sys,zipfile
from pathlib import Path
def manifest(path):
    return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).digest() for p in path.rglob("*") if p.is_file()}
def pe_version(path):
    data=path.read_bytes()
    off=struct.unpack_from("<I",data,0x3c)[0]
    assert data[:2]==b"MZ" and data[off:off+4]==b"PE\0\0",path
    sig=struct.pack("<I",0xFEEF04BD)
    versions=[];start=0
    while True:
        idx=data.find(sig,start)
        if idx<0:break
        start=idx+4
        if idx+24<=len(data):
            signature,structver,ms,ls,pms,pls=struct.unpack_from("<6I",data,idx)
            if structver in (0,0x10000):versions.append((ms,ls,pms,pls))
    assert (65538,0,65538,0) in versions,versions
    assert "1.2.0-rc.1".encode("utf-16le") in data
    print(f"{path.name}: PE valido, risorsa versione 1.2.0.0 verificata",flush=True)
def main():
    payload,setup,portable,out,seven=map(Path,sys.argv[1:])
    subprocess.run([str(seven),"t",str(setup)],check=True)
    subprocess.run([str(seven),"x","-y","-o"+str(out),str(setup)],check=True)
    expected=manifest(payload);actual=manifest(out)
    missing=[n for n in expected if actual.get(n)!=expected[n]]
    extras=set(actual)-set(expected)
    assert not missing,missing
    print(f"Installer: {len(expected)} file del payload, zero differenze; {len(extras)} file interni NSIS extra.",flush=True)
    with zipfile.ZipFile(portable) as z:
        assert z.testzip() is None
        assert set(z.namelist())=={payload.name+"/"+n for n in expected}
        for n,d in expected.items():
            with z.open(payload.name+"/"+n) as f:assert hashlib.file_digest(f,"sha256").digest()==d,n
    print(f"Portable: {len(expected)} file, CRC e SHA-256 corrispondenti.",flush=True)
    pe_version(setup);pe_version(payload/"PDFPulito.exe")
    print("Verifica statica riuscita. Non equivale a installazione/esecuzione Windows.")
if __name__=="__main__":main()

