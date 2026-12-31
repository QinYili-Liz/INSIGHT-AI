"""Local-only optional media processing. Dependencies and model are user installed."""
import io, os, shutil, subprocess, tempfile, wave
from pathlib import Path
from modules import media_setup

def wav_info(data):
    if not 0<len(data)<=120*1024*1024:raise ValueError("录音超过 120 MiB 或为空。")
    try:
        with wave.open(io.BytesIO(data),"rb") as f:
            duration=f.getnframes()/f.getframerate()
            if not 0<duration<=5400:raise ValueError("录音须为 0–90 分钟。")
            return duration
    except (wave.Error,EOFError,ZeroDivisionError) as e:raise ValueError("仅支持有效 PCM WAV。") from e

def transcribe(data,model_dir,language="auto",factory=None):
    wav_info(data)
    p=Path(model_dir).expanduser()
    if not model_dir.strip() or not p.is_dir() or not all((p/n).is_file() for n in ("model.bin","config.json","tokenizer.json","preprocessor_config.json")):
        raise ValueError("请先准备完整的本地 faster-whisper 模型目录（含模型、配置和 tokenizer）；不自动下载。")
    if language not in ("auto","zh","en"):raise ValueError("不支持的语言。")
    if factory is None:
        try:from faster_whisper import WhisperModel as factory
        except ImportError as e:raise ValueError("请先安装可选 faster-whisper 依赖。") from e
    model=factory(str(p.resolve()),device="cpu",compute_type="int8",local_files_only=True)
    segments,_=model.transcribe(io.BytesIO(data),language=None if language=="auto" else language,task="transcribe",vad_filter=False)
    return "\n".join(f"[{seg.start:.1f}–{seg.end:.1f}s] {seg.text.strip()}" for seg in segments if seg.text.strip())

def ocr_pdf(data,lang="chi_sim+eng",quality=3):
    if quality not in (2,3,4):raise ValueError("不支持的 OCR 清晰度。")
    if lang not in ("chi_sim+eng","eng","chi_sim"):raise ValueError("不支持的语言。")
    if not 0<len(data)<=8*1024*1024:raise ValueError("PDF 上限 8 MiB。")
    exe=media_setup.tesseract_path()
    if not exe:raise ValueError("未找到本机 Tesseract，请安装并配置 PATH。")
    try:import pypdfium2 as pdfium
    except ImportError as e:raise ValueError("请安装可选 pypdfium2。") from e
    doc=pdfium.PdfDocument(data)
    try:
        if not 1<=len(doc)<=50:raise ValueError("OCR 每次最多 50 页。")
        out=[]
        with tempfile.TemporaryDirectory(prefix="insight_ocr_") as tmp:
            for i in range(len(doc)):
                page=doc[i]
                try:
                    w,h=page.get_size()
                    if w*h*quality*quality>25_000_000:raise ValueError("PDF 页面尺寸过大。")
                    bitmap=page.render(scale=quality)
                    try:
                        img=Path(tmp)/"page.png";bitmap.to_pil().save(img)
                        r=subprocess.run([exe,str(img),"stdout","-l",lang],capture_output=True,timeout=120,check=True,env=media_setup.tess_env())
                        out.append(f"PDF 页 {i+1}："+r.stdout.decode("utf-8",errors="strict").strip())
                    finally:bitmap.close()
                finally:page.close()
        if not any(x.split("：",1)[1].strip() for x in out):raise ValueError("未识别到文字。")
        return "\n\n".join(out)
    finally:doc.close()

def page_preview(data,index):
    import pypdfium2 as pdfium
    if not 0<len(data)<=8*1024*1024:raise ValueError("PDF 上限 8 MiB。")
    doc=pdfium.PdfDocument(data)
    try:
        if not 1<=len(doc)<=50 or not 0<=index<len(doc):raise ValueError("无效 PDF 页码。")
        page=doc[index]
        try:
            w,h=page.get_size()
            if w*h*4>25_000_000:raise ValueError("PDF 页面尺寸过大。")
            bitmap=page.render(scale=2)
            try:
                buf=io.BytesIO();bitmap.to_pil().save(buf,format="PNG");return buf.getvalue()
            finally:bitmap.close()
        finally:page.close()
    finally:doc.close()

def pdf_page_count(data):
    import pypdfium2 as pdfium
    if not 0<len(data)<=8*1024*1024:raise ValueError("PDF 上限 8 MiB。")
    doc=pdfium.PdfDocument(data)
    try:
        count=len(doc)
        if not 1<=count<=50:raise ValueError("OCR 每次最多 50 页。")
        return count
    finally:doc.close()
