import json
import socket
import tempfile
import unittest
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile
import deep_sources as ds


class DeepSourcesTest(unittest.TestCase):
    def setUp(self):
        self.old = ds._CACHE
        self.tmp = tempfile.TemporaryDirectory()
        ds.configure(self.tmp.name)

    def tearDown(self):
        ds._CACHE = self.old
        self.tmp.cleanup()

    def test_official_attachment_and_wrapped_form(self):
        src = ('<form><input value="hidden"><p>品种对照</p>'
               '<a href="/zxfile/reader?file=https://zys.moa.gov.cn/a.doc">品种附件</a></form>')
        doc = ds._parse(src.encode(),'https://zys.moa.gov.cn/gsgg/1.htm')
        self.assertIn('品种对照',doc['text'])
        self.assertEqual(doc['attachments'],['https://zys.moa.gov.cn/a.doc'])

    def test_no_private_network_or_credentials(self):
        for value in ('ftp://gov.cn/a', 'https://127.1/x', 'http://user:pw@x.cn/a',
                      'https://localhost/a', 'https://a.cn:8888/x',
                      'https://a.cn/x?API_KEY=abc', 'https://x.gov.cn.evil.test/',
                      'http://x.cn/abc.exe', 'file:///C:/example'):
            self.assertFalse(ds._public(value), value)
        with patch.object(socket, 'getaddrinfo',return_value=[(2,1,6,'',('10.0.0.1',443))]):
            with self.assertRaises(ValueError):
                ds._addresses('www.moa.gov.cn',443)
        with patch.object(socket,'getaddrinfo',return_value=[(2,1,6,'',('198.18.0.1',443))]):
            for h,p in [('www.moa.gov.cn.invalid',443),('x.org',443),('www.moa.gov.cn',80)]:
                with self.assertRaises(ValueError):
                    ds._addresses(h,p)
            self.assertTrue(ds._addresses('www.moa.gov.cn',443))
        with patch.object(ds,'_fetch') as fetch:
            with self.assertRaises(ValueError):
                ds.search('品种 token=none')
            fetch.assert_not_called()

    def test_html_with_attachment_and_utf8(self):
        body = '''<html><title>产区试验</title><body><script>alert(1)</script>
          <p>第一年</p><table><tr><th>品种</th><th>可滴定酸(%)</th></tr>
          <tr><td>1号</td><td>0.45</td></tr><tr><td>2号</td><td>0.72</td></tr></table>
          <a href="/1.pdf">试验表</a><a href="http://127.0.0.1/s.pdf">非公开</a>
          </body></html>'''.encode()
        url = 'https://www.moa.gov.cn/a'
        with patch.object(ds,'_fetch',return_value=(body,url,'text/html')) as fetch:
            doc=ds.read_document(url)
            self.assertEqual(doc,ds.read_document(url))
            fetch.assert_called_once()
        self.assertIn('品种 | 可滴定酸(%)',doc['text'])
        self.assertIn('1号 | 0.45\n2号 | 0.72',doc['text'])
        self.assertNotIn('alert',doc['text'])
        self.assertEqual(doc['attachments'],['https://www.moa.gov.cn/1.pdf'])

    def test_pdf_page(self):
        url='https://www.moa.gov.cn/a.pdf#page=5'
        with patch.object(ds,'_pdf_text',return_value='五')as pdf:
            self.assertEqual(ds._parse(b'%PDF',url)['text'],'五')
            pdf.assert_called_once_with(b'%PDF',5)

    def test_document_table(self):
        src=BytesIO()
        with ZipFile(src,'w') as z:
            z.writestr('word/document.xml',
                '<w:document xmlns:w="urn:w"><w:body><w:p><w:t>试验</w:t></w:p>'
                '<w:tbl><w:tr><w:tc>名称</w:tc><w:tc>含量</w:tc></w:tr>'
                '<w:tr><w:tc>甲</w:tc><w:tc>20%</w:tc></w:tr></w:tbl></w:body></w:document>')
        doc=ds._parse(src.getvalue(),'https://www.moa.gov.cn/a.docx')
        self.assertEqual(doc['kind'],'docx')
        self.assertIn('名称 | 含量\n甲 | 20%',doc['text'])

    def test_throttled_failure(self):
        with patch.object(ds,'_fetch',side_effect=TimeoutError())as reader:
            with self.assertRaises(TimeoutError):
                ds.read_document('https://example.org/a')
            with self.assertRaises(ValueError):
                ds.read_document('https://example.org/a')
            reader.assert_called_once()

    def test_query_cache_and_abstract_boundaries(self):
        def fetch(url,**kw):
            if 'api.openalex.org' in url:
                body=json.dumps({'results':[{'id':'https://openalex.org/W23','title':'甲果研究',
                    'abstract_inverted_index':{'含量':[1],'甲果':[0]}}]}).encode()
            elif 'sou.china' in url:
                body=('var docArr = [{"title":["<em>甲果</em>新品种"],"url":"http://www.chinanews.com.cn/a"}];').encode()
            elif 'crossref.org' in url:
                body=json.dumps({'message':{'items':[{'title':['乙果研究'],'URL':'https://doi.org/other'}]}}).encode()
            else:
                body='<html><a href="/new.htm">新品种甲果选育</a></html>'.encode()
            return body,url,'text/html'
        with patch.object(ds,'_fetch',side_effect=fetch) as wire:
            result=ds.search('甲果 选育',limit=9)
            first=wire.call_count
            self.assertEqual(ds.search('甲果 选育',limit=9),result)
            self.assertTrue(all('甲果' in x['title']for x in result))
            self.assertIn('中国新闻网',[x['source']for x in result])
            doc=ds.read_document('https://openalex.org/W23')
            self.assertEqual(doc['kind'],'abstract')
            self.assertIn('甲果 含量',doc['text'])
            self.assertEqual(first,wire.call_count)

    def test_merged_cells_do_not_shift_analytes(self):
        url='https://www.moa.gov.cn/crop'
        pg='<html><table><tr><th>品种</th><th>编号</th><th>总酸</th></tr>'
        pg+='<tr><th rowspan="2">一号</th><td>A</td><td>0.2%</td></tr>'
        pg+='<tr><td>B</td><td>0.4%</td></tr></table></html>'
        out=ds._parse(pg.encode(),url)
        self.assertIn('一号 | A | 0.2%\n| B | 0.4%',out['text'])
        self.assertEqual(list(ds._table([['甲',0]])),['甲 | 0'])

    def test_xlsx_keeps_sheet_names_and_units(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest('optional openpyxl unavailable')
        wb=openpyxl.Workbook()
        ws=wb.active
        ws.title='果肉'
        ws.append(['样品','维生素C (mg/kg)'])
        ws.append(['测试一号',0])
        b=BytesIO()
        wb.save(b)
        wb.close()
        doc=ds._parse(b.getvalue(),'https://www.moa.gov.cn/report.xlsx')
        self.assertIn('【工作表】果肉\n样品 | 维生素C (mg/kg)\n测试一号 | 0',doc['text'])
