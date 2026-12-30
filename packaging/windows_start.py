"""Entrypoint for the self-contained Windows distribution."""
from pathlib import Path
import os,sys,tempfile,webbrowser,time,threading
root=Path(__file__).resolve().parents[1]
os.environ['JUNRAN_LIBRARY']=str(root/'资料库')
os.environ['SSL_CERT_FILE']=str(root/'runtime/packages/certifi/cacert.pem')
os.environ['PORT']='18797'
import app
import ctypes
import json
import subprocess
import urllib.request
from ctypes import wintypes

def shortcut():
    # Resolve the real desktop, including OneDrive-redirected desktops.
    desktop=ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None,0x10,None,0,desktop):
        raise OSError('无法定位桌面。')
    link=Path(desktop.value)/'俊然阅读器.lnk'
    if link.exists():
        print('桌面已有俊然阅读器快捷方式。')
        return
    env=dict(os.environ,JR_HOME=str(root),JR_LINK=str(link))
    script=r"""
    $ErrorActionPreference='Stop'
    $shortcut=(New-Object -ComObject WScript.Shell).CreateShortcut($env:JR_LINK)
    $shortcut.TargetPath=Join-Path $env:JR_HOME 'runtime\python.exe'
    $shortcut.WorkingDirectory=$env:JR_HOME
    $shortcut.Arguments='-X utf8 -u -B "reader\start.py"'
    $shortcut.IconLocation=(Join-Path $env:JR_HOME 'reader\reader.ico') + ',0'
    $shortcut.Save()
    """
    powershell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-Command',script],env=env,check=True)
    if not link.is_file():raise OSError('未能创建快捷方式。')
    print('已创建桌面快捷方式。双击「俊然阅读器」即可开始阅读。')

def reopen():
    import msvcrt
    with (app.LIB/'.junran.lock').open('a+b') as guard:
        guard.seek(0)
        try:msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:pass
        else:
            guard.seek(0)
            msvcrt.locking(guard.fileno(),msvcrt.LK_UNLCK,1)
            return False
    for attempt in range(30):
        try:
            addr=(app.LIB/'.junran-port').read_text('ascii').strip()
            url='http://127.0.0.1:'+str(int(addr))+'/'
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url+'health',timeout=1) as response:
                if json.load(response).get('app')=='junran-reader':
                    webbrowser.open(url)
                    return True
        except (OSError,ValueError):
            pass
        time.sleep(.2)
    return False


def check():
    from PIL import Image, ImageDraw, ImageFont
    print('检查 PDF 解析、中文字体与排版…')
    app.font_setup()
    with tempfile.TemporaryDirectory() as temp:
        home=Path(temp)
        pdf=home/'sample.pdf'
        c=app.canvas.Canvas(str(pdf))
        c.setFont('Song',16)
        c.drawString(50,500,'俊然阅读器')
        c.showPage();c.save()
        with app.fitz.open(pdf) as d:
            assert '俊然阅读器' in d[0].get_text()
        print('排版检查通过，正在检查 Windows 文字识别…')
        image=Image.new('RGB',(1100,250),'white')
        font=ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts/arial.ttf'),54)
        ImageDraw.Draw(image).text((40,65),'CUSTOMS REPORT 1897',font=font,fill='black')
        image.save(home/'scan.png')
        lines=app.ocr(home/'scan.png')
        if not lines:raise ValueError('未能识别测试文字，请确认安装 Windows 英语 OCR 语言包。')
        print('系统识别结果',lines[0]['text'])
    print('本机自检完成。')

if __name__=='__main__':
    if '--shortcut' in sys.argv:
        shortcut()
    elif '--test' in sys.argv:
        check()
    else:
        app.LIB.mkdir(exist_ok=True,parents=True)
        if reopen():sys.exit(0)
        print('俊然阅读器 · 本机运行。请保持此窗口开启，按 Ctrl+C 停止。')
        sys.argv.append('--open')
        sys.exit(app.serve())
