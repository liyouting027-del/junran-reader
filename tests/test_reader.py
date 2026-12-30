import tempfile, unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import *
import project,archive
from unittest.mock import patch

class Reader(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name)
        for mod in (archive,project):
            pt=patch.object(mod,'LIB',self.dir)
            pt.start();self.addCleanup(pt.stop)
        f=self.dir/'test.pdf'
        c=canvas.Canvas(str(f),pagesize=(400,540))
        c.drawString(24,500,'Sample English Text 123')
        c.drawString(24,460,'Second paragraph for test.')
        c.showPage();c.save()
        self.base=extract(f,'Test',lambda t:None)
        initialize(self.base)
        self.book=read(self.base/'book.json')
        self.b=self.book['pages'][0]['blocks'][0]
    def act(self,a,**d):
        return changes(self.book,a,dict(id=self.b['id'],**d))
    def test_roundtrip(self):
        self.assertTrue((self.base/'原文.md').exists())
        self.act('edit',zh='英文字样123',note='测试',status=2)
        self.act('apply',items=[dict(id=self.b['id'],zh='覆盖')])
        self.assertEqual(read(self.base/'book.json')['pages'][0]['blocks'][0]['zh'],'英文字样123')
        raw,warn=render(self.base,self.book)
        with fitz.open(stream=raw,filetype='pdf') as pdf:
            self.assertIn('英文字样',pdf[0].get_text())
        self.act('undo')
        self.assertFalse(self.b['zh'])
    def test_regions(self):
        self.act('add',page=1,box=[.4,.5,.8,.7],kind='map')
        self.assertEqual(len(read(self.base/'001/图文定位.json')['blocks']),1)
        self.act('split',at=.5,src='New',src2='Other',zh='',zh2='')
        self.act('merge')
        self.assertIn('Other',self.b['src'])
        self.act('recover',page=1)
        self.assertEqual(self.b['src'],'New')
        self.act('hide');self.act('recover',page=1)
        self.assertEqual(self.book['pages'][0]['blocks'][0]['id'],self.b['id'])
    def test_term(self):
        self.act('edit',zh='样本123')
        self.act('term',src='English',zh='英文',desc='',confirmed=True)
        self.assertTrue(any('英文' in s for s in self.b['alerts']))
        self.assertIn('英文',ai_request(self.book,[self.b['id']],True))
    def test_prompt_and_model(self):
        from unittest.mock import MagicMock
        class Mock:
            def open(s,req,timeout):
                assert 'Sample English' in req.data.decode()
                return io.BytesIO(dumps(dict(choices=[dict(message=dict(content=dumps({'items':[dict(id=self.b['id'],zh='文本123')]})))] )).encode())
        with patch('urllib.request.build_opener',return_value=Mock()):
            res=translate(ai_request(self.book,[self.b['id']],False),dict(url='http://127.0.0.1:8000/v1/chat/completions',model='demo'))
        self.act('apply',**res)
        self.assertEqual(self.b['zh'],'文本123')
if __name__=='__main__':unittest.main()
