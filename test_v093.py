"""V0.9.3 offline tests using public aggregate and explicitly synthetic input."""
import ast,io,json,unittest
from pathlib import Path
from openpyxl import load_workbook
from modules import report_visuals as vis,retail_reports as rr,research_studio_report as sr
from modules.research_studio_core import ARRAYS,OBJECTS

ROOT=Path(__file__).parent
class Tests(unittest.TestCase):
    def setUp(self):
        self.r=json.loads((ROOT/'modules/retail_case.json').read_text(encoding='utf8'))
        self.d=dict.fromkeys(ARRAYS,[])
        self.d.update({k:{} for k in OBJECTS})
        self.d.update(schema_version="0.8.2",research_mode="survey_design",execution_status="completed",research_context={"research_topic":"Synthetic demo <script>","research_objective":"Design only","market_scope":"Test","target_population":"Synthetic"},data_quality={"status":"not_applicable"})
        self.v={"status":"structure_checked","warnings":[],"errors":[],"evidence":[]}
    def test_report_overview_and_appendix(self):
        h=sr.make_html(self.d,self.v)
        self.assertIn("研究总览",h);self.assertIn("证据与方法附录",h)
        self.assertIn("<details class='appendix'>",h);self.assertNotIn("<script>",h)
    def test_public_retail_trends(self):
        h=rr.make_html(self.r)
        self.assertEqual(h.count('<svg class="trend"'),2)
        self.assertEqual(h.count('<polyline'),2)
        self.assertIn("边界月",h);self.assertIn("10,642,110.80",h)
        self.assertIn("CC BY 4.0",h);self.assertIn("证据与方法附录",h)
    def test_excel_chart_types(self):
        w=load_workbook(io.BytesIO(rr.make_xlsx(self.r)))
        types=[type(c).__name__ for s in w for c in s._charts]
        self.assertEqual(types,["LineChart","BarChart","BarChart","LineChart"])
        w.close()
    def test_studio_retail_charts(self):
        from modules.research_studio_audit import groups
        v=dict(self.v,retail_numeric_audit={"status":"matched","note":"test","kpis":[],"rows":[],"references":[],"charts":groups(self.r)})
        h=sr.make_html(self.d,v);self.assertEqual(h.count('<svg class="trend"'),2)
        w=load_workbook(io.BytesIO(sr.make_xlsx(self.d,v)))
        self.assertEqual([type(c).__name__ for s in w for c in s._charts],["LineChart","BarChart","BarChart","LineChart"])
        w.close()
    def test_trend_escape(self):
        h=vis.trend_html("<script>","%",[{"指标":"<script>","数值":50}])
        self.assertNotIn("<script>",h);self.assertIn("&lt;script&gt;",h)
        self.assertIn("50.0",h)
    def test_navigation_and_compatibility(self):
        a=ast.parse((ROOT/'insight_app.py').read_text(encoding='utf8'))
        self.assertTrue(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="render_research_studio" and any(k.arg=="include_retail" and isinstance(k.value,ast.Constant) and k.value.value is False for k in n.keywords) for n in ast.walk(a)))
        self.assertIn("def render_research_studio(include_retail=True):",(ROOT/'modules/research_studio_center.py').read_text(encoding='utf8'))
        self.assertIn('st.session_state["s092_bridge_pending"]=i',(ROOT/'modules/retail_center.py').read_text(encoding='utf8'))
    def test_no_model_in_navigation(self):
        a=(ROOT/'insight_app.py').read_text(encoding='utf8')
        for x in ("run_workflow(","providers.run(","urllib.request","api_key"):
            self.assertNotIn(x,a)
if __name__=="__main__":unittest.main()
