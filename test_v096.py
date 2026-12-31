"""Release-prep regression tests, synthetic configuration only."""
import re,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from modules import workbench_ui as ui,dify_client,report_visuals as vis,retail_reports as rep
ROOT=Path(__file__).resolve().parent
class Tests(unittest.TestCase):
    def test_legacy_missing_configuration(self):
        with tempfile.TemporaryDirectory() as d,patch.object(dify_client,"ROOT",Path(d)),patch("urllib.request.urlopen",side_effect=AssertionError("Unexpected network")):
            self.assertFalse(ui.legacy_configured())
            p=Path(d)/".streamlit";p.mkdir()
            (p/"secrets.toml").write_text('invalid toml', encoding="utf-8")
            self.assertFalse(ui.legacy_configured())
    def test_legacy_optional_valid_config(self):
        with tempfile.TemporaryDirectory() as d,patch.object(dify_client,"ROOT",Path(d)),patch("urllib.request.urlopen",side_effect=AssertionError("Unexpected network")):
            p=Path(d);(p/".streamlit").mkdir();(p/"data").mkdir()
            (p/".streamlit"/"secrets.toml").write_text('DIFY_API_BASE_URL="https://example.invalid/v1"\nDIFY_API_KEY="synthetic-test"\n', encoding="utf-8")
            self.assertFalse(ui.legacy_configured())
            (p/"data"/"dify_api_schema.json").write_text('{"user_input_form":[{"text-input":{"variable":"test"}}]}', encoding="utf-8")
            self.assertTrue(ui.legacy_configured())
    def test_last_tick_has_space_and_exact_label(self):
        h=rep.make_html(ui.public_case())
        self.assertIn("2011-12*",h)
        self.assertIn("2011-12（边界月）",h)
        for x in re.findall(r'translate\(([\d.]+),278\)',h):
            self.assertLessEqual(float(x),835)
        self.assertIn('viewBox="0 0 920 350"',h)
    def test_no_deprecated_width(self):
        for f in [ROOT/"insight_app.py",*ROOT.glob("modules/*.py")]:
            self.assertNotIn("use_container_width=True",f.read_text(encoding="utf8"),str(f))
    def test_legacy_ui_smoke_included(self):
        s=(ROOT/"smoke_ui.py").read_text(encoding="utf-8")
        self.assertIn("unconfigured optional legacy route",s)
        self.assertIn("legacy096_studio",s)
        self.assertIn("13 route checks",s)
if __name__=="__main__":unittest.main()
