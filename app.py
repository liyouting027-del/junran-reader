from layout import *
import credentials
import threading, mimetypes, zipfile, uuid, webbrowser, signal, errno
from urllib.parse import urlsplit,parse_qs,unquote,quote
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
lock=threading.RLock()
jobs={}

def folder(key):
    if not re.fullmatch('[0-9a-f]{12}',key):raise ValueError('项目编号不正确')
    return LIB/key

def changes(book,action,d):
    byid={b['id']:b for b in all_blocks(book)}
    def edit(b,fields):
        prev={k:b.get(k) for k in fields if fields[k]!=b.get(k)}
        if not prev:return
        b['history'].append(dict(time=time.strftime('%Y-%m-%d %H:%M'),before=prev))
        b.update(fields)
    def coords():
        a,b,c,e=map(float,d['box'])
        if not (0<=a<c<=1 and 0<=b<e<=1):raise ValueError('请在页面内重新框选')
        return [a,b,c,e]
    if action=='edit':
        b=byid[d['id']]
        attrs={k:str(d[k]).strip() for k in ['src','zh','note','kind','style'] if k in d}
        if 'star' in d:attrs['star']=bool(d['star'])
        if 'box' in d:attrs['box']=coords()
        if 'status' in d:
            if d['status'] not in [0,1,2]:raise ValueError('状态无效')
            if d['status'] and not attrs.get('zh',b['zh']):raise ValueError('请先填写译文')
            attrs['status']=d['status']
        elif set(attrs)&{'zh','src'}:attrs['status']=0
        edit(b,attrs)
    elif action=='undo':
        b=byid[d['id']]
        if b['history']:b.update(b['history'].pop()['before'])
    elif action=='add':
        p=book['pages'][int(d['page'])-1]
        b=defaults(dict(id=f"P{p['n']:03}-"+uuid.uuid4().hex[:6],box=coords(),kind=d['kind'],style='body' if d['kind']=='text' else 'label'))
        p['blocks'].append(b);p['blocks'].sort(key=lambda a:(round(a['box'][1],2),a['box'][0]))
        book['added']=b['id']
    elif action=='split':
        b=byid[d['id']]
        p=next(p for p in book['pages'] if b in p['blocks'])
        split=float(d['at'])
        x,y,r,v=b['box']
        if not 0.02<split<0.98:raise ValueError('请选择 2% 到 98% 之间的位置')
        mid=y+(v-y)*split
        second=defaults(dict(id=b['id'].split('-')[0]+'-'+uuid.uuid4().hex[:6],kind=b['kind'],style=b['style'],box=[x,mid,r,v],src=d['src2'],zh=d['zh2']))
        b.update(src=d['src'],zh=d['zh'],box=[x,y,r,mid],status=0)
        p['blocks'].insert(p['blocks'].index(b)+1,second)
    elif action in ('merge','hide','recover'):
        if action=='recover':
            p=book['pages'][d['page']-1]
            if not p.get('removed'):raise ValueError('无可恢复的段落')
            entry=p['removed'].pop()
            if entry.get('merged'):
                old=entry['merged']
                current=byid.get(old['id'])
                if not current or current!=entry['after']:
                    p['removed'].append(entry)
                    raise ValueError('合并后已有修改，请先撤销该段编辑')
                current.update(old)
            p['blocks'].insert(entry['index'],entry['block'])
        else:
            import copy
            b=byid[d['id']]
            p=next(p for p in book['pages'] if b in p['blocks'])
            pos=p['blocks'].index(b)+(action=='merge')
            if pos>=len(p['blocks']):raise ValueError('已是最后一段')
            removed=p['blocks'].pop(pos)
            entry=dict(index=pos,block=removed)
            if action=='merge':
                entry['merged']=copy.deepcopy(b)
                for k in ['src','zh','note','issue','hint']:
                    b[k]=(b[k]+(' ' if k=='src' else '\n')+removed[k]).strip()
                b['star']=b['star'] or removed['star']
                b['box']=[f(a,c) for a,c,f in zip(b['box'],removed['box'],[min,min,max,max])]
                b.update(status=0,history=[])
                audit(book)
                entry['after']=copy.deepcopy(b)
            p.setdefault('removed',[]).append(entry)
    elif action=='classify':
        p=book['pages'][int(d['page'])-1]
        kind=d['kind']
        if kind not in ('text','map','table'):raise ValueError('未知类型')
        for b in p['blocks']:
            if b['status']!=2 and b['style']!='head':
                edit(b,dict(kind=kind,style='body' if kind=='text' else 'label'))
    elif action=='term':
        t={k:str(d[k]).strip() for k in ['src','zh','desc']}
        if not t['src'] or (d['confirmed'] and not t['zh']):raise ValueError('请填写原词和译名')
        t.update(confirmed=bool(d['confirmed']))
        if 'idx' in d:book['terms'][int(d['idx'])]=t
        else:book['terms'].append(t)
    elif action=='apply':
        for r in d['items']:
            b=byid[r['id']]
            if b['status']==2 or not r['zh'].strip():continue
            note=str(r.get('note','')).strip()
            edit(b,dict(zh=r['zh'].strip(),status=0,issue=(b['issue']+' '+note).strip()))
        known={t['src'].casefold() for t in book['terms']}
        for t in d.get('terms',[]):
            s=str(t['src']).strip()
            if s and s.casefold() not in known:
                book['terms'].append(dict(src=s,zh=str(t.get('zh','')),desc=str(t.get('desc','')),confirmed=False))
                known.add(s.casefold())
    else:raise ValueError('操作无效')
    commit(book)
    return book

