"""Fetch the pinned Microsoft WebView2 SDK assemblies for Windows x64."""
from pathlib import Path
import hashlib, urllib.request, io, zipfile, sys
BASE = Path(__file__).resolve().parents[1]
VERSION = '1.0.4402.50'
DIGEST = 'ce932a5fc2e49a050839434eec3d31f8ff0b7cb8e2ffcc79cb541b256f4b1f2b'
URL = f'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{VERSION}/microsoft.web.webview2.{VERSION}.nupkg'
def prepare():
    if sys.platform != 'win32' or sys.version_info[:2] != (3,12) or sys.maxsize <= 2**32:
        raise SystemExit('需要 Windows 和 Python 3.12 x64。')
    target = BASE/'runtime/wv'
    with urllib.request.urlopen(URL, timeout=90) as resp:
        payload = resp.read()
    if hashlib.sha256(payload).hexdigest() != DIGEST:
        raise SystemExit('WebView2 SDK 校验失败，已停止。')
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for name in ('lib/net462/Microsoft.Web.WebView2.Core.dll',
                     'lib/net462/Microsoft.Web.WebView2.WinForms.dll',
                     'runtimes/win-x64/native/WebView2Loader.dll'):
            (target/Path(name).name).write_bytes(archive.read(name))
    print('WebView2 SDK', VERSION, 'OK')
if __name__=='__main__':
    prepare()
