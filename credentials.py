"""OS-backed credentials for one reader service and exact API endpoint."""
import hashlib
from pathlib import Path
import subprocess
import sys
import threading

_lock = threading.RLock()
_UNAVAILABLE = '无法访问系统凭据库。请检查系统授权，或取消勾选后仅在当前页面使用。'


def _mac(action, account, data):
    helper = Path(__file__).resolve().parent / '.build' / 'JunranKeychain'
    result = subprocess.run([str(helper), action, account], input=data,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=60)
    if result.returncode == 3:
        return None
    if result.returncode:
        raise ValueError(_UNAVAILABLE)
    return result.stdout


def _windows(action, account, data):
    import ctypes as c
    from ctypes import wintypes as w

    class Credential(c.Structure):
        _fields_ = [
            ('Flags', w.DWORD), ('Type', w.DWORD), ('TargetName', w.LPWSTR),
            ('Comment', w.LPWSTR), ('LastWritten', w.FILETIME),
            ('CredentialBlobSize', w.DWORD), ('CredentialBlob', c.c_void_p),
            ('Persist', w.DWORD), ('AttributeCount', w.DWORD),
            ('Attributes', c.c_void_p), ('TargetAlias', w.LPWSTR),
            ('UserName', w.LPWSTR),
        ]

    api = c.WinDLL('Advapi32.dll', use_last_error=True)
    pointer = c.POINTER(Credential)
    api.CredWriteW.argtypes = [pointer, w.DWORD]
    api.CredReadW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.POINTER(pointer)]
    api.CredDeleteW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD]
    api.CredFree.argtypes = [c.c_void_p]
    api.CredFree.restype = None
    target = 'JunranReader/API/v1/' + account
    generic, local_machine, not_found = 1, 2, 1168
    if action == 'store':
        buf = c.create_string_buffer(data)
        try:
            cred = Credential(Type=generic, TargetName=target, UserName='JunranReader',
                              CredentialBlob=c.addressof(buf), CredentialBlobSize=len(data),
                              Persist=local_machine, Comment='俊然阅读器 API Key')
            if api.CredWriteW(c.byref(cred), 0):
                return b''
        finally:
            c.memset(c.addressof(buf), 0, len(buf))
    elif action == 'delete':
        if api.CredDeleteW(target, generic, 0):
            return b''
    else:
        result = pointer()
        if api.CredReadW(target, generic, 0, c.byref(result)):
            try:
                if action == 'exists':
                    return b''
                entry = result.contents
                return c.string_at(entry.CredentialBlob, entry.CredentialBlobSize)
            finally:
                api.CredFree(result)
    if action != 'store' and c.get_last_error() == not_found:
        return None
    raise ValueError(_UNAVAILABLE)


def _native(action, account, data=b''):
    try:
        if sys.platform == 'darwin':
            return _mac(action, account, data)
        if sys.platform == 'win32':
            return _windows(action, account, data)
    except (OSError, subprocess.SubprocessError):
        pass
    raise ValueError(_UNAVAILABLE)


def _account(opts):
    from provider import endpoint
    # Never accept a client-supplied credential identifier or a separate target URL.
    provider = opts.get('service', 'custom')
    if provider not in ('custom', 'deepseek'):
        raise ValueError('服务商不受支持')
    return hashlib.sha256((provider+'\n'+endpoint(opts)).encode()).hexdigest()


def manage(action, opts):
    """The UI can only see presence, never the stored credential."""
    from provider import normalize_key
    account = _account(opts)
    with _lock:
        if action == 'status':
            return {'saved': _native('exists', account) is not None}
        if action == 'save':
            key = normalize_key(opts.get('key', ''))
            if not key or len(key) > 2560:
                raise ValueError('请输入有效的 API Key（最多 2560 字符）。')
            _native('store', account, key.encode('ascii'))
            return {'saved': True}
        if action == 'delete':
            _native('delete', account)
            return {'saved': False}
    raise ValueError('不支持的凭据操作')


def resolve(opts):
    with _lock:
        data = _native('load', _account(opts))
    if not data:
        raise ValueError('本机未找到该接口的密钥，请重新输入。')
    try:
        return data.decode('ascii')
    except UnicodeError:
        raise ValueError('保存的密钥不可用，请重新输入。') from None
