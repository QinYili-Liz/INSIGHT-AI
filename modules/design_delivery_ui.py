import json,hashlib
import streamlit as st
from modules import design_delivery as design
from modules import local_media, media_setup
from modules.usability import OCR_LANG,OCR_QUALITY,draft_payload

def prepare_draft(text):
    st.session_state["s092_bridge_pending"]=draft_payload(text)
    st.session_state["s110_reset_consent"]=True
    st.rerun()

def render_design(d,prefix):
    st.subheader("研究执行包 · 可用于实际调研的草案")
    st.caption("本地转换，不调用模型。Word 用于问卷/访谈现场打印或编辑；Excel 用于录入回收资料；HTML 用于体验填写界面；文本供其他工具复制。正式发放前需人工核对题目、跳题、伦理和编码。")
    for x in design.audit(d):st.warning(x)
    if d.get("research_mode")=="survey_design":
        st.metric("展开后的建议录入字段",len(design.fields(d)))
    cols=st.columns(2)
    cols[0].download_button("下载 Word 问卷或访谈稿",design.docx(d),"research_design.docx",key=prefix+"_word")
    cols[1].download_button("下载网页填写预览（不收集答案）",design.preview(d),"research_preview.html","text/html",key=prefix+"_preview")
    cols[0].download_button("下载 Excel 答案录入与编码模板",design.workbook(d),"research_execution.xlsx",key=prefix+"_execxlsx")
    cols[1].download_button("下载通用文本草案（TXT）", "\n".join(design.lines(d)),"research_import_draft.txt","text/plain",key=prefix+"_draft")
    st.caption("文本稿不是经问卷星或其他平台验证的专用导入格式；网页仅预览，不收集答案。")

