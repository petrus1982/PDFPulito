"""Dependency-free Windows desktop helpers shared by Pietro Morena Software.
No network calls, elevated privileges, registry writes, or document modification.
"""
from __future__ import annotations
from collections import deque
from pathlib import Path
import sys

SCALES=(100,125,150,175,200)
WM_DROPFILES=0x0233
WM_NCDESTROY=0x0082
MAX_DROP=256


def valid_scale(value):
    return value if type(value) is int and value in SCALES else 100


def prepare_dpi():
    """Use system DPI awareness before creating Tk. Never change OS settings.
    If a manifest or host already set awareness, respect it.
    """
    if sys.platform!='win32':return
    try:
        import ctypes
        set_context=ctypes.WinDLL('user32',use_last_error=True).SetProcessDpiAwarenessContext
        set_context.argtypes=[ctypes.c_void_p];set_context.restype=ctypes.c_int
        set_context(ctypes.c_void_p(-2)) # DPI_AWARENESS_CONTEXT_SYSTEM_AWARE
    except (AttributeError,OSError):pass


def geometry_for(screen_w,screen_h,ratio,desired=(1480,900),minimum=(1100,700)):
    """Return desired/minimum window dimensions constrained to visible screen."""
    ratio=max(.75,min(4,float(ratio)))
    maxw=max(300,screen_w-40);maxh=max(240,screen_h-76)
    width=min(maxw,round(desired[0]*ratio));height=min(maxh,round(desired[1]*ratio))
    return width,height,min(width,round(minimum[0]*ratio)),min(height,round(minimum[1]*ratio))


def fit_ratio(screen_w,screen_h,requested,minimum):
    """Fit the requested text scale to the minimum workspace, avoiding clipped controls.
    Retain at least 90% logical scale even on very small screens.
    """
    cap=max(.9,min((screen_w-40)/minimum[0],(screen_h-76)/minimum[1]))
    return min(max(.75,min(4,float(requested))),cap)


def setup_window(root,percent,desired=(1480,900),minimum=(1100,700)):
    """Scale points relative to Tk's system DPI, before creating controls."""
    current=float(root.tk.call('tk','scaling'));scale=current*valid_scale(percent)/100
    requested=scale*72/96
    ratio=fit_ratio(root.winfo_screenwidth(),root.winfo_screenheight(),requested,minimum)
    root.tk.call('tk','scaling',ratio*96/72)
    root.scale_limited=ratio<requested-.02
    w,h,mw,mh=geometry_for(root.winfo_screenwidth(),root.winfo_screenheight(),ratio,desired,minimum)
    root.geometry(f'{w}x{h}');root.minsize(mw,mh)
    return ratio


def scaled(ratio,n):return max(1,round(n*ratio))


def cycle_focus(root,widgets,reverse=False):
    """Move keyboard focus through visible, enabled primary panes."""
    available=[]
    for w in widgets:
        try:
            if w.winfo_viewable() and str(w.cget('state'))!='disabled':available.append(w)
        except Exception:
            try:
                if w.winfo_viewable():available.append(w)
            except Exception:pass
    if not available:return 'break'
    current=root.focus_get()
    try:i=available.index(current);n=(i+(-1 if reverse else 1))%len(available)
    except ValueError:n=len(available)-1 if reverse else 0
    available[n].focus_set();return 'break'


def dropped_pdfs(paths):
    result=[]
    for name in paths[:MAX_DROP]:
        try:
            p=Path(name)
            if p.suffix.casefold()=='.pdf' and p.is_file():
                p=p.resolve(strict=True)
                if p not in result:result.append(p)
        except (OSError,ValueError):continue
    return result


def dropped_archives(paths,extensions):
    """Return folders and count photo-file inputs; callers ask before including parents."""
    result=[];photos=0
    for name in paths[:MAX_DROP]:
        try:
            p=Path(name)
            if p.is_file() and p.suffix.casefold() in extensions:p=p.parent;photos+=1
            elif not p.is_dir():continue
            p=p.resolve(strict=True)
            if p not in result:result.append(p)
        except (OSError,ValueError):continue
    return result,photos


