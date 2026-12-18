"""Per-user Windows DPAPI storage. No portable or unencrypted fallback."""
import ctypes
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import tempfile


class VaultError(ValueError):
    pass


class Blob(ctypes.Structure):
    _fields_=[('count',wt.DWORD),('data',ctypes.c_void_p)]


def _dpapi(value, scope, decrypt=False):
    if os.name!='nt':
        raise VaultError('需要 Windows 当前用户的数据保护服务。')
    crypt=ctypes.WinDLL('crypt32',use_last_error=True)
    free=ctypes.WinDLL('kernel32',use_last_error=True).LocalFree
    free.argtypes=[ctypes.c_void_p]
    free.restype=ctypes.c_void_p
    fn=crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    ptr=ctypes.POINTER(Blob)
    fn.argtypes=[ptr,ctypes.c_void_p,ptr,ctypes.c_void_p,ctypes.c_void_p,wt.DWORD,ptr]
    fn.restype=wt.BOOL
    data=ctypes.create_string_buffer(value)
    label=('Xunxian/1/'+scope).encode()
    extra=ctypes.create_string_buffer(label)
    dest=Blob()
    src=Blob(len(value),ctypes.addressof(data))
    entropy=Blob(len(label),ctypes.addressof(extra))
    try:
        # CRYPTPROTECT_UI_FORBIDDEN only. Deliberately no LOCAL_MACHINE flag.
        if not fn(ctypes.byref(src),None,ctypes.byref(entropy),None,None,1,ctypes.byref(dest)):
            raise VaultError('Windows 无法解密或保护本机数据，原文件已保留。请使用原 Windows 用户。')
        return ctypes.string_at(dest.data,dest.count)
    finally:
        ctypes.memset(data,0,len(value))
        if dest.data:
            ctypes.memset(dest.data,0,dest.count)
            free(dest.data)


class Vault:
    def __init__(self,folder=None):
        profile='Xunxian-Public'
        self.path=Path(folder) if folder else Path(os.environ['LOCALAPPDATA'])/profile/'private'
        self.path.mkdir(parents=True,exist_ok=True)

    def read(self,slot):
        file=self.path/(slot+'.bin')
        if not file.exists():
            return None
        try:
            return json.loads(_dpapi(file.read_bytes(),slot,True))
        except VaultError:
            raise
        except (ValueError,OSError,UnicodeError):
            raise VaultError('无法读取本机加密文件，已停止操作并保留原文件。') from None

    def write(self,slot,value):
        encoded=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode('utf8')
        encrypted=_dpapi(encoded,slot)
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path,delete=False,suffix='.part') as fp:
                tmp=Path(fp.name)
                fp.write(encrypted)
                fp.flush()
                os.fsync(fp.fileno())
            # Readers / Windows scanners can briefly hold a handle without FILE_SHARE_DELETE.
            import time
            for attempt in range(9):
                try:
                    os.replace(tmp,self.path/(slot+'.bin'))
                    break
                except PermissionError:
                    if attempt==8:raise
                    time.sleep(.02*(attempt+1))
        except OSError:
            raise VaultError('写入本机加密文件失败，请检查目录权限和磁盘空间。') from None
        finally:
            if tmp and tmp.exists():
                tmp.unlink(missing_ok=True)

    def forget_result(self):
        (self.path/'board.bin').unlink(missing_ok=True)
        (self.path/'last.bin').unlink(missing_ok=True)
