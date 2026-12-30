"""OpenAI-compatible chat endpoints. Resolve saved credentials only at the point of use."""
import credentials
import base64
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit

DEEPSEEK='https://api.deepseek.com'

def endpoint(opts):
    base=opts.get('url','').strip().rstrip('/')
    if opts.get('service')=='deepseek':
        if base and base not in (DEEPSEEK,DEEPSEEK+'/chat/completions'):
            raise ValueError('DeepSeek 预设只连接官方地址。其他提供方请切换到自定义。')
        base=DEEPSEEK
    parsed=urlsplit(base)
    if (not parsed.hostname or parsed.username is not None or parsed.query or parsed.fragment
        or re.search(r'[\s\\?#@]',base) or not base.isascii()
        or not (parsed.scheme=='https' or parsed.scheme=='http' and parsed.hostname in {'127.0.0.1','localhost','::1'})):
        raise ValueError('请输入 HTTPS 地址或本机 HTTP 地址，不要包含密钥和查询参数。')
    if parsed.port==0:raise ValueError('端口无效')
    if base.endswith('/chat/completions'):return base
    return base+'/chat/completions'

class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def normalize_key(key):
    if not isinstance(key,str):raise ValueError('API Key 格式无效。')
    key=key.strip()
    if key.lower().startswith('bearer '):key=key[7:].strip()
    if key and (not key.isascii() or not key.isprintable() or re.search(r'\s',key)):
        raise ValueError('请检查 API Key 是否包含空格或特殊字符。')
    return key

def request(opts,body=None,timeout=130):
    url=endpoint(opts)
    key=normalize_key(opts.get('key',''))
    if not key and opts.get('useSaved') is True:
        key=normalize_key(credentials.resolve(opts))
    if not key and urlsplit(url).hostname=='api.deepseek.com':raise ValueError('请填写 DeepSeek API Key。')
    headers={'Content-Type':'application/json','Accept':'application/json'}
    if key:headers['Authorization']='Bearer '+key
    if body is None:url=url.removesuffix('/chat/completions')+'/models'
    req=urllib.request.Request(url,data=None if body is None else json.dumps(body).encode(),headers=headers)
    try:
        with urllib.request.build_opener(Direct).open(req,timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        tips={400:'参数不兼容，请核对模型和图片支持情况。',401:'密钥无效，请检查服务商和 API Key。',402:'余额不足。',403:'没有访问权限。',404:'接口或模型不存在，请检查地址和模型名。',422:'模型不支持此请求格式。',429:'请求过于频繁或额度不足。'}
        raise ValueError(f'HTTP {exc.code} · '+tips.get(exc.code,'服务未接受请求，请检查地址或稍后重试。')) from None
    except TimeoutError:raise ValueError('服务响应超时，请稍后重试或减少选中的段落。') from None
    except urllib.error.URLError:raise ValueError('无法连接，请检查接口地址、网络和证书。') from None
    except (ValueError,UnicodeError):raise ValueError('接口未返回 JSON，请确认填写的是 API 地址。') from None

def models(opts):
    data=request(opts,timeout=20)
    if not isinstance(data,dict):raise ValueError('该服务未提供模型列表，请手动输入模型名。')
    names=[m['id'] for m in data.get('data',[]) if isinstance(m,dict) and isinstance(m.get('id'),str)]
    if not names:raise ValueError('未获取到模型列表，可手动输入模型名。')
    return {'models':names}

def chat(opts,content,probe=False):
    model=opts.get('model','').strip()
    if not model:raise ValueError('请填写模型名称。')
    body=dict(model=model,messages=[dict(role='user',content=content)],stream=False)
    if urlsplit(endpoint(opts)).hostname=='api.deepseek.com':
        body['thinking']={'type':'disabled'}
        if not probe:body['response_format']={'type':'json_object'}
    result=request(opts,body,timeout=40 if probe else 180)
    try:
        choice=result['choices'][0]
        if choice.get('finish_reason')=='length':raise ValueError('回复被截断，请缩小翻译范围。')
        msg=choice['message']['content']
        if not isinstance(msg,str) or not msg.strip():raise KeyError
        return msg.strip()
    except (AttributeError,IndexError,KeyError,TypeError):
        raise ValueError('未收到文字答复，请检查模型是否支持 Chat Completions。') from None

def probe(opts):
    chat(opts,'Please reply only with OK.',True)
    return {'ok':True}

def translate(prompt,opts,image=None):
    content=prompt
    if image:
        raw=base64.b64encode(image.read_bytes()).decode()
        content=[dict(type='text',text=prompt),dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+raw))]
    s=chat(opts,content)
    try:
        data=json.loads(re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$','',s.strip()))
        if not isinstance(data,dict) or not isinstance(data.get('items'),list):raise ValueError
        return data
    except ValueError:raise ValueError('模型未按约定返回译段，请改用较小的范围重试。') from None
