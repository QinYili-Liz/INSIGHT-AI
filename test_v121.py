import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from modules import media_setup as m,local_media
class Tests(unittest.TestCase):
    def test_detect_default(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{"LOCALAPPDATA":td,"INSIGHT_AI_WHISPER_MODEL":""}):
            p=m.default_model()
            self.assertEqual(m.model_path(),Path(td)/"INSIGHT_AI"/"models"/"faster-whisper-small")
            self.assertFalse(m.model_ready(p))
            p.mkdir(parents=True)
            for n in m.MODEL_FILES:(p/n).write_bytes(b"x")
            self.assertTrue(m.model_ready(p))
            self.assertEqual(m.model_path("custom"),Path("custom"))
            with patch.object(m,"installed",side_effect=lambda n: {"av":"19.1.0","faster-whisper":"1.2.1"}.get(n)):
                self.assertFalse(m.voice_status(p)[0])
            with patch.object(m,"installed",side_effect=lambda n: {"av":"18.1.1","faster-whisper":"1.2.1"}.get(n)):
                self.assertTrue(m.voice_status(p)[0])
    def test_environment_override(self):
        with patch.dict(os.environ,{"INSIGHT_AI_WHISPER_MODEL":"custom"}):
            self.assertEqual(m.model_path(),Path("custom"))
    def test_tess_env(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{"LOCALAPPDATA":td},clear=True):
            p=m.data_dir()/"tessdata";p.mkdir(parents=True)
            self.assertEqual(m.tess_env()["TESSDATA_PREFIX"],str(p))
            with patch.dict(os.environ,{"TESSDATA_PREFIX":"explicit"}):
                self.assertEqual(m.tess_env()["TESSDATA_PREFIX"],"explicit")
    def test_configured_data_dir_without_home(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{"LOCALAPPDATA":td},clear=True),patch.object(Path,"home",side_effect=RuntimeError("Could not determine home directory.")):
            self.assertEqual(m.data_dir(),Path(td)/"INSIGHT_AI")
            p=m.data_dir()/"tessdata";p.mkdir(parents=True)
            self.assertEqual(m.tess_env()["TESSDATA_PREFIX"],str(p))
    @unittest.skipIf(os.name=="nt","XDG path applies to non-Windows platforms")
    def test_configured_xdg_without_home(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{"XDG_DATA_HOME":td},clear=True),patch.object(Path,"home",side_effect=RuntimeError("Could not determine home directory.")):
            self.assertEqual(m.data_dir(),Path(td)/"INSIGHT_AI")
    def test_ocr_ready(self):
        with patch.object(m,"installed",return_value="5.16.1"),patch.object(m,"tesseract_path",return_value="tesseract"),patch.object(m.subprocess,"run",return_value=Mock(stdout=b"List:\neng\nchi_sim\n")):
            self.assertTrue(m.ocr_status()[0])
            self.assertFalse(m.ocr_status("fra")[0])
    def test_quality_guard(self):
        with self.assertRaises(ValueError):local_media.ocr_pdf(b"pdf",quality=99)
if __name__=="__main__":unittest.main()
