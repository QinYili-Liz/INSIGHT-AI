"""Release-candidate checks; fixtures are public or explicitly synthetic."""
import ast,csv,io,unittest,hashlib
from pathlib import Path
from modules import workbench_ui as ui
ROOT=Path(__file__).parent
class Tests(unittest.TestCase):
    def test_public_metrics(self):
        r=ui.public_case()
        self.assertEqual(ui.metrics(r),("£10,642,110.80","19,960","4,338","65.58%"))
        self.assertEqual(r["audit"]["raw_rows"],541909)
        self.assertEqual(r["monthly"][-1]["month"],r["summary"]["end"][:7])
    def test_lang_mapping(self):
        self.assertEqual(len(ui.PAGES),len(set(ui.EN)))
        for p,en in zip(ui.PAGES,ui.EN):
            self.assertEqual(ui.label(p),"高级兼容 · Dify" if p==ui.PAGES[-1] else p);self.assertEqual(ui.label(p,True),en)
    def test_demo_is_synthetic(self):
        r=list(csv.DictReader(io.StringIO(ui.survey_demo().decode("utf-8-sig"))))
        self.assertEqual(len(r),10);self.assertEqual(len({x["synthetic_id"] for x in r}),10)
        self.assertTrue(all(x["synthetic_id"].startswith("S") for x in r))
        self.assertEqual(sum(not x["satisfaction"] for x in r),1)
    def test_demo_load_is_independent(self):
        r=ui.public_case();r["summary"]["orders"]=0
        self.assertEqual(ui.public_case()["summary"]["orders"],19960)
    def test_local_launch(self):
        s=(ROOT/"start_insight.bat").read_text(encoding="utf-8")
        self.assertIn("--server.address=127.0.0.1",s)
        self.assertIn("--browser.gatherUsageStats=false",s)
        self.assertNotIn("pip install",s)
    def test_setup_consent(self):
        s=(ROOT/"setup_windows.bat").read_text(encoding="utf-8")
        self.assertLess(s.index("choice /C YN"),s.index("pip install"))
        self.assertIn("pip check",s);self.assertIn("test_v090 test_v093 test_v095",s)
    def test_static_ui_safety(self):
        source=(ROOT/"insight_app.py").read_text(encoding="utf8")
        self.assertNotIn("urlopen",source);self.assertNotIn("providers.run",source)
        ast.parse(source)
        self.assertIn('on_click=open_demo',source)
    def test_retail_grid(self):
        s=(ROOT/"modules/retail_center.py").read_text(encoding="utf8")
        self.assertEqual(s.count("left,right=st.columns(2)"),2)
        self.assertIn('def render_retail_center(standalone=False):',s)
if __name__=="__main__":unittest.main()
