"""Synthetic offline regressions for execution package and local media interfaces."""
import io,json,tempfile,unittest,wave,zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from openpyxl import load_workbook
from modules import design_delivery as d, batch_plan as b, local_media as m
from modules.research_studio_report import make_xlsx,make_html

def survey():
    return {"research_mode":"survey_design","research_context":{"research_topic":"模拟 <script>"},"questionnaire":[
        {"question_id":"Q1","question_text":"品牌购买动机","question_type":"multiple_choice","variable_name":"reason","options":["设计","其他","不知道"]},
        {"question_id":"Q2","question_text":"满意度","question_type":"matrix","variable_name":"sat","options":["价格","服务"],"scale_min":1,"scale_max":5},
        {"question_id":"Q3","question_text":"NPS","variable_name":"nps","question_type":"scale","scale_min":1,"scale_max":5}
    ],"variable_dictionary":[]}
def wav():
    f=io.BytesIO()
    with wave.open(f,"wb") as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b"\x00\x00"*16000)
    return f.getvalue()
class Tests(unittest.TestCase):
    def test_expansion(self):
        fs=d.fields(survey());self.assertEqual(len(fs),7)
        self.assertEqual(len(set(r[0] for r in fs)),7)
        self.assertIn("reason_other_02",[r[0] for r in fs])
        self.assertTrue(any("NPS" in x for x in d.audit(survey())))
        self.assertTrue(any("互斥" in x for x in d.audit(survey())))
    def test_docx_and_preview(self):
        with zipfile.ZipFile(io.BytesIO(d.docx(survey()))) as z:
            self.assertIsNone(z.testzip());self.assertIn("word/document.xml",z.namelist())
            self.assertIn(b"&lt;script&gt;",z.read("word/document.xml"))
        h=d.preview(survey());self.assertIn('&lt;script&gt;',h);self.assertNotIn('<script>',h);self.assertIn('type="checkbox"',h)
        self.assertIn('form-action',h)
    def test_excel_and_old_report_import(self):
        s=survey();s["questionnaire"][0]["variable_name"]="=1+1"
        w=load_workbook(io.BytesIO(d.workbook(s)));self.assertEqual(w["答卷录入"].max_row,1)
        self.assertEqual(w["答卷录入"]["B1"].data_type,"s");w.close()
        original=make_xlsx(survey(),{"status":"structure_checked","warnings":[],"evidence":[]})
        recovered=d.import_workbook(original)
        self.assertEqual(recovered["questionnaire"][0]["options"],["设计","其他","不知道"])
        self.assertEqual(recovered["research_context"]["research_topic"],"模拟 <script>")
        self.assertEqual(len(d.fields(recovered)),7)
        self.assertIn("研究执行概要",make_html(survey(),{"status":"structure_checked","warnings":[],"evidence":[]}))
    def test_interview_duration(self):
        data={"research_mode":"interview_design","interview_guide":[{"question_id":"I1","question_text":"经历","estimated_minutes":30},{"question_id":"I2","question_text":"痛点","estimated_minutes":27}],"methodology":{"duration_minutes":45}}
        self.assertTrue(any("57" in x and "45" in x for x in d.audit(data)))
        self.assertIn("回答或笔记",d.preview(data))
        self.assertEqual(d.scale_choices({"scale_min":1,"scale_max":2,"coding_rule":"1=不满意，2=满意；缺失=99"}),[(1,"不满意"),(2,"满意")])
    def test_batches_no_loss(self):
        text="".join(f"R{i:04}：评论\n" for i in range(3000))
        parts=b.plan(text);self.assertGreater(len(parts),1);self.assertEqual("".join(parts),text)
        self.assertTrue(all(len(x)<=15000 for x in parts))
        with zipfile.ZipFile(io.BytesIO(b.export(parts))) as z:self.assertEqual("".join(z.read(f"batch_{i:03}.txt").decode() for i in range(1,len(parts)+1)),text)
        with self.assertRaises(ValueError):b.plan("x"*15001)
    def test_local_audio_contract(self):
        self.assertEqual(m.wav_info(wav()),1)
        with self.assertRaises(ValueError):m.wav_info(b"not audio")
        with tempfile.TemporaryDirectory() as p:
            with self.assertRaises(ValueError):m.transcribe(wav(),p)
            for name in ("model.bin","config.json","tokenizer.json","preprocessor_config.json"):(Path(p)/name).touch()
            def fake(path,**kw):
                self.assertTrue(kw["local_files_only"]);self.assertEqual(kw["device"],"cpu")
                return SimpleNamespace(transcribe=lambda *a,**k:([SimpleNamespace(start=0,end=1,text=" 模拟 ")],None))
            with patch("urllib.request.urlopen",side_effect=AssertionError("network")):
                self.assertEqual(m.transcribe(wav(),p,"zh",fake),"[0.0–1.0s] 模拟")
    def test_ocr_missing_dependency(self):
        with patch.object(m.media_setup,"tesseract_path",return_value=None):
            with self.assertRaisesRegex(ValueError,"Tesseract"):m.ocr_pdf(b"pdf")
if __name__=="__main__":unittest.main()
