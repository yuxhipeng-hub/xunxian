"""Build a per-user x64 MSI using the Windows Installer library in CPython 3.12."""
from pathlib import Path
import ctypes as ct
from ctypes import wintypes as wt
import os,sys,tempfile,uuid,shutil,hashlib,subprocess
import msilib as m
from msilib import schema,sequence
import make_experience as pkg

version='1.1.0'
target=pkg.repo/'output'/'本机安装'
product='{E6E42C2A-6335-4E0C-AC29-B359C0894160}'
upgrade='{79253351-C68F-4FD3-B24F-A6057918C2F2}'
def codepage(path):
    api=ct.WinDLL('msi')
    handle=wt.DWORD()
    ctl=path.parent/'encoding.idt'
    ctl.write_bytes(b'\r\n\r\n936\t_ForceCodepage\r\n')
    if api.MsiOpenDatabaseW(str(path),ct.c_void_p(1),ct.byref(handle)):raise RuntimeError('Open MSI')
    try:
        status=api.MsiDatabaseImportW(handle,str(path.parent),ctl.name)
        if status or api.MsiDatabaseCommit(handle):raise RuntimeError(('MSI encoding',status))
    finally:api.MsiCloseHandle(handle)
def build():
    target.mkdir(parents=True,exist_ok=True)
    pkg.bundle()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        prev=Path.cwd()
        try:
            os.chdir(scratch)
            create(Path(scratch))
        finally:os.chdir(prev)
def create(folder):
    msi=folder/'Xunxian.msi'
    db=m.init_database(str(msi),schema,'Xunxian',product,version,'Xunxian')
    del db
    codepage(msi)
    db=m.OpenDatabase(str(msi),m.MSIDBOPEN_TRANSACT)
    def add(table,*cols):m.add_data(db,table,[cols])
    si=db.GetSummaryInformation(10)
    si.SetProperty(m.PID_CODEPAGE,936)
    si.SetProperty(m.PID_TEMPLATE,'x64;2052')
    si.SetProperty(m.PID_WORDCOUNT,10)
    si.Persist()
    for k,v in [('ProductName','寻鲜'),('ProductLanguage','2052')]:
        view=db.OpenView("UPDATE Property SET Value=? WHERE Property='"+k+"'")
        rec=m.CreateRecord(1);rec.SetString(1,v);view.Execute(rec);view.Close()
    for k,v in [('UpgradeCode',upgrade),('ARPPRODUCTICON','FreshIcon'),('ARPCOMMENTS','寻鲜本地选品工作台'),('INSTALLLEVEL','1')]:
        add('Property',k,v)
    m.add_tables(db,sequence)
    add('Icon','FreshIcon',m.Binary(str(pkg.src/'xunxian.ico')))
    for key,parent,name in [('TARGETDIR',None,'SourceDir'),('LocalAppDataFolder','TARGETDIR','.'),('LocalPrograms','LocalAppDataFolder','Programs'),('APPDIR','LocalPrograms','Xunxian-Public'),('DesktopFolder','TARGETDIR','.'),('ProgramMenuFolder','TARGETDIR','.')]:
        add('Directory',key,parent,name)
    add('Feature','Main',None,'寻鲜',None,1,1,'APPDIR',0)
    dirs={Path():'APPDIR'}
    cab=m.CAB('Xunxian.cab')
    installed={}
    def component(key,loc):
        guid='{'+str(uuid.uuid5(uuid.UUID(upgrade),key)).upper()+'}'
        add('Component',key,guid,loc,260,None,key)
        add('FeatureComponents','Main',key)
        add('Registry',key,1,r'Software\Xunxian-Public\Desktop\Components',key,version,key)
    files=sorted(f for f in pkg.out.rglob('*') if f.is_file() and '__pycache__'not in f.parts)
    for index,f in enumerate(files,1):
        rel=f.relative_to(pkg.out)
        if rel.name=='先读我.txt':continue
        if f.is_symlink():raise ValueError(rel)
        for part in reversed(rel.parents):
            if part in dirs:continue
            key='D'+str(len(dirs))
            dirs[part]=key
            add('Directory',key,dirs[part.parent],key+'|'+part.name)
        stem='F%05d'%index
        component(stem,dirs[rel.parent])
        short=stem+('.'+f.suffix[1:4].upper() if f.suffix and f.suffix[1:4].isascii() else '')
        # The compressor receives only ASCII paths, including on non-English systems.
        shutil.copyfile(f,stem)
        seq,_=cab.append(stem,stem,stem)
        add('File',stem,stem,short+'|'+rel.name,f.stat().st_size,None,None,512,seq)
        installed[str(rel)]=hashlib.sha256(f.read_bytes()).hexdigest()
        if rel==Path('寻鲜.exe'):entry=stem
    for dest in ['DesktopFolder','ProgramMenuFolder']:
        key='Link'+dest
        component(key,dest)
        add('Shortcut',key,dest,'XUNXIAN|寻鲜公开版',key,'[#'+entry+']',None,'寻鲜 · 本地选品工作台',None,'FreshIcon',0,1,'APPDIR')
    ddf=['.OPTION EXPLICIT','.Set CabinetNameTemplate=Xunxian.cab','.Set DiskDirectoryTemplate=.','.Set Cabinet=ON','.Set Compress=ON','.Set MaxDiskSize=0','.Set CompressionType=MSZIP']
    (folder/'cab.ddf').write_text('\n'.join(ddf+[k for k,_ in cab.files])+'\n',encoding='ascii')
    subprocess.run(['makecab.exe','/F','cab.ddf'],check=True,stdout=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    add('Media',1,cab.index,None,'#Xunxian.cab',None,None)
    m.add_stream(db,'Xunxian.cab',str(folder/'Xunxian.cab'))
    db.Commit()
    view=db.OpenView("SELECT Value FROM Property WHERE Property='ProductName'")
    view.Execute(None)
    assert view.Fetch().GetString(1)=='寻鲜'
    view.Close()
    import json
    (target/'files.json').write_text(json.dumps(installed,ensure_ascii=False),'utf8')
    print(len(installed),msi.stat().st_size)
    shutil.copyfile(msi,target/'Xunxian.msi')
if __name__=='__main__':build()
