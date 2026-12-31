# 可选本地媒体配置（V1.3.2 RC）
录音和 OCR 本机运行、不需要云端 API Key。核心研究功能不依赖这些可选功能。首次安装需要联网下载公共软件包、语音模型和 OCR 语言文件；实际处理录音/PDF 不自动发送这些资料。不用于公开服务器部署。

## Windows 首次安装
1. 先完成项目根目录的 setup_windows.bat，创建项目自己的 .venv。
2. 停止已经运行的 INSIGHT AI。双击 setup_media_windows.bat，选择语音、OCR 或两者。确认联网安装。语音模型下载约 486 MB，另有 Python 依赖；OCR 如缺少 Tesseract，则通过 Windows 包管理器请求安装，可能需要批准协议或管理员权限。
3. 安装结束后重启 start_insight.bat。不需要手动复制默认模型目录或设置 PATH。已有完整模型优先复用。
4. 若批处理被系统安全策略拦截，不关闭安全防护；核对发布来源与 SHA-256。确认允许使用后，也可在项目目录 CMD 中运行：
   ```cmd
   .venv\Scripts\python.exe tools\setup_media.py both
   ```
   参数可改为 voice 或 ocr。不要使用全局 Python 或在运行服务时修改依赖。

依赖兼容：faster-whisper 1.2.1 + PyAV 18.1.1；19.x 移除了旧接口，18.1.0 因内存缺陷被撤回，不使用。PDF 渲染安装 pypdfium2 5.16.1。模型来源 Systran/faster-whisper-small（536b0662742c02347bc0e980a01041f333bce120），预处理配置来自 openai/whisper-small（fd58bbd3256097c73f0e97bb7b01717dd7e7f3af），语言包来自 Tesseract 官方 tessdata_fast。安装器下载语言包按大小检查但尚未实现逐文件签名/哈希锁定；只使用可信网络并保留系统安全防护。程序只检查文件存在及依赖版本，不保证模型文件无损；实际转写验证仍必需。
- https://github.com/SYSTRAN/faster-whisper/issues/1589
- https://pypi.org/project/av/18.1.0/
- https://pypi.org/project/av/18.1.1/
- https://huggingface.co/Systran/faster-whisper-small/tree/main

## 录音
专业研究工作室 → 研究执行与现场访谈 → 勾选参与者录音和处理同意；录音后停止，或上传 WAV，再点本机转写。不是实时字幕。默认自动查找 %LOCALAPPDATA%\INSIGHT_AI\models\faster-whisper-small；无需手动填写。高级设置可指定自有兼容模型，也可设置 INSIGHT_AI_WHISPER_MODEL。Linux 等使用 XDG_DATA_HOME 或 ~/.local/share，但本安装流程只针对 Windows 验证。CPU int8，无需 GPU。最多 90 分钟 / 120 MiB PCM WAV。独立保存原始录音，人工校对时间戳与原文；不自动区分说话人。现场笔记独立，可下载 TXT，也可直接填入新建定性研究（替换当前草稿）。
## OCR
上传扫描 PDF（最多 50 页/8 MiB），选择中文、英文或混合，标准 216 DPI；疑难页面可用高精度 288 DPI，速度和内存占用更高；快速 144 DPI。使用自动发现的 Tesseract 与用户语言包目录（已设置的 TESSDATA_PREFIX 优先）；保留页码。原页对照与可编辑识别文本用于人工校对，可下载 TXT，也可直接填入新建定性研究（替换当前草稿）。OCR 可能漏整行、误认字符，不保证表格复原、复杂布局或手写识别。若页面过大，请降低精度或拆分。
## English quick start
Windows: stop INSIGHT AI, run setup_media_windows.bat after base setup and choose Voice, OCR or Both. Confirm downloads. Restart the app. The default model is discovered automatically, and a custom path is optional. The installer may invoke winget for Tesseract, but does not install system packages without the user's setup approval. Record with consent, stop, then transcribe locally. OCR has standard/high/fast modes and page preview; manually review and export text. No automatic cloud submission. Do not deploy this personal workspace publicly.
