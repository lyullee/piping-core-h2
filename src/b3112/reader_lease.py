'See the public API and extraction documentation.'
import os


class _ReadLease:
    def __init__(self, handle, close):
        self._handle = handle
        self._close = close

    def close(self):
        handle = self._handle
        if handle is not None:
            self._handle = None
            self._close(handle)


def acquire_read_lease(path):
    if os.name != 'nt':
        return None
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                       wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL
    name = str(path.resolve())
    if not name.startswith('\\\\?\\'):
        name='\\\\?\\UNC\\'+name[2:] if name.startswith('\\\\') else '\\\\?\\'+name
    
    
    handle = create(name, 0x80000000, 0x00000001, None, 3, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return _ReadLease(handle, close)
