"""Streamlit local intake; widgets never initiate model calls."""
import json
import streamlit as st
from modules import material_intake as intake
from modules import batch_plan
from modules.usability import rows_in_chinese,INTAKE_COLUMNS

def select_batch(material,mode):
    if len(material)<=20000:return intake.ensure_budget(material),True
    if mode!="qualitative_analysis":return intake.ensure_budget(material),True
    parts=batch_plan.plan(material)
    st.warning(f"完整资料分为 {len(parts)} 批；一次仅提交所选批次，每批独立授权与计费；不会自动合并结论。")
    st.download_button("下载所有批次及核对清单",batch_plan.export(parts),"research_batches.zip",key="s120_batches")
    idx=st.selectbox("选择待分析批次",list(range(len(parts))),format_func=lambda i:f"第 {i+1} 批 / {len(parts)}（{len(parts[i])} 字符）",key="s120_batch")
    return parts[idx],True

def render_material(mode):
    st.subheader("2 · 提供研究资料")
    st.caption("设计问卷或访谈时可留空；分析资料时必须提供真实原文或统计摘要（模拟资料请明确标注）。此步骤仅本地整理，不调用 AI。")
    kind=st.radio("资料输入方式",("直接输入 / 已有统计摘要","上传研究文件"),key="s110_source",horizontal=True)
    if kind.startswith("直接"):
        text=st.text_area("研究资料 / 统计结果 / 访谈原文",key="s083_research_materials",height=180,
                          placeholder="例如：评论一：设计很吸引我。\n评论二：门店库存很难查询。",
                          help="问卷/访谈设计可无实证数据；定量分析请使用本地实际统计摘要。定性原文可逐行输入，无需手工编号。")
        try:
            material=intake.normalize_paste(text) if mode=="qualitative_analysis" else text
            if mode=="qualitative_analysis" and material:
                st.caption("每个非空行作为证据片段；不等于独立受访者。保留完整且不重复的已有编号，否则自动编号。空白行不提交，原文在片段内部统一空白。")
                with st.expander("预览标准化证据"):st.text(material[:3000]);st.caption("仅前 3,000 字符预览。")
            st.caption(f"待提交资料：{len(material):,} / 20,000 字符")
            return select_batch(material,mode)
        except ValueError as e:st.warning(str(e));return "",False
    st.caption("支持 CSV、Excel、JSON、TXT、Word DOCX 和可提取文本的 PDF。最多 10 个文件，单个 8 MiB、合计 24 MiB；文字无法复制的扫描 PDF，请到“研究执行与现场访谈”使用扫描文件转文字。Excel 只读取活动工作表，表格请选择实际原文所在列。")
    if mode=="quantitative_analysis":
        st.info("只上传已经计算好的文本统计摘要；原始问卷或交易表请在定量研究或零售交易模块先计算。")
    files=st.file_uploader("上传研究资料",type=["txt"] if mode=="quantitative_analysis" else list(intake.FORMATS),accept_multiple_files=True,key="s110_upload")
    if not files:
        return "",mode in ("survey_design","interview_design")
    try:
        blobs=[(f.name,f.getvalue()) for f in files]
        intake.check_batch(blobs)
        if mode=="quantitative_analysis":
            if len(blobs)!=1 or not blobs[0][0].lower().endswith(".txt"):
                raise ValueError("定量上传仅接受单个已计算的 TXT 统计摘要，原始数据请先交给本地统计模块。")
            material,_=intake.decode_text(blobs[0][1])
            st.caption(f"待提交统计摘要：{len(material):,} / 20,000 字符")
            with st.expander("预览实际提交文本（前 3,000 字符）",expanded=True):st.text(material[:3000])
            return intake.ensure_budget(material),bool(material.strip())
        parsed=[intake.parse(n,b) for n,b in blobs]
        cols=[]
        for i,d in enumerate(parsed):
            st.markdown("**文件 "+str(i+1)+"**")
            st.text(d["name"])
            st.caption(d.get("note","表格记录 "+str(d["count"])+"；仅选定文本列。"))
            if d["kind"]=="table":
                default=intake.guess_column(d)
                options=[None]+d["columns"]
                col=st.selectbox("选择包含实际研究原文的列",options,index=options.index(default),
                    format_func=lambda x:x if x is not None else "请选择原文列",key=f"s110_col_{i}_{d['sha256']}")
                # Explicitly displayed mapping can be confirmed before transmission.
                cols.append(col)
                st.dataframe([dict(r["values"]) for r in d["rows"][:5]],hide_index=True,width="stretch")
            else:cols.append(None)
        if any(d["kind"]=="table" and c is None for d,c in zip(parsed,cols)):
            st.info("请完成文本列选择。");return "",False
        result=intake.build(parsed,cols)
        st.dataframe(rows_in_chinese(result["summaries"],INTAKE_COLUMNS),hide_index=True,width="stretch")
        st.caption("每个文件分别统计空白和重复文本；空白不提交，重复保留。片段内部统一空白，原始文本保留在可下载的本地索引中；片段数不是人数。")
        with st.expander("证据及原文预览（前 20 条）",expanded=True):
            st.dataframe(rows_in_chinese([{k:r[k] for k in ("id","file","location","text")} for r in result["records"][:20]],INTAKE_COLUMNS),hide_index=True,width="stretch")
        st.caption("建议提交研究前保存来源索引，以便后续按编号找到具体文件和位置。历史报告保存提交文本，不自动附带这个本地索引。")
        st.download_button("下载原文与来源对照表（JSON，含敏感资料请勿公开）",
                           json.dumps({"records":result["records"],"summaries":result["summaries"]},ensure_ascii=False,indent=2),
                           "insight_evidence_index.json","application/json",key="s110_index")
        material=result["material"]
        st.caption(f"待提交资料：{len(material):,} / 20,000 字符；完整编号后资料，不自动截断。")
        with st.expander("预览实际提交文本（前 3,000 字符）"):st.text(material[:3000])
        return select_batch(material,mode)
    except Exception as e:
        if isinstance(e,ValueError):st.warning(str(e))
        else:st.warning("文件无法完整读取。请检查格式、文件是否损坏、是否加密；未提交任何资料。")
        return "",False
