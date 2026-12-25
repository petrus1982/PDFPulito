"""Optional manual release check, with no tracking, update download or install."""
from __future__ import annotations
import json, re
import urllib.request
from urllib.parse import urlparse

def version_tuple(value):
    m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:[-+][\w.-]+)?',str(value))
    if not m:raise ValueError('Invalid version')
    return tuple(map(int,m.groups()))

def check_release(project,current,opener=urllib.request.urlopen):
    if project not in ('PDFPulito','FotoSfoltimento'):raise ValueError('Invalid project')
    url=f'https://api.github.com/repos/petrus1982/{project}/releases/latest'
    req=urllib.request.Request(url,headers={'Accept':'application/vnd.github+json','User-Agent':project+'-manual-release-check'})
    with opener(req,timeout=8) as r:
        final=urlparse(r.geturl())
        if final.scheme!='https' or final.hostname!='api.github.com':raise ValueError('Unexpected response origin')
        raw=r.read(262145)
    if len(raw)>262144:raise ValueError('Response too large')
    data=json.loads(raw);tag=data['tag_name']
    if data.get('draft') or data.get('prerelease'):raise ValueError('Not a stable release')
    return {'latest':tag,'newer':version_tuple(tag)>version_tuple(current),'url':f'https://github.com/petrus1982/{project}/releases'}
