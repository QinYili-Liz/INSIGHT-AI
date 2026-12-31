"""Offline user-facing regressions for labels, templates, and new research drafts."""
import io, unittest
from openpyxl import load_workbook
from modules.usability import OCR_LANG, OCR_QUALITY, VARIABLE_TYPES, MODE_HELP, FIELD_EXAMPLES, draft_payload, retail_template, rows_in_chinese
from modules.research_studio_core import MODES, LIMITS
from modules.retail_engine import HEADERS

class Tests(unittest.TestCase):
    def test_labels_preserve_internal_keys(self):
        self.assertEqual(set(MODE_HELP),set(MODES))
        self.assertEqual(set(OCR_LANG),{"chi_sim+eng","chi_sim","eng"})
        self.assertEqual(set(OCR_QUALITY),{2,3,4})
        self.assertEqual(set(FIELD_EXAMPLES),set(LIMITS)-{"research_mode","research_materials"})
        self.assertEqual(len(VARIABLE_TYPES),4)
    def test_empty_retail_template(self):
        w=load_workbook(io.BytesIO(retail_template()))
        self.assertEqual(list(w.active.values),[tuple(HEADERS)])
        self.assertEqual(w.active.freeze_panes,"A2")
        w.close()
    def test_draft_does_not_carry_project_metadata(self):
        text="PDF 页 1：记录\n【现场观察】模拟"
        d=draft_payload(text)
        self.assertEqual(set(d),set(LIMITS))
        self.assertEqual(d["research_mode"],"qualitative_analysis")
        self.assertEqual(d["research_materials"],text)
        self.assertTrue(all(d[k]=="" for k in set(d)-{"research_mode","research_materials"}))
        with self.assertRaises(ValueError):draft_payload("  ")
    def test_localized_preview_keeps_data(self):
        raw=[{"id":"F01R0001","text":"模拟证据","other":3}]
        out=rows_in_chinese(raw,{"id":"证据编号","text":"原文"})
        self.assertEqual(out,[{"证据编号":"F01R0001","原文":"模拟证据","other":3}])
        self.assertEqual(raw[0]["id"],"F01R0001")
if __name__=="__main__":unittest.main()
