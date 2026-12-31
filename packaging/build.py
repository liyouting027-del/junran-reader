"""Build local offline distributions, taking platform wheels from .build."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json, os, plistlib, shutil, struct, subprocess, sys, tempfile

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'.build'
TITLE='俊然阅读器'
FILES='app.py credentials.py archive.py layout.py provider.py project.py win_ocr.py'.split()
def code(dst):
    dst.mkdir(parents=True,exist_ok=True)
    for file in FILES:shutil.copy2(ROOT/file,dst/file)
    shutil.copytree(ROOT/'web',dst/'web')
    shutil.copy2(ROOT/'使用说明.md',dst/'使用说明.md')

def wheels(src,dst):
    packages=list(src.glob('*.whl'))
    if not packages:raise FileNotFoundError(src)
    for package in packages:
        with ZipFile(package) as f:
            f.extractall(dst)
    # Wheels in this build use a common root, with no external install step.
    assert not list(dst.glob('*.data'))
    assert all((dst/name).exists() for name in ['reportlab','numpy','PIL','pymupdf','certifi'])
    for item in dst.rglob('*'):
        if item.suffix in ('.so','.dylib'):item.chmod(0o755)

def icns(out):
    parts=[]
    for n,a,b in [(16,'icp4','ic11'),(32,'icp5','ic12'),(128,'ic07','ic13'),(256,'ic08','ic14'),(512,'ic09','ic10')]:
        for tag,suffix in ((a,''),(b,'@2x')):
            data=(BUILD/'Reader.iconset'/f'icon_{n}x{n}{suffix}.png').read_bytes()
            parts.append(struct.pack('>4sI',tag.encode(),len(data)+8)+data)
    payload=b''.join(parts)
    out.write_bytes(struct.pack('>4sI',b'icns',len(payload)+8)+payload)

def mac(parent):
    app=parent/(TITLE+'.app')
    contents=app/'Contents'
    bins=contents/'MacOS';bins.mkdir(parents=True)
    base=contents/'Resources';base.mkdir()
    info={'CFBundleName':TITLE,'CFBundleDisplayName':TITLE,'CFBundlePackageType':'APPL',
          'CFBundleIdentifier':'local.junran.reader','CFBundleExecutable':'JunranReader',
          'CFBundleIconFile':'Reader.icns','CFBundleVersion':'3','CFBundleShortVersionString':'1.3',
          'NSAppTransportSecurity':{'NSAllowsLocalNetworking':True},'CFBundleDevelopmentRegion':'zh_CN',
          'LSMinimumSystemVersion':'14.0','NSHighResolutionCapable':True,
          'NSDesktopFolderUsageDescription':'在阅读器旁的资料库读取和保存您导入的书稿。'}
    (contents/'Info.plist').write_bytes(plistlib.dumps(info))
    icns(base/'Reader.icns')
    subprocess.run(['swiftc','-target','arm64-apple-macosx14.0','-module-cache-path',
                    str(BUILD/'cache'),str(ROOT/'packaging/main.swift'),
                    '-o',str(bins/'JunranReader')],check=True)
    reader=base/'reader'
    code(reader)
    (reader/'.build').mkdir()
    subprocess.run(['swiftc','-target','arm64-apple-macosx14.0','-module-cache-path',
                    str(BUILD/'cache'),str(ROOT/'packaging/Keychain.swift'),
                    '-o',str(reader/'.build/JunranKeychain')],check=True)
    shutil.copy2(BUILD/'vision-release',reader/'.build'/'vision')
    source=Path(os.environ.get('MAC_PYTHON',Path.home()/'.local/share/uv/python/cpython-3.12-macos-aarch64-none'))
    runtime=base/'runtime'
    (runtime/'bin').mkdir(parents=True)
    shutil.copy2(source/'bin/python3.12',runtime/'bin/python3.12')
    lib=runtime/'lib/python3.12'
    shutil.copytree(source/'lib/python3.12',lib,ignore=shutil.ignore_patterns('site-packages','__pycache__','*.pyc','ensurepip','idlelib','tkinter','turtledemo'))
    wheels(BUILD/'mac-wheels',lib/'site-packages')
    for attr in ('com.apple.FinderInfo','com.apple.ResourceFork'):
        subprocess.run(['xattr','-rd',attr,str(app)],stderr=subprocess.DEVNULL)
    subprocess.run(['codesign','--force','--sign','-',str(app)],check=True)
    subprocess.run(['codesign','--verify','--strict','--deep',str(app)],check=True)
    subprocess.run([str(runtime/'bin/python3.12'),'-I','-B','-c',"import sys;sys.path.insert(0,'.');import app;app.font_setup();print(app.fitz.VersionBind,sys.prefix)"],cwd=reader,check=True)
    return app

def windows(dst):
    runtime=dst/'runtime'
    runtime.mkdir()
    with ZipFile(BUILD/'win/python.zip') as z:z.extractall(runtime)
    (runtime/'python312._pth').write_bytes(b'python312.zip\r\n.\r\npackages\r\n..\\reader\r\nimport site\r\n')
    packages=runtime/'packages'
    wheels(BUILD/'win/wheels',packages)
    # NumPy ships its own MSVC C++ redistributable. MuPDF needs the standard DLL name.
    shutil.copy2(next((packages/'numpy.libs').glob('msvcp140-*.dll')),runtime/'msvcp140.dll')
    code(dst/'reader')
    shutil.copy2(ROOT/'packaging/windows_start.py',dst/'reader'/'start.py')
    (dst/('启动'+TITLE+'.cmd')).write_bytes(b'@echo off\r\nsetlocal\r\ncd /d "%~dp0"\r\nchcp 65001 >nul\r\n".\\runtime\\python.exe" -X utf8 -u -B ".\\reader\\start.py"\r\nif errorlevel 1 pause\r\n')
    from PIL import Image
    with Image.open(BUILD/'Reader.iconset/icon_512x512.png') as icon:
        icon.save(dst/'reader/reader.ico',format='ICO',sizes=[(s,s) for s in (16,32,48,64,128,256)])
    (dst/'创建桌面快捷方式.cmd').write_bytes(b'@echo off\r\nsetlocal\r\ncd /d "%~dp0"\r\nchcp 65001 >nul\r\n".\\runtime\\python.exe" -X utf8 -u -B ".\\reader\\start.py" --shortcut\r\npause\r\n')
    (dst/'本机自检.cmd').write_bytes(b'@echo off\r\nsetlocal\r\ncd /d "%~dp0"\r\nchcp 65001 >nul\r\n".\\runtime\\python.exe" -X utf8 -u -B ".\\reader\\start.py" --test\r\npause\r\n')

def bundle(stage,label):
    target=ROOT/(TITLE+'-'+label+'.zip')
    shutil.copy2(ROOT/'使用说明.md',stage/'使用说明.md')
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        shutil.copy2(ROOT/name,stage/name)
    (stage/'资料库').mkdir()
    with ZipFile(target,'w',ZIP_DEFLATED,compresslevel=5) as z:
        for p in stage.rglob('*'):
            z.write(p,Path(TITLE)/p.relative_to(stage))
    print(target,target.stat().st_size)

if __name__=='__main__':
    for target in sys.argv[1:] or ('win','mac'):
        with tempfile.TemporaryDirectory(dir='/private/tmp' if target=='mac' else BUILD) as tmp:
            dst=Path(tmp)
            if target=='win':
                windows(dst);bundle(dst,'Windows-x64-1.2')
            elif target=='mac':
                app=mac(dst)
                bundle(dst,'macOS-arm64-1.3')
                dest=ROOT/app.name
                if dest.exists():
                    backup=Path(tempfile.mkdtemp(dir=BUILD,prefix='previous-'))
                    dest.rename(backup/app.name)
                shutil.move(str(app),str(dest))
