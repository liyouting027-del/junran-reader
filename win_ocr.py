"""Offline Windows OCR using the installed Windows language packs."""
import asyncio
from PIL import Image, ImageOps

def lines_from_result(result,w,h):
    rows=[]
    for line in result.lines:
        boxes=[word.bounding_rect for word in line.words]
        if not boxes or not line.text.strip():continue
        box=[min(b.x for b in boxes)/w,min(b.y for b in boxes)/h,
             max(b.x+b.width for b in boxes)/w,max(b.y+b.height for b in boxes)/h]
        rows.append(dict(text=line.text,box=[max(0,min(1,x)) for x in box],
                         confidence=1,alternatives=[]))
    return rows

async def _run(path,second):
    import winrt.windows.foundation
    import winrt.windows.foundation.collections
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
    english=Language('en-US')
    engine=OcrEngine.try_create_from_language(english) if OcrEngine.is_language_supported(english) else None
    if engine is None:engine=OcrEngine.try_create_from_user_profile_languages()
    if engine is None:raise ValueError('Windows 缺少 OCR 语言包。请在语言设置中添加英语文字识别功能。')
    limit=min(4000,OcrEngine.max_image_dimension)
    with Image.open(path) as img:
        im=img.convert('L')
    im.thumbnail((limit,limit))
    if second:im=ImageOps.autocontrast(im,cutoff=1)
    w,h=im.size
    # Use four bytes per pixel so odd page widths have aligned row strides.
    pixels=im.convert('RGBA').tobytes('raw','BGRA')
    bmp=SoftwareBitmap.create_copy_from_buffer(pixels,BitmapPixelFormat.BGRA8,w,h)
    try:return lines_from_result(await engine.recognize_async(bmp),w,h)
    finally:bmp.close()

def recognize(path,second=False):
    from winrt.runtime import init_apartment,uninit_apartment,ApartmentType
    init_apartment(ApartmentType.MULTI_THREADED)
    try:return asyncio.run(_run(path,second))
    finally:uninit_apartment()

if __name__=='__main__':
    import sys,json
    try:
        print(json.dumps(recognize(sys.argv[1],'--second' in sys.argv)))
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}',file=sys.stderr)
        sys.exit(1)
