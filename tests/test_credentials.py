import io, json, sys, unittest, uuid
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import credentials, provider

class TestCredentials(unittest.TestCase):
    def setUp(self):
        self.opts=dict(service='custom',url='https://example.org/v1',model='test',key='demo-secret')
        self.keys={}
        def native(action,account,data=None):
            if action=='store':self.keys[account]=data
            if action=='delete':self.keys.pop(account,None)
            return self.keys.get(account)
        test=patch.object(credentials,'_native',native)
        test.start()
        self.addCleanup(test.stop)

    def test_manage(self):
        opts=self.opts
        self.assertEqual(credentials.manage('status',opts),{'saved':False})
        self.assertEqual(credentials.manage('save',opts),{'saved':True})
        self.assertEqual(credentials.manage('status',opts),{'saved':True})
        with self.assertRaises(ValueError):credentials.manage('load',opts)
        self.assertEqual(credentials.resolve(dict(opts,model='another')),opts['key'])
        self.assertEqual(credentials.resolve(dict(opts,url=opts['url']+'/chat/completions')),opts['key'])
        self.assertEqual(credentials.manage('delete',opts),{'saved':False})
        with self.assertRaises(ValueError):credentials.resolve(opts)

    def test_isolation(self):
        credentials.manage('save',self.opts)
        for url in ['https://example.org/v2','https://other.example.org/v1','https://example.org:8443/v1']:
            with self.assertRaises(ValueError):credentials.resolve(dict(self.opts,url=url))
        official=dict(self.opts,url=provider.DEEPSEEK,service='deepseek')
        credentials.manage('save',official)
        self.assertFalse(credentials.manage('status',dict(official,service='custom'))['saved'])
        with self.assertRaises(ValueError):credentials.manage('save',dict(self.opts,key='bad\nkey'))

    def test_send_saved(self):
        credentials.manage('save',self.opts)
        with patch('urllib.request.build_opener') as op:
            call=op.return_value.open
            for opts,expected in [(dict(key=''),None),(dict(key='',useSaved=True),'Bearer demo-secret'),(dict(key='new',useSaved=True),'Bearer new')]:
                call.return_value=io.BytesIO(b'{"data":[{"id":"test"}]}')
                provider.models(dict(self.opts,**opts))
                self.assertEqual(call.call_args.args[0].headers.get('Authorization'),expected)
            with self.assertRaises(ValueError):
                provider.probe(dict(self.opts,key='',useSaved=True,url='https://other.example.org'))
            self.assertEqual(call.call_count,3)

if __name__=='__main__':
    unittest.main()
