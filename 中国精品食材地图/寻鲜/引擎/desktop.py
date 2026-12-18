"""One desktop document. Provider commands are limited to the open settings panel."""
import json
import base64
import os
from pathlib import Path
import queue
import sys
import threading
from settings import Settings, ApiError
from vault import VaultError
import explore

ENGINE=Path(__file__).resolve().parent
LOCAL_HOME=Path(os.environ['LOCALAPPDATA'])/'Xunxian-Public'
RUNTIME=ENGINE.parents[2]/'runtime'
SETTINGS_COMMANDS=('state','enable','save','delete','bind','assign','test','forget')
BRIDGE="""<script>
window.xunxian=true;
window.openPanel=screen=>window.chrome.webview.postMessage({action:'go',screen});
</script>"""


def columns_snapshot():
    import run
    columns=json.loads(run.JSON.read_text(encoding='utf8')) if run.JSON.exists() else None
    if columns:
        run.audit(columns)
    return columns


def page(settings,*,defer=False):
    from buyer_data import render_board
    html=render_board(None if defer else columns_snapshot(),settings.last,
                      history=getattr(settings,'history',()),defer=defer)
    panel=(ENGINE/'settings.html').read_text(encoding='utf8')
    html=html.replace('<body data-theme="light">','<body data-theme="light">'+BRIDGE,1)
    return html.replace('</body>',panel+'</body>',1)


def native_dpi():
    """Opt into device pixels before importing WinForms or creating browser windows."""
    import ctypes as ct
    u=ct.windll.user32
    try:
        if not u.SetProcessDpiAwarenessContext(ct.c_void_p(-4)):
            u.SetThreadDpiAwarenessContext(ct.c_void_p(-4))
    except AttributeError:
        u.SetProcessDPIAware()
    return u