def retry_page(base,rev,page):
    book=read(base/'book.json')
    if book['rev']!=rev:raise ValueError('请刷新后重试。')
    p=book['pages'][page-1]
    if not p.get('ocrWarning'):raise ValueError('本页已完成识别。')
    home=base/f'{page:03}'
    lines,error=recognize_page(home,home/'page.jpg',lambda s:None)
    if error:raise ValueError(error)
    known={(b['src'],tuple(b['box'])) for b in p['blocks']}
    for line in lines:
        if (line['text'],tuple(line['box'])) in known:continue
        b=defaults(dict(id=f'P{page:03}-'+uuid.uuid4().hex[:8],box=line['box'],src=line['text']))
        p['blocks'].append(b)
    p['blocks'].sort(key=lambda b:(round(b['box'][1],2),b['box'][0]))
    p['ocrWarning']=''
    write(home/'lines.json',lines)
    commit(book)
    return book

def import_file(job,tmp,name):
    try:
        with lock:
            base=extract(tmp,name,lambda s:jobs.update({job:dict(message=s)}))
            initialize(base)
            jobs[job]=dict(id=base.name)
    except PermissionError:
        jobs[job]=dict(error='资料库无法写入，请完整解压到有写入权限的本地目录，关闭占用文件的程序。')
    except fitz.FileDataError:
        jobs[job]=dict(error='无法解析 PDF，请确认文件完整，能用系统阅读器打开。')
    except Exception as e:jobs[job]=dict(error=str(e) or type(e).__name__)
    finally:tmp.unlink(missing_ok=True)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,raw,mime='application/json',name=None):
        if not isinstance(raw,bytes):raw=dumps(raw).encode()
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(raw)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; frame-ancestors 'none'")
        if name:self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(name))
        self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        host=self.headers.get('Host')
        if host!=f'127.0.0.1:{self.server.server_port}' or (self.command=='POST' and (self.headers.get('X-Reader')!='1' or self.headers.get('Origin','http://'+host)!='http://'+host)):
            return self.send_error(403)
        try:self.handle_request()
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:
            self.send(dict(error=str(e) or '操作未完成'))
    do_POST=do_GET
    def handle_request(self):
        u=urlsplit(self.path);path=u.path
        q={k:v[-1] for k,v in parse_qs(u.query).items()}
        if path in ['/','/ui.js','/style.css']:
            file=ROOT/'web'/(path[1:] or 'index.html')
            return self.send(file.read_bytes(),mimetypes.guess_type(file)[0]+';charset=utf-8')
        if path=='/health':return self.send(dict(app='junran-reader',version='1.3' if sys.platform=='darwin' else '1.2'))
        if path in ('/models','/probe','/credentials') and self.command=='POST':
            size=int(self.headers['Content-Length'])
            if size>16384:raise ValueError('接口配置过长')
            data=json.loads(self.rfile.read(size))
            opts=data['opts']
            if path=='/credentials':
                return self.send(credentials.manage(data.get('action'),opts))
            return self.send((probe if path=='/probe' else models)(opts))
        if path=='/books':
            return self.send([dict(id=i.parent.name,name=read(i)['name']) for i in sorted(LIB.glob('*/book.json'))])
        if path=='/job':return self.send(jobs[q['job']])
        if path=='/import' and self.command=='POST':
            size=int(self.headers['Content-Length'])
            if not 0<size<=2048*1024**2:raise ValueError('文件大小须在 2 GB 以内')
            tmp=LIB/('.导入-'+uuid.uuid4().hex+'.pdf')
            with tmp.open('wb') as f:
                while size:
                    chunk=self.rfile.read(min(size,2**20))
                    if not chunk:raise ValueError('上传中断')
                    f.write(chunk);size-=len(chunk)
            job=uuid.uuid4().hex;jobs[job]=dict(message='读取文件')
            threading.Thread(target=import_file,args=(job,tmp,q['name']),daemon=False).start()
            return self.send(dict(job=job))
        base=folder(q['book'])
        if path in ['/page','/thumb','/raw']:
            home=base/f"{int(q['p']):03}"
            if path=='/raw':return self.send(read(home/'lines.json'))
            if path=='/page' and q.get('original')=='1' and (home/'原图01.jpeg').exists():
                return self.send((home/'原图01.jpeg').read_bytes(),'image/jpeg')
            return self.send((home/(path[1:]+'.jpg')).read_bytes(),'image/jpeg')
        if path=='/book':return self.send((base/'book.json').read_bytes())
        if path=='/retry-ocr' and self.command=='POST':
            data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            with lock:
                return self.send(retry_page(base,data['rev'],int(q['p'])))
        if path=='/preview':
            with lock:
                data,_=render(base,read(base/'book.json'),int(q['p']),q.get('labels')=='1')
            return self.send(data,'image/jpeg')
        if path=='/file':
            file=q['file']
            if file not in ['原文.md','对照.md','我的笔记.md','译本.pdf','项目.zip','专名表.json']:raise ValueError('文件名无效')
            return self.send((base/file).read_bytes(),'application/octet-stream',file)
        if self.command!='POST':return self.send_error(404)
        d=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        with lock:
            book=read(base/'book.json')
            if book['rev']!=d['rev']:raise ValueError('另一个窗口已更新此书。请复制未保存内容，刷新后重试。')
            if path=='/pdf':
                data,warn=render(base,book,labels=d.get('labels',False))
                write(base/'译本.pdf',data)
                write(base/'排版提示.json',dict(rev=book['rev'],issues=warn))
                return self.send(dict(warnings=warn))
            if path=='/zip':
                with zipfile.ZipFile(base/'项目.zip','w',zipfile.ZIP_DEFLATED) as z:
                    for file in base.rglob('*'):
                        if file.is_file() and file.suffix!='.zip' and file.name not in ['译本.pdf','排版提示.json']:
                            z.write(file,file.relative_to(base))
                return self.send({})
            if path not in ['/task','/ai']:return self.send(changes(book,path[1:],d))
        prompt=ai_request(book,d['ids'],d['review'])
        if path=='/task':return self.send(dict(prompt=prompt))
        image=base/f"{int(d['page']):03}"/'page.jpg' if d['image'] else None
        return self.send(translate(prompt,d['opts'],image))
