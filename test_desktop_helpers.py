"""Desktop helper unit tests and Windows-native synthetic HDROP exercise."""
import tempfile,time,sys,unittest
from pathlib import Path
from desktop_tools import valid_scale,geometry_for,fit_ratio,dropped_pdfs,dropped_archives,WindowsFileDrop,WM_DROPFILES,MAX_DROP

class HelpersTest(unittest.TestCase):
    def test_scale_and_geometry(self):
        for p in (None,False,110,'150',201):self.assertEqual(valid_scale(p),100)
        self.assertEqual(valid_scale(150),150)
        self.assertEqual(fit_ratio(3840,2160,2,(1100,700)),2)
        self.assertLess(fit_ratio(1920,1080,2,(1100,700)),2)
        for screen in ((3840,2160),(1920,1080),(1280,720)):
            w,h,mw,mh=geometry_for(*screen,2)
            self.assertLessEqual(mw,w);self.assertLessEqual(mh,h)
            self.assertLessEqual(w,screen[0]-40);self.assertLessEqual(h,screen[1]-76)
    def test_drop_validation(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);pdf=base/'città test.PDF';pdf.touch()
            jpg=base/'foto.JPG';jpg.touch()
            other=base/'test.exe';other.touch()
            self.assertEqual(dropped_pdfs([str(pdf),str(jpg),str(pdf),str(other),str(base/'missing.pdf')]),[pdf.resolve()])
            self.assertEqual(dropped_archives([str(jpg),str(base),str(other)],{'.jpg'}),([base.resolve()],1))
    @unittest.skipUnless(sys.platform=='win32','Native Windows shell protocol required')
    def test_native_hdrop(self):
        import ctypes as c
        from ctypes import wintypes as w
        import tkinter as tk
        class DROPFILES(c.Structure):
            _fields_=[('pFiles',w.DWORD),('pt',w.POINT),('fNC',w.BOOL),('fWide',w.BOOL)]
        kernel=c.WinDLL('kernel32',use_last_error=True)
        kernel.GlobalAlloc.argtypes=[w.UINT,c.c_size_t];kernel.GlobalAlloc.restype=w.HANDLE
        kernel.GlobalLock.argtypes=[w.HANDLE];kernel.GlobalLock.restype=c.c_void_p
        kernel.GlobalUnlock.argtypes=[w.HANDLE];kernel.GlobalUnlock.restype=w.BOOL
        kernel.GlobalFree.argtypes=[w.HANDLE];kernel.GlobalFree.restype=w.HANDLE
        user=c.WinDLL('user32',use_last_error=True)
        user.SendMessageW.argtypes=[w.HWND,w.UINT,c.c_size_t,c.c_ssize_t];user.SendMessageW.restype=c.c_ssize_t
        def drop(hwnd,paths):
            hdr=DROPFILES(c.sizeof(DROPFILES),w.POINT(0,0),False,True)
            data=bytes(hdr)+('\0'.join(paths)+'\0\0').encode('utf-16-le')
            handle=kernel.GlobalAlloc(2,len(data));self.assertTrue(handle)
            addr=kernel.GlobalLock(handle)
            if not addr:kernel.GlobalFree(handle);self.fail('GlobalLock failed')
            c.memmove(addr,data,len(data));kernel.GlobalUnlock(handle)
            # Receiver owns and frees the handle via DragFinish.
            user.SendMessageW(hwnd,WM_DROPFILES,handle,0)
        root=tk.Tk();received=[];native=WindowsFileDrop(root,received.append)
        try:
            root.update();self.assertTrue(native.active)
            with tempfile.TemporaryDirectory() as d:
                paths=[str(Path(d)/'città foto.jpg'),str(Path(d)/'file A.pdf')]
                for path in paths:Path(path).touch()
                drop(native.hwnd,paths)
                deadline=time.monotonic()+3
                while not received and time.monotonic()<deadline:root.update();time.sleep(.02)
                self.assertEqual(received,[tuple(paths)])
                drop(native.hwnd,paths[:1]*(MAX_DROP+1))
                deadline=time.monotonic()+.3
                while time.monotonic()<deadline:root.update();time.sleep(.02)
                self.assertEqual(len(received),1)
        finally:native.close();root.destroy()

if __name__=='__main__':unittest.main()