def launch(initial=None, *, check=None, settings=None, user_data=None):
    user32=native_dpi()
    sys.path.insert(0,str(RUNTIME/'py'))
    import clr
    clr.AddReference('System.Windows.Forms')
    clr.AddReference('System.Drawing')
    folder=RUNTIME/'wv'
    dllpath=os.add_dll_directory(str(folder))
    for name in ['Core','WinForms']:
        clr.AddReference(str(folder/('Microsoft.Web.WebView2.'+name+'.dll')))
    from System.Threading import ApartmentState,Thread,ThreadStart
    from System.Windows.Forms import Form,Application,Timer,DockStyle,FormStartPosition,MessageBox
    from System.Drawing import Size,Icon
    from System.Windows.Forms import Screen,FormWindowState
    from Microsoft.Web.WebView2.WinForms import WebView2,CoreWebView2CreationProperties
    from Microsoft.Web.WebView2.Core import CoreWebView2PermissionState
    for k in ('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS','WEBVIEW2_BROWSER_EXECUTABLE_FOLDER',
              'WEBVIEW2_USER_DATA_FOLDER','WEBVIEW2_PIPE_FOR_SCRIPT_DEBUGGER'):
        os.environ.pop(k,None)

    manager=settings or Settings()
    state={'page':'workbench','settings':False,'busy':False,'ready':False}
    events=queue.Queue()
    def work(cmd,args):
        nonlocal manager
        try:
            progress=lambda s:events.put(dict(progress=s))
            if cmd=='localRead':
                from buyer_data import snapshot
                fresh=Settings()
                board,points=snapshot(columns_snapshot(),fresh.last,history=fresh.history,public_nutrition=fresh.public_nutrition)
                value=dict(board=board,points=points,config=fresh.board_state())
                manager=fresh
            elif cmd=='lookup':
                value=manager.lookup(args,columns_snapshot(),progress)
            else:
                value=manager.handle(cmd,args,progress)
            events.put(dict(done=True,result=value))
        except (ApiError,VaultError) as e:
            events.put(dict(done=True,error=str(e)))
        except Exception:
            events.put(dict(done=True,error='未能完成本次请求。请检查本机配置和接口返回格式。'))

    failed=[]
    def run_ui():
        try:
            native_dpi()
            Application.EnableVisualStyles()
            form=Form()
            form.Text='寻鲜   ·   选品工作台'
            brand=ENGINE/'xunxian.ico'
            if brand.is_file():form.Icon=Icon(str(brand))
            form.StartPosition=FormStartPosition.CenterScreen
            area=Screen.PrimaryScreen.WorkingArea
            ratio=user32.GetDpiForSystem()/96 if hasattr(user32,'GetDpiForSystem') else 1
            form.ClientSize=Size(min(round(1320*ratio),int(area.Width*.94)),
                                 min(round(840*ratio),int(area.Height*.87)))
            form.MinimumSize=Size(min(round(880*ratio),area.Width),
                                  min(round(630*ratio),area.Height))
            if check:
                form.ShowInTaskbar=False
                form.Opacity=0
            else:
                form.WindowState=FormWindowState.Maximized
            w=WebView2()
            props=CoreWebView2CreationProperties()
            props.UserDataFolder=str(user_data) if user_data else str(LOCAL_HOME/'window')
            props.IsInPrivateModeEnabled=True
            props.AdditionalBrowserArguments='--disable-features=TranslateUI --disable-background-networking --disable-sync'
            w.CreationProperties=props
            w.Dock=DockStyle.Fill
            form.Controls.Add(w)
            tick=Timer()
            tick.Interval=90

            def show_workbench():
                large=any(r.get('catalogue') for r in getattr(manager,'history',()))
                content=page(manager,defer=large)
                if large or len(content.encode('utf8'))>1_980_000:
                    # Deliver data over WebView2 messages if the inline document would exceed 2 MB.
                    from buyer_data import snapshot
                    board,points=snapshot(columns_snapshot(),manager.last,history=manager.history,public_nutrition=getattr(manager,'public_nutrition',None))
                    state['deferred']=dict(board=board,points=points)
                    if not large:content=page(manager,defer=True)
                if len(content.encode('utf8'))>1_980_000:
                    raise ApiError('结果页面过大，无法在窗口中打开。')
                state.update(ready=False,expected=base64.b64encode(content.encode('utf8')).decode('ascii'))
                w.CoreWebView2.NavigateToString(content)

            def post(payload):
                core=w.CoreWebView2
                if core.Source=='about:blank' and state['ready']:
                    if state['settings']:
                        payload=dict(payload,panel='settings')
                    core.PostWebMessageAsJson(json.dumps(payload,ensure_ascii=False))

            def set_settings(opened):
                if opened==state['settings']:return
                info=manager.board_state()
                result=manager.state() if opened else None
                state['settings']=opened
                post(dict(panel='settings',opened=opened,config=info,result=result))

            def handle(sender,e):
                if e.Source!='about:blank' or sender.Source!='about:blank' or not state['ready'] or state['busy']:
                    return
                try:
                    raw=e.WebMessageAsJson
                    if len(raw)>16000:
                        raise ApiError('输入过长。')
                    packet=json.loads(raw)
                    cmd=packet.get('action')
                    if cmd=='go':
                        if packet.get('screen') in ('settings','workbench'):
                            set_settings(packet['screen']=='settings')
                        return
                    if state['settings']:
                        if packet.get('panel')!='settings' or cmd not in SETTINGS_COMMANDS:return
                    elif cmd not in ('lookup','localRead') or packet.get('panel'):
                        return
                    args=packet.get('data',{})
                    state['busy']=True
                    threading.Thread(target=work,args=(cmd,args),daemon=True).start()
                except (ApiError,VaultError) as ex:
                    state['busy']=False
                    post(dict(done=True,error=str(ex)))
                except Exception:
                    state['busy']=False
                    post(dict(done=True,error='无法打开所选页面。'))

            def timer(sender,e):
                if not state['ready']:
                    return
                while not events.empty():
                    event=events.get_nowait()
                    if event.get('done'):
                        state['busy']=False
                    post(event)
                if check:
                    try:
                        check(form,w.CoreWebView2,state,manager)
                    except Exception as err:
                        failed.append(err)
                        form.Close()

            def allow(sender,e):
                expected=state.pop('expected','')
                e.Cancel=not expected or e.IsUserInitiated or e.Uri!='data:text/html;charset=utf-8;base64,'+expected

            def popup(sender,e):
                e.Handled=True
                if (state['page']=='workbench' and e.IsUserInitiated and
                        explore.url_ok(e.Uri)):
                    os.startfile(e.Uri)

            def deny(sender,e):
                e.State=CoreWebView2PermissionState.Deny

            def frame(sender,e):
                e.Cancel=True

            def nav_done(sender,e):
                if not e.IsSuccess or sender.Source!='about:blank':
                    if not state['ready']:
                        failed.append(RuntimeError('Local page failed to load'))
                        form.Close()
                    return
                state['ready']=True
                info=manager.board_state() if hasattr(manager,'board_state') else {}
                post(dict(ready=True,config=info,result=state.pop('deferred',None)))
                if initial=='settings':set_settings(True)

            def init(sender,e):
                if not e.IsSuccess:
                    failed.append(RuntimeError('WebView2 initialization failed'))
                    form.Close()
                    return
                core=w.CoreWebView2
                s=core.Settings
                s.AreDevToolsEnabled=False
                s.AreBrowserAcceleratorKeysEnabled=False
                s.AreHostObjectsAllowed=False
                s.IsPasswordAutosaveEnabled=False
                s.IsGeneralAutofillEnabled=False
                s.IsWebMessageEnabled=True
                s.AreDefaultContextMenusEnabled=False
                s.IsStatusBarEnabled=False
                core.NavigationStarting+=allow
                core.FrameNavigationStarting+=frame
                core.NewWindowRequested+=popup
                core.WebMessageReceived+=handle
                core.NavigationCompleted+=nav_done
                core.PermissionRequested+=deny
                try:
                    show_workbench()
                except Exception as err:
                    failed.append(err)
                    form.Close()

            def start(sender,e):
                tick.Tick+=timer
                tick.Start()
                w.CoreWebView2InitializationCompleted+=init
                w.EnsureCoreWebView2Async(None)
            form.Shown+=start
            Application.Run(form)
            tick.Stop()
            w.Dispose()
            form.Dispose()
        except Exception as err:
            failed.append(err)
    th=Thread(ThreadStart(run_ui))
    th.SetApartmentState(ApartmentState.STA)
    th.Start()
    while th.IsAlive:
        th.Join(120)
    dllpath.close()
    if failed:
        raise failed[0]


if __name__=='__main__':
    import ctypes
    import msvcrt
    from vault import Vault
    try:
        lock=(Vault().path/'instance.lock').open('a+b')
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            raise ApiError('寻鲜窗口已经打开，请切换到该窗口。')
        launch('settings' if sys.argv[1:]==['settings'] else None)
    except Exception as error:
        message=str(error) if isinstance(error,(ApiError,VaultError)) else '无法启动本地窗口。请检查本机运行组件和 WebView2。'
        ctypes.windll.user32.MessageBoxW(None,message,'寻鲜',0x30)
