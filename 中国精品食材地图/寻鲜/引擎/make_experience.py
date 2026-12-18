from pathlib import Path
import os,sys,shutil,subprocess,json,zipfile,gzip,re
from datetime import datetime
src=Path(__file__).resolve().parent
repo=src.parents[2]
out=repo/'output'/'试用包'/'寻鲜体验版'
base=out/'应用文件'
front=Path('产品策划/02-寻鲜前端')
engine=base/'中国精品食材地图/寻鲜/引擎'
public=engine.parent/'本地采集'
runtime=base/'runtime'
py=runtime/'python'
def copy(f,g):
 g.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,g)
def assets():
 for f in src.iterdir():
  if not f.is_file():continue
  if f.suffix=='.py' and not (f.name.startswith('test_') or f.name in ('browser_board.py','check_workbench.py','make_experience.py','make_installer.py')) or f.suffix in ('.html','.svg','.gz','.json','.ico'):
   copy(f,engine/f.name)
 for f in (src/'区划参考').iterdir():copy(f,engine/'区划参考'/f.name)
 (engine/'体验版.flag').write_text('离线体验版','utf8')
 for f in (repo/front).iterdir():
  if f.is_file() and f.suffix in ('.py','.js','.css','.svg') or f.name=='shell.html':copy(f,base/front/f.name)
 t=Path('产品策划/04-检索交接/目录与标签.json');copy(repo/t,base/t)
 copy(src.parent/'本轮结果.json',engine.parent/'本轮结果.json')
 for f in ['公开增补.json.gz','营养资料.json.gz','更新统计.json','营养统计.json','专项核验.json.gz']:
  copy(src.parent/'本地采集'/f,public/f)
 for f in ['公告摘项.json.gz','产地原文复核.json.gz','品种复核.json.gz','公开目录入口.json','福建审定/有效摘项.json.gz','商品卡片/目录.json.gz','商品卡片/任务记录.json.gz','运行进度.json','说明.md']:
  copy(src.parent/'本地采集'/f,public/f)
 for group in ('人工核验','营养来源','补充索引'):
  for f in (src.parent/'本地采集'/group).iterdir():
   if f.suffix in ('.gz','.json','.jsonl'):copy(f,public/group/f.name)
 for f in ['启动持续采集.cmd','暂停持续采集.cmd','查看采集进度.cmd']:
  copy(src.parent/f,engine.parent/f)
 for f in ('LICENSE.txt','NOTICE.txt'):copy(repo/'third_party'/'WebView2'/f,out/'third_party'/'WebView2'/f)
 copy(repo/'THIRD_PARTY.md',out/'THIRD_PARTY.md')
 for f in (repo/'docs').rglob('*'):
  if f.is_file() and (f.name=='使用手册.md' or f.suffix=='.png'):copy(f,out/f.relative_to(repo))
 for f in ('公开增补.json.gz','营养资料.json.gz','专项核验.json.gz'):
  b=gzip.decompress((public/f).read_bytes())
  if re.search(rb'sk-[a-zA-Z0-9]{20,}',b):raise RuntimeError('secret pattern')
  json.loads(b)
