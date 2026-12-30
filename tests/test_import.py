from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app,archive,project

class TestScan(TestCase):
    def test_scan_missing_ocr_and_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            lib=Path(directory)
            src=lib/'扫描件.pdf'
            with archive.fitz.open() as doc:
                image=lib/'page.png'
                archive.Image.new('RGB',(301,431),'white').save(image)
                doc.new_page().insert_image(archive.fitz.Rect(0,0,595,842),filename=str(image),keep_proportion=False)
                doc.new_page().insert_text((50,70),'Customs 1897')
                doc.save(src)
            with patch.object(archive,'LIB',lib),patch.object(project,'LIB',lib),patch.object(app,'LIB',lib):
                with patch.object(archive,'ocr',side_effect=OSError('系统 OCR 不可用')):
                    app.import_file('test',src,'扫描件')
                base=lib/app.jobs['test']['id']
                book=archive.read(base/'book.json')
                self.assertIn('OCR',book['pages'][0]['ocrWarning'])
                self.assertEqual(book['pages'][1]['blocks'][0]['src'],'Customs 1897')
                row=dict(text='CUSTOMS',box=[.1,.1,.8,.2],confidence=1)
                with patch.object(archive,'ocr',side_effect=[[row],RuntimeError('second pass')]):
                    updated=app.retry_page(base,book['rev'],1)
                self.assertEqual(updated['pages'][0]['blocks'][0]['src'],'CUSTOMS')
                self.assertFalse(updated['pages'][0]['ocrWarning'])
                self.assertEqual(updated['pages'][1],book['pages'][1])
