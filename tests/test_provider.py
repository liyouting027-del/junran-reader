from unittest import TestCase,main
from unittest.mock import patch
from pathlib import Path
import io,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import provider
from win_ocr import lines_from_result
from types import SimpleNamespace

class TestConfig(TestCase):
    def test_deepseek(self):
        opts=dict(service='deepseek',url=provider.DEEPSEEK,model='deepseek-flash',key='dummy')
        with patch('urllib.request.build_opener') as mocked:
            call=mocked.return_value.open
            call.return_value=io.BytesIO(b'{"choices":[{"message":{"content":"OK"}}]}')
            self.assertTrue(provider.probe(opts)['ok'])
            req=call.call_args.args[0]
            self.assertEqual(req.full_url,'https://api.deepseek.com/chat/completions')
            self.assertEqual(req.headers['Authorization'],'Bearer dummy')
            self.assertEqual(json.loads(req.data)['messages'],[dict(role='user',content='Please reply only with OK.')])
            call.return_value=io.BytesIO(b'{"data":[{"id":"deepseek-flash"}]}')
            self.assertEqual(provider.models(opts)['models'],['deepseek-flash'])
            self.assertEqual(call.call_args.args[0].full_url,'https://api.deepseek.com/models')
            call.return_value=io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content='{"items":[]}'))])).encode())
            provider.translate('translate',opts)
            self.assertIn('response_format',json.loads(call.call_args.args[0].data))
    def test_custom(self):
        for url in ('https://example.org/v1','http://localhost:11434/v1','http://127.0.0.1:8080'):
            for suffix in ['','/','/chat/completions/']:
                self.assertEqual(provider.endpoint({'url':url+suffix}),url+'/chat/completions')
        for url in ('file:///tmp/test','http://example.org/v1','https://example.org/?secret=test','https://user@host/api'):
            with self.assertRaises(ValueError):provider.endpoint({'url':url})
        with self.assertRaises(ValueError):provider.endpoint(dict(service='deepseek',url='https://example.com'))
    def test_windows_coordinates(self):
        rect=SimpleNamespace(x=1,y=2,width=3,height=4)
        line=SimpleNamespace(text='Test',words=[SimpleNamespace(bounding_rect=rect)])
        self.assertEqual(lines_from_result(SimpleNamespace(lines=[line]),10,10)[0]['box'],[.1,.2,.4,.6])
if __name__=='__main__':main()
