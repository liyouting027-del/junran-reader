import hashlib, io, json, re, shutil, subprocess, sys, os, tempfile, time, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.deps'))
import pymupdf as fitz
from PIL import Image
LIB=Path(os.environ.get('JUNRAN_LIBRARY',ROOT/'资料库')).expanduser().resolve()
VISION=ROOT/'.build/vision'

def dumps(x):return json.dumps(x,ensure_ascii=False,indent=2)
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(value if isinstance(value,bytes) else (value if isinstance(value,str) else dumps(value)).encode())
    os.replace(f.name,path)

def ocr(path,second=False):
    if os.name=='nt':
        # A failure in native WinRT must not take down the HTTP server.
        args=[sys.executable,'-X','utf8','-B',str(ROOT/'win_ocr.py'),str(path)]
        if second:args.append('--second')
        proc=subprocess.run(args,capture_output=True,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
        if proc.returncode:
            detail=proc.stderr.decode('utf-8',errors='replace').strip().splitlines()
            raise ValueError(detail[-1][:200] if detail else f'Windows OCR 退出码 {proc.returncode}')
        return json.loads(proc.stdout)
    args=[str(VISION),str(path)]+(['--correct'] if second else [])
    proc=subprocess.run(args,capture_output=True,timeout=180)
    if proc.returncode:raise ValueError('本机文字识别失败。'+proc.stderr.decode()[:160])
    return json.loads(proc.stdout)
def normalized(rect,w,h):
    return [round(a/b,6) for a,b in zip(rect,(w,h,w,h))]
def recognize_page(home,image,progress):
    rows=[]
    errors=[]
    for second,file in [(False,'ocr.json'),(True,'check.json')]:
        target=home/file
        try:
            if not target.exists():
                progress('复核拼写' if second else '识别原字')
                result=ocr(image,second)
                if result:
                    write(target,result)
            else:
                result=read(target)
            rows.append(result)
        except (ValueError, RuntimeError, ImportError, OSError, subprocess.SubprocessError) as exc:
            errors.append(str(exc)[:200] or type(exc).__name__)
            rows.append([])
            if not second and not (home/'check.json').exists():
                break
    text=rows[0] or (rows[1] if len(rows)>1 else [])
    if not text:
        message=errors[0] if errors else '未检测到可识别的文字。'
        return [],message
    return text,''

def extract(src,name,progress=print):
    with src.open('rb') as stream:
        sha=hashlib.file_digest(stream,'sha256').hexdigest()
    base=LIB/sha[:12]
    base.mkdir(parents=True,exist_ok=True)
    if (base/'book.json').exists():return base
    if src.resolve()!=base/'原件.pdf':shutil.copyfile(src,base/'原件.pdf')
    pages=[]
    with fitz.open(base/'原件.pdf') as doc:
        if doc.needs_pass or not len(doc):raise ValueError('需要未加密、有页面的 PDF')
        for i,page in enumerate(doc,1):
            progress(f'提取版面 · {i} / {len(doc)}')
            w,h=page.rect.width,page.rect.height
            home=base/f'{i:03}';home.mkdir(exist_ok=True)
            assets=[]
            for k,info in enumerate(page.get_image_info(xrefs=True),1):
                x=info['xref']
                if not x:continue
                obj=doc.extract_image(x)
                dest=home/f'原图{k:02}.{obj["ext"]}'
                write(dest,obj['image'])
                box=normalized(fitz.Rect(info['bbox'])*page.rotation_matrix,w,h)
                assets.append(dict(path=dest.name,box=box,xref=x))
            full=next((a for a in assets if max(abs(x-y) for x,y in zip(a['box'],[0,0,1,1]))<0.001),None)
            # Render the page, including any annotations or overlaid text.
            pix=page.get_pixmap(matrix=fitz.Matrix(2200/max(w,h),2200/max(w,h)))
            im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
            im.save(home/'page.jpg',quality=94)
            im.thumbnail((200,300));im.save(home/'thumb.jpg',quality=83)
            text=[dict(text=b[4].strip(),box=normalized(fitz.Rect(b[:4])*page.rotation_matrix,w,h),confidence=1) for b in page.get_text('blocks',sort=True) if b[6]==0 and b[4].strip()]
            scan=not text or (full and sum(len(l['text']) for l in text)<40)
            warning=''
            if scan:
                image=home/full['path'] if full and full['path'].endswith(('.jpg','.jpeg')) and not page.rotation else home/'page.jpg'
                rows,warning=recognize_page(home,image,lambda msg:progress(f'{msg} · {i} / {len(doc)}'))
                text=rows or text
            write(home/'lines.json',text)
            pages.append(dict(n=i,width=w,height=h,scan=bool(scan),assets=assets,ocrWarning=warning))
    write(base/'pages.json',dict(name=name,id=sha[:12],sha=sha,pages=pages))
    return base
if __name__=='__main__':
    src=Path(sys.argv[1]); print(extract(src,src.stem))
