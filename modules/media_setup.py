"""Local discovery only. No installation or network request on import."""
import os, shutil, subprocess, sys
from pathlib import Path
from importlib.metadata import version, PackageNotFoundError

MODEL_FILES=("model.bin","config.json","tokenizer.json","preprocessor_config.json")
AV_VERSION="18.1.1"
WHISPER_VERSION="1.2.1"
def data_dir():
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local)/"INSIGHT_AI"
    if os.name=="nt":
        return Path.home()/"AppData"/"Local"/"INSIGHT_AI"
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg)/"INSIGHT_AI"
    return Path.home()/".local"/"share"/"INSIGHT_AI"

def default_model():return data_dir()/"models"/"faster-whisper-small"
def model_ready(path):
    if not path:return False
    p=Path(path).expanduser()
    return p.is_dir() and all((p/n).is_file() and (p/n).stat().st_size>0 for n in MODEL_FILES)
def model_path(override=None):
    # Explicit override wins; invalid override is not silently replaced.
    if override and str(override).strip():return Path(override).expanduser()
    env=os.environ.get("INSIGHT_AI_WHISPER_MODEL")
    return Path(env).expanduser() if env else default_model()
def installed(name):
    try:return version(name)
    except PackageNotFoundError:return None
def voice_status(path):
    if not model_ready(path):return False,"尚未准备本地语音模型。"
    if not installed("faster-whisper"):return False,"缺少语音转写依赖。"
    if installed("faster-whisper")!=WHISPER_VERSION or installed("av")!=AV_VERSION:
        return False,"语音依赖版本未通过本版本的兼容配置，请运行可选媒体安装。"
    return True,"本地语音识别模型已就绪（实际转写时加载）。"
def tesseract_path():
    found=shutil.which("tesseract")
    if found:return found
    if os.name=="nt":
        for key in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA"):
            if os.environ.get(key):
                p=Path(os.environ[key])/"Tesseract-OCR"/"tesseract.exe"
                if p.is_file():return str(p)
    return None
def tess_env():
    env=os.environ.copy()
    # Respect explicitly configured language directory, otherwise reuse managed one.
    p=data_dir()/"tessdata"
    if not env.get("TESSDATA_PREFIX") and p.is_dir():
        env["TESSDATA_PREFIX"]=str(p)
    return env
def ocr_status(lang="chi_sim+eng"):
    if not installed("pypdfium2"):return False,"缺少 PDF 渲染依赖。"
    exe=tesseract_path()
    if not exe:return False,"尚未安装 Tesseract。"
    try:
        r=subprocess.run([exe,"--list-langs"],capture_output=True,timeout=10,check=True,env=tess_env())
        available=set(r.stdout.decode("utf-8",errors="replace").splitlines())
        missing=set(lang.split("+"))-available
        if missing:return False,"缺少 OCR 语言包："+", ".join(sorted(missing))
    except (OSError,subprocess.SubprocessError):return False,"OCR 环境检查失败，请运行可选媒体安装。"
    return True,"本地 OCR 已就绪。"