class LocalServer(ThreadingHTTPServer):
    request_queue_size=64
    # Complete in-flight saves before releasing the library.
    daemon_threads=False

def serve():
    LIB.mkdir(parents=True,exist_ok=True)
    guard=(LIB/'.junran.lock').open('a+',encoding='utf-8')
    try:
        if os.name=='nt':
            import msvcrt
            guard.seek(0)
            msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        print('资料库正在使用，请先打开已有窗口。',file=sys.stderr)
        return 1
    port=int(os.environ.get('PORT','18797'))
    try:server=LocalServer(('127.0.0.1',port),Handler)
    except OSError as ex:
        if ex.errno!=errno.EADDRINUSE:raise
        server=LocalServer(('127.0.0.1',0),Handler)
    url=f'http://127.0.0.1:{server.server_port}/'

    if os.name=='nt':
        write(LIB/'.junran-port',str(server.server_port))
    stopping=threading.Event()
    def stop(*args):
        if not stopping.is_set():
            stopping.set()
            threading.Thread(target=server.shutdown,daemon=True).start()
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    if '--desktop' in sys.argv:
        parent=os.getppid()
        def watch_parent():
            while not stopping.wait(2):
                if os.getppid()!=parent or parent==1:
                    stop()
                    return
        threading.Thread(target=watch_parent,daemon=True).start()
    print('俊然阅读器已启动 '+url,flush=True)
    if '--open' in sys.argv:webbrowser.open(url)
    try:server.serve_forever(poll_interval=.2)
    finally:
        server.server_close()
        guard.close()
    return 0

if __name__=='__main__':sys.exit(serve())