def dependencies():
 if (py/'pythonw.exe').is_file() and (out/'寻鲜.exe').is_file() and (out/'寻鲜.exe').stat().st_mtime>Path(__file__).stat().st_mtime:return
 srcpy=Path(sys.base_prefix)
 for f in srcpy.iterdir():
  if f.is_file() and (f.name in ('python.exe','pythonw.exe','LICENSE.txt') or f.suffix=='.dll'):copy(f,py/f.name)
 for d in ('Lib','DLLs'):
  for f in (srcpy/d).rglob('*'):
   if not f.is_file():continue
   rel=f.relative_to(srcpy)
   if set(rel.parts)&{'__pycache__','idlelib','tkinter','turtledemo','ensurepip','test','tests','venv','lib2to3'}:continue
   if 'site-packages' in rel.parts:continue
   if f.suffix in ('.pyc','.pdb','.chm') or f.name.startswith(('_tkinter','tk86t','tcl86t')):continue
   copy(f,py/rel)
 site=Path(sys.prefix)/'Lib/site-packages'
 packages=('lxml','cffi','clr_loader','pycparser','pythonnet','openpyxl','et_xmlfile','pypdf')
 for item in site.iterdir():
  if item.name in packages or (item.name.endswith('.dist-info') and item.name.split('-')[0] in packages):
   for f in item.rglob('*'):
    if f.is_file() and not set(f.parts)&{'__pycache__','_pyinstaller','tests'} and f.suffix not in ('.pyc','.pdb') and f.name!='direct_url.json':
     copy(f,py/'Lib/site-packages'/f.relative_to(site))
  elif item.name in ('clr.py','_cffi_backend.cp312-win_amd64.pyd'):copy(item,py/'Lib/site-packages'/item.name)
 for name in ('WebView2Loader.dll','Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll'):
  copy(repo/'runtime'/'wv'/name,runtime/'wv'/name)
 launch=r'''using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
[assembly: AssemblyTitle("寻鲜")]
[assembly: AssemblyProduct("寻鲜 · 选品工作台")]
[assembly: AssemblyVersion("1.1.0.0")]
class Program {
 [STAThread] static int Main(string[] args){
  try {
   var root = Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"应用文件");
   var dir = Path.Combine(root,@"中国精品食材地图\寻鲜\引擎");
   var check = args.Length==1 && args[0]=="--check";
   var file = Path.Combine(root,@"runtime\python",check ? "python.exe":"pythonw.exe");
   var info = new ProcessStartInfo(file, "-E -s -B -X utf8 "+(check?"check_local.py":"desktop.py"));
   info.UseShellExecute=false;info.CreateNoWindow=true;info.WorkingDirectory=dir;
   if(check){info.RedirectStandardError=true;info.RedirectStandardOutput=true;info.StandardErrorEncoding=System.Text.Encoding.UTF8;info.StandardOutputEncoding=System.Text.Encoding.UTF8;}
   using(var app=Process.Start(info)){
    if(check){
     string log=app.StandardOutput.ReadToEnd()+app.StandardError.ReadToEnd();
     app.WaitForExit();
     File.WriteAllText(Path.Combine(Path.GetTempPath(),"Xunxian-test-"+Process.GetCurrentProcess().Id+".log"),log);
     return app.ExitCode;
    }
   }
   return 0;
  } catch (Exception e){MessageBox.Show("请先完整解压体验包，并保留应用文件文件夹。\n"+e.Message,"寻鲜");return 1;}
 }
}'''
 srcfile=out.parent/'Launch.cs';srcfile.write_text(launch,'utf-8-sig')
 compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
 subprocess.run([str(compiler),'/nologo','/target:winexe','/platform:x64','/reference:System.Windows.Forms.dll','/win32icon:'+str(src/'xunxian.ico'),'/out:'+str(out/'寻鲜.exe'),str(srcfile)],check=True)
def bundle():
 if out.exists():raise SystemExit('构建目录已存在。请先将原有 output/试用包/寻鲜体验版 移到别处。')
 assets();dependencies()
 n=json.loads((public/'营养统计.json').read_text('utf8'))
 (out/'先读我.txt').write_text(f"""寻鲜 v1.1.0    Windows 10 / 11 x64

请完整解压到可写目录，保留「应用文件」，双击「寻鲜.exe」。需要 Microsoft Edge WebView2 运行时。
打开「水果 → 柑橘 → 橘子」，点名称看档案，点产区地图看来源。详细说明见 docs/使用手册.md。
离线浏览和筛选不需要账号或密钥。外部检索默认关闭，启用后可能产生服务商费用。
快照时间 {n['checked']}    名称线索 {n['total']}    含卖点 {n['withHighlights']}    单品成分 {n['products']}
资料含不同时间、地区及样品的记录，选品前请核实在售批次和供应商。

https://github.com/yuxhipeng-hub/xunxian
""",'utf-8-sig')
 print(out,sum(p.stat().st_size for p in out.rglob('*')if p.is_file()))
def test(exe=out/'寻鲜.exe'):
 proc=subprocess.Popen([str(exe),'--check'],creationflags=subprocess.CREATE_NO_WINDOW)
 rc=proc.wait(timeout=125)
 log=Path(os.environ['TEMP'])/f'Xunxian-test-{proc.pid}.log'
 print('test',rc,log.read_text('utf-8-sig')[-1100:])
 if rc or 'PASS local board' not in log.read_text('utf-8-sig'):raise RuntimeError('check failed')
def ship(desktop):
 dest=Path(desktop)/out.name
 if dest.exists() or dest.with_suffix('.zip').exists():raise RuntimeError('name in use')
 dest.parent.mkdir(parents=True,exist_ok=True)
 arc=dest.with_suffix('.zip')
 with zipfile.ZipFile(arc,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
  for p in sorted(out.rglob('*')):
   if p.is_file() and '__pycache__' not in p.parts:z.write(p,p.relative_to(out.parent))
 with zipfile.ZipFile(arc)as z:
  assert z.testzip()==None
  for x in z.infolist():
   if dest.resolve() not in (dest.parent/x.filename).resolve().parents:raise ValueError(x.filename)
  z.extractall(dest.parent)
 print(arc,arc.stat().st_size,flush=True)
 test(dest/'寻鲜.exe')
if __name__=='__main__':
 if len(sys.argv)>1:ship(sys.argv[1])
 else:bundle();test()
