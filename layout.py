from project import *
import numpy as np
from PIL import ImageFilter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

def font_setup():
    if 'Song' in pdfmetrics.getRegisteredFontNames():return
    for name,index in [('Song',4),('Hei',1)]:
        mac=Path('/System/Library/Fonts/Supplemental/Songti.ttc')
        win=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        choices=[(mac,index),(win/'simsun.ttc',0),(win/'msyh.ttc',0),(win/'simhei.ttf',0)]
        for path,face in choices:
            if not path.is_file():continue
            try:font=TTFont(name,str(path),subfontIndex=face)
            except Exception:continue
            break
        else:font=TTFont(name,io.BytesIO(fitz.Font('china-s').buffer))
        pdfmetrics.registerFont(font)

def lines_for(text,font,size,width):
    result=[]
    for para in text.splitlines():
        line=''
        for token in re.findall(r"\d+°(?:\d+′(?:\d+″)?)?|[a-zA-Z0-9.,'%$’\-]+|.",para):
            if pdfmetrics.stringWidth(token,font,size)>width:
                parts=list(token)
            else:parts=[token]
            for s in parts:
                if line and pdfmetrics.stringWidth(line+s,font,size)>width:
                    if s in '。，；：、？！）》”' and len(line)>1:
                        result.append(line[:-1]);line=line[-1]
                    else:result.append(line);line=''
                line+=s
        if line:result.append(line)
    return result

def plan(b,w,h):
    style=b['style']
    font='Hei' if style in ('title','sub','head') else 'Song'
    size=dict(title=20,sub=13,head=9,body=12.5,row=10.8,label=8).get(style,10)
    text=b['zh'].strip()
    if style=='body':
        text='　　'+text
    while size>2:
        lines=lines_for(text,font,size,w)
        if (1+max(0,len(lines)-1)*1.23)*size<=h and max((pdfmetrics.stringWidth(l,font,size) for l in lines),default=0)<=w:
            return font,size,lines
        size-=.25
    return font,0,[]

def render(base,book,only=None,labels=False):
    font_setup();warn=[]
    out=fitz.open(base/'原件.pdf')
    if only:out.select([only-1])
    try:
        for p in book['pages']:
            n=p['n']
            if only and n!=only:continue
            w,h=p['width'],p['height']
            dest=out[0 if only else n-1]
            if dest.rotation:dest.remove_rotation()
            buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=(w,h))
            sheet=Image.open(base/f'{n:03}/page.jpg').convert('RGB')
            rng=np.random.default_rng(n)
            tasks=[]
            for b in p['blocks']:
                if not b['zh'].strip() or (b['kind']=='map' and not labels):continue
                x,y,r,d=[max(0,min(1,t))*m for t,m in zip(b['box'],(w,h,w,h))]
                wid,ht=r-x,d-y
                font,size,lines=plan(b,wid-.8,ht-.4)
                if size<5.5:warn.append(b['id']+(' 未能容纳，保留原文' if not size else ' 字号偏小'))
                if not size:continue
                crop=sheet.crop((int(x/w*sheet.width),int(y/h*sheet.height),int(r/w*sheet.width),int(d/h*sheet.height)))
                # Estimate paper colour per region. Keep the original scan beneath the overlay.
                small=crop.resize((max(1,int(wid/12)),max(1,int(ht/12))),Image.Resampling.NEAREST)
                color=np.percentile(np.array(crop.resize((min(300,crop.width),min(200,crop.height)),Image.Resampling.NEAREST)),72,axis=(0,1))
                tone=np.clip(np.array(small,dtype=float),color-3,color+3).astype('uint8')
                patch=Image.fromarray(tone).resize((max(1,int(wid*2)),max(1,int(ht*2))),Image.Resampling.BICUBIC)
                data=np.array(patch,dtype=float)+rng.normal(0,3,(patch.height,patch.width,1))
                bg=Image.fromarray(np.clip(data,0,255).astype('uint8'))
                c.drawImage(ImageReader(bg),x,h-d,wid,ht)
                tasks.append((b,font,size,lines,x,y,wid,ht))
            c.setFillColorRGB(.145,.124,.095)
            for b,font,size,lines,x,y,wid,ht in tasks:
                c.setFont(font,size)
                lead=min(size*1.65,(ht-size-.4)/max(1,len(lines)-1))
                offset=(ht-size-lead*(len(lines)-1))/2
                for j,line in enumerate(lines):
                    baseline=h-y-offset-size*.84-lead*j
                    if b['style'] in ('title','sub','head','label'):c.drawCentredString(x+wid/2,baseline,line)
                    else:c.drawString(x+.4,baseline,line)
            c.showPage();c.save()
            if tasks:
                with fitz.open(stream=buf.getvalue(),filetype='pdf') as overlay:dest.show_pdf_page(dest.rect,overlay,0)
    except Exception:
        out.close()
        raise
    if only:
        data=out[0].get_pixmap(matrix=fitz.Matrix(2.4,2.4)).tobytes('jpeg',jpg_quality=92)
    else:
        out.set_toc([[1,p['title'],p['n']] for p in book['pages']])
        data=out.tobytes(garbage=3,deflate=True)
    out.close()
    return data,warn
