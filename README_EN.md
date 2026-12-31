# INSIGHT AI — Community V1.3.2

[Task-based quick start (Chinese)](docs/quick_start_cn.md)

A local-first commercial and consumer research workbench with optional bring-your-own-key AI research. Free Community edition, MIT-licensed original source, optional bring-your-own-key AI. Bilingual overview and navigation; detailed tools and report text currently use Chinese.

Preview the [offline retail report](docs/retail_demo.html) (historical public data, Chinese report) without installing the app.

## Run on Windows
Optional local media: after base setup, stop the app, run `setup_media_windows.bat`, choose Voice/OCR/Both and restart. No default model path entry is required. See [setup guide](docs/local_media.md).

Install [Python 3.13](https://www.python.org/downloads/), extract the archive into a new folder, double-click `setup_windows.bat`, confirm the dependency installation, then double-click `start_insight.bat`. Package downloads require internet. The setup runs offline regression tests and an isolated Streamlit AppTest. The launcher binds to localhost and opts out of Streamlit usage statistics. No model API calls are made by setup. This is a source distribution, not a standalone executable. Verify the published ZIP checksum and source; the internal manifest detects file changes, not publisher identity.

Manual installation: if Smart App Control blocks downloaded batch files, do not turn off protection. Verify the release ZIP SHA-256, scan the files, check their source, and stop if security software still blocks them. Open CMD in the extracted directory (type cmd into the Explorer address bar).
```cmd
python -c "import sys; assert sys.version_info[:2]==(3,13)"
python -m venv .venv
.venv\Scripts\python.exe tools\verify_release.py
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m unittest -v test_v090 test_v093 test_v095 test_v096 test_v100 test_v110 test_v120 test_v121 test_v122 test_v123 test_v130 test_v131 test_v132
.venv\Scripts\python.exe smoke_ui.py
.venv\Scripts\python.exe -m streamlit run insight_app.py --server.address=127.0.0.1 --browser.gatherUsageStats=false --theme.base=light --theme.primaryColor="#167c80"
```

## Features
- Data import, quality checks and cleaning; deterministic survey statistics and cross-tabs.
- Historical retail sample with revenue-like gross positive transaction values (not net revenue), RFM grouping and observed repeat purchases.
- Offline HTML, native Excel charts and structured exports.
- Optional AI survey/interview design and quantitative/qualitative interpretation via DeepSeek, Alibaba Cloud Model Studio (China mainland), or a separately configured compatible Dify workflow. Bring your own key and authorize each request. Model interpretation is not independent empirical evidence.
- Advanced settings → Legacy Dify workflow requires separate compatible workflow/schema; no private configuration or prior research records are included.
- Research studio is task-first: choose a task and prepare materials locally before selecting an AI provider. File intake supports CSV, XLSX, JSON, TXT, DOCX and text-extractable PDF, up to 10 files, 8 MiB each, 24 MiB total; 20,000 fragments maximum, 100 text PDF pages. Excel active sheet only; select/confirm the text column; Word body paragraphs and PDF text only (regular intake does not perform OCR/layout reconstruction). Blank fragments excluded, duplicate text retained and counted within each file. Download the local evidence index before submitting; report history stores submitted text, not that separate index.
- Quantitative mode requires locally calculated summaries (transfer from survey/retail or one TXT summary). No raw-table AI calculation, automatic sampling or truncation. The 20,000-character submission limit remains. Preview and explicit consent precede model use. Synthetic review practice: [CSV](docs/synthetic_reviews.csv).

On Overview, open the full public case, then inspect and export the precomputed report. The first-run guide offers a clearly synthetic survey CSV. Data attribution and limitations: THIRD_PARTY_DATA.md. Expand appendices before printing a comprehensive PDF. Local-only use: do not expose the Streamlit service to the public internet. Never publish your data directory or credentials. Unsaved form state may be lost when navigating.

Run offline tests: `python -m unittest -v test_v090 test_v093 test_v095 test_v096 test_v100 test_v110 test_v120`.
Original source and documentation: MIT (LICENSE). The UCI derived data and example report: CC BY 4.0 (THIRD_PARTY_DATA.md); third-party dependencies retain their licenses. Automatic updates and a paid Professional edition are not included. Back up local data before upgrading and read the release notes.

## V1.2 execution tools
Offline design export from saved JSON or INSIGHT AI workbook: editable DOCX, local HTML preview, flattened data-entry workbook, generic text draft. Qualitative long text can be partitioned losslessly; each batch requires separate manual approval. Optional local microphone recording, WAV transcription and PDF OCR require separately installed dependencies and model/language files; see [local media setup](docs/local_media.md). No live subtitle, automatic cross-batch synthesis or survey hosting.

### V1.3.2 candidate: guided data cleaning
Choose a CSV or XLSX worksheet, inspect quality, approve field rules, explicitly select suggested missing codes and reference ranges, acknowledge unresolved business questions, optionally join a unique lookup table, then export a nine-sheet audit workbook, a clean table retaining anomalies and an analysis copy with rule-invalid numeric/date values blanked. Optional AI rule proposals send column metadata, aggregate counts and conventional candidate missing codes only after consent; they do not execute code or apply rules automatically. Full UI is currently Chinese. No automatic imputation, fuzzy deduplication, SQL or advanced modeling. See docs/smart_cleaning_cn.md.