class WindowsFileDrop:
    """Use the documented Shell HDROP protocol on the same thread as Tk.
    Native callback copies paths only; all UI work occurs in a normal Tk timer.
    No low-level hooks, message-filter changes, or permission escalation.
    """
    def __init__(self,root,callback):
        self.root=root;self.callback=callback;self.pending=deque(maxlen=4);self.timer=None
        self.hwnd=None;self.proc=None;self.active=False
        if sys.platform!='win32':return
        try:self._attach()
        except (OSError,AttributeError,RuntimeError,ValueError):self.close()

    def _attach(self):
        import ctypes as c
        from ctypes import wintypes as w
        self.c=c;self.shell=c.WinDLL('shell32',use_last_error=True);self.user=c.WinDLL('user32',use_last_error=True);self.com=c.WinDLL('comctl32',use_last_error=True)
        SIZE=c.c_size_t;SSIZE=c.c_ssize_t;HWND=w.HWND;UINT=w.UINT
        PROCTYPE=c.WINFUNCTYPE(SSIZE,HWND,UINT,SIZE,SSIZE,SIZE,SIZE)
        self.user.GetAncestor.argtypes=[HWND,UINT];self.user.GetAncestor.restype=HWND
        self.shell.DragAcceptFiles.argtypes=[HWND,w.BOOL];self.shell.DragAcceptFiles.restype=None
        self.shell.DragQueryFileW.argtypes=[w.HANDLE,UINT,w.LPWSTR,UINT];self.shell.DragQueryFileW.restype=UINT
        self.shell.DragFinish.argtypes=[w.HANDLE];self.shell.DragFinish.restype=None
        self.com.SetWindowSubclass.argtypes=[HWND,PROCTYPE,SIZE,SIZE];self.com.SetWindowSubclass.restype=w.BOOL
        self.com.RemoveWindowSubclass.argtypes=[HWND,PROCTYPE,SIZE];self.com.RemoveWindowSubclass.restype=w.BOOL
        self.com.DefSubclassProc.argtypes=[HWND,UINT,SIZE,SSIZE];self.com.DefSubclassProc.restype=SSIZE
        self.root.update_idletasks();hwnd=self.user.GetAncestor(self.root.winfo_id(),2) # GA_ROOT
        if not hwnd:raise RuntimeError('No desktop window')
        def proc(h,msg,wp,lp,ident,ref):
            if msg==WM_DROPFILES:
                try:
                    n=self.shell.DragQueryFileW(wp,0xFFFFFFFF,None,0)
                    files=[]
                    # Reject an oversized drop as a whole; never silently truncate.
                    if 0<n<=MAX_DROP:
                        for i in range(n):
                            length=self.shell.DragQueryFileW(wp,i,None,0)
                            if not 0<length<=32767:continue
                            buf=c.create_unicode_buffer(length+1)
                            if self.shell.DragQueryFileW(wp,i,buf,length+1)==length:files.append(buf.value)
                    if files:self.pending.append(tuple(files))
                except Exception:pass
                finally:self.shell.DragFinish(wp)
                return 0
            if msg==WM_NCDESTROY:
                self.shell.DragAcceptFiles(h,False);self.com.RemoveWindowSubclass(h,self.proc,1);self.active=False;self.hwnd=None
            return self.com.DefSubclassProc(h,msg,wp,lp)
        self.proc=PROCTYPE(proc)
        if not self.com.SetWindowSubclass(hwnd,self.proc,1,0):raise RuntimeError('Cannot register file drop')
        self.hwnd=hwnd;self.shell.DragAcceptFiles(hwnd,True);self.active=True;self.timer=self.root.after(100,self._poll)

    def _poll(self):
        self.timer=None
        if not self.active:return
        try:
            if self.pending:self.callback(self.pending.popleft())
        finally:
            if self.active:self.timer=self.root.after(100,self._poll)

    def close(self):
        self.active=False;self.pending.clear()
        if self.timer is not None:
            try:self.root.after_cancel(self.timer)
            except Exception:pass
            self.timer=None
        if self.hwnd and self.proc:
            self.shell.DragAcceptFiles(self.hwnd,False);self.com.RemoveWindowSubclass(self.hwnd,self.proc,1);self.hwnd=None
        # Retain proc until root destruction, avoiding a dangling native reference.
