"""Portable, versioned and strictly validated JSON processing profiles."""
from dataclasses import fields, asdict
from pathlib import Path
import json, os, tempfile

def _validate(model, values):
    expected={f.name:f.default for f in fields(model)}
    if isinstance(values,dict) and "ocr_enhance" in expected and set(values)==set(expected)-{"ocr_enhance"}:values={**values,"ocr_enhance":False}
    if not isinstance(values,dict) or set(values)!=set(expected):
        raise ValueError("Campi del profilo non riconosciuti o incompleti.")
    for key,value in values.items():
        default=expected[key]
        if type(default) is float:
            if type(value) not in (int,float): raise ValueError(f"Tipo non valido: {key}")
        elif type(value) is not type(default):
            raise ValueError(f"Tipo non valido: {key}")
    options=model(**values)
    options.validate()
    return options

def load_profile(path,model,kind):
    path=Path(path)
    if path.stat().st_size>65536:raise ValueError("Profilo troppo grande.")
    data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,dict) or set(data)!={"schema","tipo","impostazioni"} or type(data["schema"]) is not int or data["schema"]!=1 or data["tipo"]!=kind:
        raise ValueError("Profilo non compatibile con questa funzione.")
    return _validate(model,data["impostazioni"])

def save_profile(path,options,kind):
    options=_validate(type(options),asdict(options))
    path=Path(path)
    if path.suffix.casefold()!=".json": raise ValueError("Il profilo deve avere estensione .json.")
    # Exclusive publication, including FAT volumes; a failed write is removed.
    created=False
    try:
        with path.open("x",encoding="utf-8") as f:
            created=True
            json.dump({"schema":1,"tipo":kind,"impostazioni":asdict(options)},f,ensure_ascii=False,indent=2,allow_nan=False)
            f.write("\n");f.flush();os.fsync(f.fileno())
    except BaseException:
        if created:path.unlink(missing_ok=True)
        raise