def execution():
    st.subheader("将已有设计转为实际调研材料")
    st.caption("已有 INSIGHT AI 生成的问卷设计或访谈方案？导入之前下载的 JSON 或原版 Excel 研究报告，即可生成打印稿和录入模板，无需再次付费生成。Excel 仅恢复设计字段，不恢复完整校验；不能导入任意问卷表格。")
    f=st.file_uploader("导入 INSIGHT AI 问卷或访谈设计报告（JSON / Excel）",type=["json","xlsx"],key="s120_import")
    if f:
        try:
            if f.name.lower().endswith(".xlsx"):
                obj={};d=design.import_workbook(f.getvalue())
            else:
                if f.size>5*1024*1024:raise ValueError("JSON 上限 5 MiB。")
                obj=json.loads(f.getvalue());d=obj.get("research_result",obj)
            if d.get("research_mode") not in ("survey_design","interview_design"):raise ValueError("请选择问卷或访谈设计报告 JSON。")
            if obj.get("local_validation",{}).get("status")=="failed":raise ValueError("原结果结构校验失败，请先修正。")
            if not design.rows(d,"questionnaire" if d["research_mode"]=="survey_design" else "interview_guide"):raise ValueError("未找到设计题目。")
            render_design(d,"s120_imported")
        except Exception as e:st.warning("无法转换设计："+str(e))
    st.divider()
    st.subheader("现场访谈笔记与录音")
    st.caption("不自动发送云端；录音前须取得参与者明确同意。转写需本地模型，停止录音后执行，不是实时字幕。")
    participant=st.text_input("匿名受访者编号",placeholder="例如：P001（不要输入姓名）",key="s120_participant")
    consent=st.checkbox("已取得录音与处理同意（若仅手写笔记可不勾选）",key="s120_audio_consent")
    audio=None
    if consent:
        source=st.radio("录音来源",["现场麦克风","上传 WAV"],horizontal=True,key="s120_audio_type")
        audio=st.audio_input("现场录音",key="s120_mic") if source=="现场麦克风" else st.file_uploader("上传 WAV 录音文件",type=["wav"],key="s120_wav")
    if audio:
        data=audio.getvalue()
        st.download_button("保存原始录音 WAV",data,"interview_recording.wav","audio/wav",key="s120_audio_save")
        try:
            st.caption(f"录音时长：{local_media.wav_info(data)/60:.1f} 分钟")
            with st.expander("高级设置 · 自定义模型目录"):
                custom=st.text_input("自定义本地模型目录（留空自动查找）",key="s120_model_dir")
            directory=str(media_setup.model_path(custom))
            ready,status=media_setup.voice_status(directory)
            if ready:st.success("本地录音转写功能已就绪。")
            else:
                st.info("首次使用需安装本地转写工具。")
                with st.expander("技术详情"):st.caption(status)
                st.caption("首次使用：关闭系统后双击项目内 setup_media_windows.bat，选择语音转写，安装后重启。无需手动填写默认目录；也可先保存 WAV。")
            lang=st.selectbox("转写语言",["auto","zh","en"],format_func=lambda x:{"auto":"自动检测","zh":"中文","en":"英语"}[x],key="s120_audio_lang")
            old=st.session_state.get("s120_transcript_audio")
            if old and old!=hashlib.sha256(data).hexdigest():st.warning("当前录音与已有转写不一致；先保存旧笔记。")
            overwrite=not st.session_state.get("s120_transcript") or st.checkbox("允许本次转写替换现有转写文字（不会替换观察笔记）",key="s120_overwrite")
            if st.button("开始录音转文字（本机免费）",key="s120_transcribe",disabled=not overwrite or not ready):
                try:
                    with st.spinner("本机转写中，请等待…"):result=local_media.transcribe(data,directory,lang)
                    st.session_state["s120_transcript"]=result
                    st.session_state["s120_transcript_audio"]=hashlib.sha256(data).hexdigest()
                    st.success("转写完成；请对照录音校对。")
                except ValueError as e:st.error(str(e))
                except Exception as e:st.error("本机转写失败（"+type(e).__name__+"）。请检查兼容依赖及模型完整性；未调用云端。")
        except ValueError as e:st.warning(str(e))
    transcript=st.text_area("转写原文（可编辑校对）",height=200,key="s120_transcript")
    notes=st.text_area("现场观察与访谈笔记（与原文区分）",height=150,key="s120_notes")
    if transcript or notes:
        body="匿名受访者："+participant+"\n\n【原文／需人工校对】\n"+transcript+"\n\n【现场观察】\n"+notes
        st.download_button("下载访谈笔记 TXT",body,"interview_notes.txt","text/plain",key="s120_notes_save")
        st.caption("本页笔记仅会话保留，请及时下载；没有自动识别说话人。转写原文与研究者观察请分开标注，不能当作同一种证据。")
        if st.button("将访谈文字填入新建研究（替换研究草稿）",key="s122_notes_to_research"):
            prepare_draft(body)
        st.caption("填入后切换到“新建研究”，补充背景、检查原文，再自行决定是否调用 AI。不会自动发送。")
    st.divider()
    st.subheader("扫描文件转文字（OCR）")
    st.caption("适用于无法复制文字的扫描版 PDF，例如纸质访谈记录、扫描行业报告。识别在本机进行，不消耗 AI 额度；最多 50 页、8 MiB，不承诺手写或复杂表格识别准确。")
    pdf=st.file_uploader("上传扫描版 PDF",type=["pdf"],key="s120_ocr_pdf")
    lang=st.selectbox("文件文字语言",["chi_sim+eng","eng","chi_sim"],format_func=OCR_LANG.get,key="s120_ocr_lang")
    quality=st.selectbox("文字识别精度",[3,4,2],format_func=OCR_QUALITY.get,key="s121_ocr_quality")
    ready,status=media_setup.ocr_status(lang) if pdf else (False,"")
    if pdf:
        if ready:st.success("本地文字识别功能已就绪。")
        else:
            st.info("首次使用需安装本地文字识别工具。")
            with st.expander("技术详情"):st.caption(status)
            st.caption("首次使用：关闭系统后双击 setup_media_windows.bat 并选择 PDF OCR（扫描文件文字识别），完成后重启。")
        digest=hashlib.sha256(pdf.getvalue()+lang.encode()+str(quality).encode()).hexdigest()
        if st.button("开始识别文字（本机免费）",key="s120_ocr",disabled=not ready):
            st.session_state.pop("s120_ocr_result",None)
            st.session_state.pop("s120_ocr_text_"+digest,None)
            try:
                with st.spinner("正在识别文字，请等待…"):result=local_media.ocr_pdf(pdf.getvalue(),lang,quality)
                st.session_state["s120_ocr_result"]=(digest,result)
            except ValueError as e:st.error(str(e))
            except Exception as e:st.error("OCR 未完成（"+type(e).__name__+"），请检查语言包、PDF 页尺寸及依赖。未发送云端。")
        result=st.session_state.get("s120_ocr_result")
        if result and result[0]==digest:
            with st.expander("查看原始 PDF 页面（对照校对）"):
                if st.checkbox("显示指定页原图",key="s121_ocr_preview_"+digest):
                    count=local_media.pdf_page_count(pdf.getvalue())
                    page=st.number_input("页码",min_value=1,max_value=max(1,count),step=1,key="s121_page_"+digest)
                    try:st.image(local_media.page_preview(pdf.getvalue(),int(page)-1))
                    except Exception as e:st.warning("无法预览该页："+type(e).__name__)
            edited=st.text_area("文字识别结果（可编辑校对，可能有错字或遗漏）",value=result[1],key="s120_ocr_text_"+digest,height=320)
            st.download_button("下载识别后的文字（TXT）",edited,"ocr_review.txt","text/plain",key="s120_ocr_save")
            if st.button("将识别文字填入新建研究（替换研究草稿）",disabled=not edited.strip(),key="s122_ocr_to_research"):
                prepare_draft(edited)
            st.caption("请先对照原 PDF 校对。填入后切换“新建研究”，补充背景，再决定是否调用 AI。页码标记随文本保留；请另存原 PDF。")
