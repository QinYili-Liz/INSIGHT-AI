"""Explicit user-run optional media installer. Run only after informed consent."""
import argparse,os,shutil,subprocess,sys,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modules import media_setup as m

def run(*args):subprocess.run(list(args),check=True)

def voice():
    run(sys.executable,"-m","pip","install","--only-binary=:all:","faster-whisper=="+m.WHISPER_VERSION,"av=="+m.AV_VERSION)
    p=m.default_model()
    if not m.model_ready(p):
        from huggingface_hub import snapshot_download,hf_hub_download
        p.mkdir(parents=True,exist_ok=True)
        snapshot_download("Systran/faster-whisper-small",revision="536b0662742c02347bc0e980a01041f333bce120",local_dir=p,allow_patterns=["model.bin","config.json","tokenizer.json","vocabulary.txt"],token=False)
        hf_hub_download("openai/whisper-small","preprocessor_config.json",revision="fd58bbd3256097c73f0e97bb7b01717dd7e7f3af",local_dir=p,token=False)
    ready,msg=m.voice_status(p)
    if not ready:raise RuntimeError(msg)
    print("Voice model ready:",p)

def ocr():
    run(sys.executable,"-m","pip","install","--only-binary=:all:","pypdfium2==5.16.1")
    if not m.tesseract_path():
        if os.name!="nt" or not shutil.which("winget"):
            raise RuntimeError("Install Tesseract from a trusted source, then retry.")
        print("Windows package manager may ask for agreement or administrator approval.")
        run("winget","install","--id","UB-Mannheim.TesseractOCR","--exact","--source","winget")
    exe=m.tesseract_path()
    if not exe:raise RuntimeError("Tesseract not found after installation. Restart terminal and retry.")
    target=m.data_dir()/"tessdata";target.mkdir(parents=True,exist_ok=True)
    for lang in ("eng","chi_sim"):
        dst=target/(lang+".traineddata")
        if dst.is_file() and dst.stat().st_size>100000:continue
        url="https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/"+dst.name
        tmp=dst.with_suffix(".download")
        try:
            with urllib.request.urlopen(url,timeout=60) as r, tmp.open("wb") as f:
                data=r.read(20*1024*1024+1)
                if not 100000<len(data)<=20*1024*1024:raise RuntimeError("Unexpected language file size.")
                f.write(data)
            tmp.replace(dst)
        finally:tmp.unlink(missing_ok=True)
    env=os.environ.copy();env["TESSDATA_PREFIX"]=str(target)
    subprocess.run([exe,"--list-langs"],env=env,check=True)
    print("OCR language files ready:",target)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["voice","ocr","both"])
    a=parser.parse_args()
    if sys.prefix==sys.base_prefix:raise SystemExit("Use the project virtual environment, not global Python.")
    print("Optional setup downloads public packages/models/language files; voice ~486 MB plus dependencies.")
    print("No recordings, research files or API keys are sent. OCR may install Tesseract through winget.")
    if input("Continue? [y/N] ").strip().lower()!="y":return
    if a.mode in ("voice","both"):voice()
    if a.mode in ("ocr","both"):ocr()
    run(sys.executable,"-m","pip","check")
    print("Setup complete. Restart INSIGHT AI.")
if __name__=="__main__":main()
