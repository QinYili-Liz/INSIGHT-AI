"""V1.0 Community release-specific offline checks."""
import ast,hashlib,tempfile,unittest
from pathlib import Path
from modules import workbench_ui as ui
from tools.verify_release import verify
ROOT=Path(__file__).resolve().parent
class Tests(unittest.TestCase):
    def test_release_version_and_compatibility_label(self):
        self.assertEqual(ui.VERSION,"1.3.2")
        self.assertEqual(ui.label(ui.PAGES[-1]),"高级兼容 · Dify")
        self.assertIn("Advanced compatibility",ui.label(ui.PAGES[-1],True))
        self.assertIn("未附带私人 Dify 配置",(ROOT/"insight_app.py").read_text(encoding="utf8"))
    def test_license_and_attribution(self):
        s=(ROOT/"LICENSE").read_text(encoding="utf8")
        self.assertIn("MIT License",s);self.assertIn("sell",s)
        self.assertIn("CC BY 4.0",(ROOT/"THIRD_PARTY_DATA.md").read_text(encoding="utf8"))
        self.assertFalse((ROOT/"LICENSE_PENDING.md").exists())
    def test_manifest_tamper_and_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);names=["LICENSE","insight_app.py","requirements.txt"]
            for name in names:(p/name).write_bytes(b"x")
            manifest=p/"MANIFEST.sha256"
            digest=hashlib.sha256(b"x").hexdigest()
            orig="".join(digest+"  "+n+"\n" for n in names)
            manifest.write_text(orig, encoding="utf-8")
            self.assertEqual(verify(p),3)
            (p/"LICENSE").write_text("changed", encoding="utf-8")
            with self.assertRaises(ValueError):verify(p)
            (p/"LICENSE").write_bytes(b"x")
            manifest.write_text(orig+digest+"  ../outside\n", encoding="utf-8")
            with self.assertRaises(ValueError):verify(p)
    def test_text_io_explicit_encoding(self):
        # Avoid platform-default encodings (e.g. GBK on Chinese Windows).
        for folder in (ROOT, ROOT/"modules", ROOT/"tools"):
            for path in folder.glob("*.py"):
                tree=ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in ("read_text","write_text"):
                        self.assertTrue(any(k.arg=="encoding" and isinstance(k.value,ast.Constant) and k.value.value in ("utf8","utf-8","utf-8-sig") for k in node.keywords),f"{path.name}:{node.lineno} missing explicit UTF-8")
    def test_smoke_isolation(self):
        s=(ROOT/"smoke_ui.py").read_text(encoding="utf-8")
        for key in ("LOCALAPPDATA","DEEPSEEK_API_KEY","DASHSCOPE_API_KEY","env=env"):
            self.assertIn(key,s)
if __name__=="__main__":unittest.main()
