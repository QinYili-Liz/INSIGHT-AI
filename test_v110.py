"""V1.1 local intake and navigation regression tests. Synthetic data only."""
import ast,io,json,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
from modules import material_intake as m
from modules import research_studio_core as core
from modules import research_studio_provider as provider
ROOT=Path(__file__).resolve().parent

def make_docx(text):
    f=io.BytesIO()
    with zipfile.ZipFile(f,"w") as z:
        z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>'+text+'</w:t></w:r></w:p></w:body></w:document>')
    return f.getvalue()

def make_xlsx():
    wb=Workbook();ws=wb.active;ws.title="Reviews";ws.append(["comment","rating"]);ws.append(["喜欢设计",5]);ws.append(["价格高",2])
    f=io.BytesIO();wb.save(f);wb.close();return f.getvalue()

def make_pdf(with_text=True):
    writer=PdfWriter();page=writer.add_blank_page(width=500,height=500)
    if with_text:
        font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
        page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
        stream=DecodedStreamObject();stream.set_data(b"BT /F1 12 Tf 10 450 Td (Synthetic review) Tj ET")
        page[NameObject("/Contents")]=writer._add_object(stream)
    f=io.BytesIO();writer.write(f);return f.getvalue()

class Tests(unittest.TestCase):
    def test_csv_unicode_mapping_blank_duplicate(self):
        d=m.parse("demo.csv","评论,评分\n喜欢设计,5\n,1\n喜欢设计,4\n价格高,2".encode("gb18030"))
        self.assertEqual(m.guess_column(d),"评论")
        x=m.build([d],["评论"])
        self.assertEqual([r["id"] for r in x["records"]],["F01R0001","F01R0003","F01R0004"])
        self.assertEqual((x["summaries"][0]["blank"],x["summaries"][0]["duplicate_text"]),(1,1))
        self.assertEqual(x["records"][1]["location"],"CSV 记录 4 · 评论")
        self.assertNotIn("demo.csv",x["material"])
    def test_explicit_mapping(self):
        d=m.parse("data.csv",b"unknown,rating\nhello,3")
        self.assertIsNone(m.guess_column(d))
        with self.assertRaises(ValueError):m.build([d],[None])
        self.assertIn("hello",m.build([d],["unknown"])["material"])
        with self.assertRaises(ValueError):m.build([d],[])
    def test_xlsx(self):
        d=m.parse("sample.xlsx",make_xlsx())
        self.assertIn("Reviews",d["note"])
        self.assertEqual(m.build([d],["comment"])["records"][1]["original"],"价格高")
    def test_json(self):
        d=m.parse("sample.json",'[{"评论":"喜欢"},{"评论":"不喜欢"}]'.encode())
        self.assertEqual(m.guess_column(d),"评论")
        self.assertEqual(len(m.build([d],["评论"])["records"]),2)
        with self.assertRaises(ValueError):m.parse("bad.json",b'{"a":1,"a":2}')
    def test_docx(self):
        d=m.parse("test.docx",make_docx("Synthetic &amp; text"))
        self.assertEqual(m.build([d],[None])["records"][0]["text"],"Synthetic & text")
        self.assertIn("Word 正文段落",d["units"][0][0])
    def test_pdf_text_and_blank(self):
        d=m.parse("test.pdf",make_pdf())
        self.assertEqual(m.build([d],[None])["records"][0]["text"],"Synthetic review")
        self.assertEqual(d["units"][0][0],"PDF 页 1")
        with self.assertRaises(ValueError):m.parse("scan.pdf",make_pdf(False))
    def test_multi_files_no_network(self):
        with patch("urllib.request.urlopen",side_effect=AssertionError("network")),patch("urllib.request.build_opener",side_effect=AssertionError("network")):
            files=[("a.txt",b"test one\n"),("b.txt",b"test two")]
            m.check_batch(files);out=m.build([m.parse(*f) for f in files],[None,None])
        self.assertEqual([x["id"] for x in out["records"]],["F01R0001","F02R0001"])
        self.assertEqual(len({x["sha256"] for x in out["records"]}),2)
    def test_no_truncation(self):
        d=m.parse("long.txt",("x"*20001).encode())
        out=m.build([d],[None])
        self.assertEqual(len(out["records"][0]["text"]),20001)
        with self.assertRaises(ValueError):m.ensure_budget(out["material"])
        self.assertEqual(m.ensure_budget("x"*20000),"x"*20000)
    def test_empty_invalid_and_limits(self):
        for name,b in [("empty.txt",b""),("blank.txt",b" \n"),("unsupported.exe",b"x"),("bad.csv",b"x,y\n1"),("huge.txt",b"x"*(m.MAX_FILE_BYTES+1))]:
            with self.subTest(name=name),self.assertRaises(ValueError):m.parse(name,b)
        with self.assertRaises(ValueError):m.check_batch([("a.txt",b"x")]*(m.MAX_FILES+1))
        with self.assertRaises(ValueError):m.check_batch([("a.txt",b"x"*m.MAX_FILE_BYTES)]*(m.MAX_TOTAL_BYTES//m.MAX_FILE_BYTES+1))
        with self.assertRaises(ValueError):m.parse("large.txt",b"x\n"*(m.MAX_ROWS+1))
    def test_zip_bound(self):
        f=io.BytesIO()
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("word/document.xml",b"x"*(m.MAX_ZIP_BYTES+1))
        with self.assertRaises(ValueError):m.parse("large.docx",f.getvalue())
    def test_manual_ids(self):
        self.assertEqual(m.normalize_paste("R001：设计好\nR002: 价格高"),"R001：设计好\nR002：价格高")
        self.assertEqual(m.normalize_paste("设计好\n价格高"),"P0001：设计好\nP0002：价格高")
        with self.assertRaises(ValueError):m.normalize_paste("R001：A\nR001：B")
        self.assertEqual(m.normalize_paste("Interviewer: A\nInterviewer: B"),"P0001：Interviewer: A\nP0002：Interviewer: B")
    def test_material_matches_provider_payload(self):
        result=m.build([m.parse("x.txt","设计好\n价格高".encode())],[None])
        i=dict(research_mode="qualitative_analysis",research_topic="测试",brand_name="模拟",market_scope="测试",research_objective="测试",target_population="",product_context="",research_materials=result["material"])
        core.validate_inputs(i)
        p=provider.payload("deepseek","deepseek-flash",i,4096)
        self.assertEqual(json.loads(p["messages"][1]["content"])["research_materials"],result["material"])
        d={k:{} for k in core.OBJECTS};d.update({k:[] for k in core.ARRAYS})
        d.update(schema_version="0.8.2",research_mode=i["research_mode"],execution_status="completed")
        d["research_context"]={k:i[k] for k in ("research_topic","brand_name","market_scope","research_objective","target_population")}
        d["qualitative_codes"]=[{"code_id":"C01","source_record_id":"F01R0001","quote":"设计好"}]
        self.assertEqual(core.validate_result(d,i)["evidence"][0]["status"],"匹配")
        d["qualitative_codes"][0]["quote"]="虚构"
        self.assertEqual(core.validate_result(d,i)["status"],"failed")
    def test_navigation_and_consent_static(self):
        app=(ROOT/"insight_app.py").read_text(encoding="utf8")
        ui=(ROOT/"modules/research_studio_center.py").read_text(encoding="utf8")
        self.assertIn('PAGES[:-1]',app);self.assertIn('s110_legacy',app)
        self.assertLess(ui.index('st.selectbox("研究模式"'),ui.index('st.selectbox("研究引擎"'))
        self.assertIn('disabled=not (ready and consent)',ui)
        self.assertIn('s110_reset_consent',ui)
        self.assertIn('json.dumps([route,model,budget,inputs]',ui)
        ast.parse(ui)
if __name__=="__main__":unittest.main()
