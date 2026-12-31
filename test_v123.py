"""Offline regression tests for report presentation and reference integrity."""
import copy, io, unittest
from openpyxl import load_workbook
from modules import research_studio_report as r
from modules.report_review import reference_review
from modules.research_studio_core import ARRAYS, OBJECTS, validate_result
from modules.design_delivery import import_workbook, docx, workbook
from test_v120 import survey

def fixture():
    inputs=dict(research_mode="qualitative_analysis",research_topic="模拟",brand_name="模拟",market_scope="模拟",research_objective="检查",target_population="",product_context="",research_materials="R001：喜欢设计。\nR002：价格高。")
    d={k:[] for k in ARRAYS};d.update({k:{} for k in OBJECTS})
    d.update(schema_version="0.8.2",research_mode=inputs["research_mode"],execution_status="completed",research_context={k:inputs[k] for k in ("research_topic","brand_name","market_scope","research_objective","target_population")})
    d["qualitative_codes"]=[{"code_id":"C01","source_record_id":"R001","quote":"喜欢设计。"},{"code_id":"C02","source_record_id":"R002","quote":"价格高。"}]
    d["qualitative_themes"]=[{"theme_id":"T01","name":"模拟主题","code_ids":["C01"],"source_record_ids":["R001"]}]
    d["business_findings"]=[{"finding_id":"B01","statement":"表达喜好。","evidence_level":"解释","evidence_ids":["C01"],"limitation":"仅一条"}]
    d["strategy_recommendations"]=[{"strategy_id":"S01","recommendation":"测试","evidence_ids":["B01"],"validation_method":"试点","kpi_definition":"购买者/到店者","proposed_target":"待验证","risks":["成本"]}]
    d["counterevidence"]=[{"description":"R001 与 R002 不是直接反例","source_record_ids":["R002"]}]
    return d,inputs
class Tests(unittest.TestCase):
    def test_explicit_reference_missing(self):
        d,i=fixture();v=validate_result(d,i)
        self.assertEqual(v["status"],"review_required")
        self.assertTrue(any("R001" in x for x in v["warnings"]))
        self.assertEqual(v["errors"],[])
        d["counterevidence"][0]["source_record_ids"]=["R001","R002"]
        self.assertEqual(validate_result(d,i)["status"],"structure_checked")
    def test_broken_reference(self):
        d,i=fixture();d["business_findings"][0]["evidence_ids"]=["C99"]
        _,notes=reference_review(d)
        self.assertTrue(any("C99" in x for x in notes))
        d["qualitative_themes"][0]["code_ids"]=None
        self.assertEqual(validate_result(d,i)["status"],"failed")
    def test_reference_chain(self):
        d,i=fixture();rows,notes=reference_review(d)
        self.assertEqual(rows[-1]["解析到的原文编号"],["R001"])
    def test_report_preserves_original_and_summary(self):
        d,i=fixture();v=validate_result(d,i);before=copy.deepcopy(d)
        w=load_workbook(io.BytesIO(r.make_xlsx(d,v)))
        self.assertEqual(w.sheetnames[0],"01_决策摘要")
        sheet=next(s for s in w if s.title.endswith("_商业发现"))
        self.assertIn("商业发现内容",[c.value for c in sheet[1]])
        self.assertIn("表达喜好。",[c.value for c in sheet[2]])
        self.assertTrue(any(s.title.endswith("_证据引用检查") for s in w))
        self.assertEqual(d,before)
        self.assertIn("引用复核提示",r.make_html(d,v))
        w.close()
    def test_design_import_roundtrip(self):
        d=survey();v={"status":"structure_checked","warnings":[]}
        loaded=import_workbook(r.make_xlsx(d,v))
        self.assertEqual(loaded["questionnaire"][0]["options"],d["questionnaire"][0]["options"])
        self.assertEqual(loaded["questionnaire"][0]["question_type"],d["questionnaire"][0]["question_type"])
        self.assertEqual(len(r.FIELDS),len(set(r.FIELDS.values())))
    def test_interview_execution_roundtrip(self):
        d={"research_mode":"interview_design","execution_status":"completed","research_context":{"research_topic":"模拟访谈"},"methodology":{"duration_minutes":20},"interview_guide":[{"section":"经历","question_id":"I1","question_text":"请描述经历","probes":["为什么？"],"estimated_minutes":20}]}
        loaded=import_workbook(r.make_xlsx(d,{"status":"structure_checked","warnings":[]}))
        self.assertEqual(loaded["interview_guide"][0]["probes"],["为什么？"])
        self.assertTrue(docx(loaded));w=load_workbook(io.BytesIO(workbook(loaded)));self.assertIn("现场访谈记录",w.sheetnames);w.close()
if __name__=="__main__": unittest.main()
