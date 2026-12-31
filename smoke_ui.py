"""Optional actual Streamlit AppTest; isolated clone, no credentials or model submissions."""
import os,shutil,sys,tempfile,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def check():
    from streamlit.testing.v1 import AppTest
    def check_ok(at,stage):
        if at.exception:
            raise RuntimeError(stage+": "+str(at.exception[0].message))
        if at.error:
            raise RuntimeError(stage+": "+str(at.error[0].value))
        print("PASS:",stage)
    at=AppTest.from_file(str(ROOT/"insight_app.py"),default_timeout=60).run()
    check_ok(at,"overview")
    assert any(x.value=="£10,642,110.80" for x in at.metric)
    at.radio(key="lang095").set_value("English").run()
    check_ok(at,"English navigation")
    at.radio(key="lang095").set_value("中文").run()
    check_ok(at,"Chinese navigation")
    at.button(key="overview095_demo").click().run()
    check_ok(at,"public retail dashboard")
    assert any(x.value=="19,960" for x in at.metric)
    for page in ("数据质量与清洗","定量研究","专业研究工作室"):
        at.radio(key="nav093").set_value(page).run()
        check_ok(at,page)
    assert "原有市场研究" not in at.radio(key="nav093").options
    assert at.selectbox(key="s083_mode").value
    assert at.text_area(key="s120_notes").value==""
    assert not at.checkbox(key="s120_audio_consent").value
    at.text_area(key="s120_notes").set_value("模拟现场笔记").run()
    check_ok(at,"local interview notes without recording or API")
    assert at.text_area(key="s120_notes").value=="模拟现场笔记"
    at.selectbox(key="s083_mode").set_value("qualitative_analysis").run()
    at.text_area(key="s083_research_materials").set_value("模拟评论：设计很好。\n价格高。").run()
    check_ok(at,"offline task and material preparation")
    assert any("P0001" in x.value for x in at.text)
    at.radio(key="s110_source").set_value("上传研究文件").run()
    check_ok(at,"upload route without provider")
    at.radio(key="s110_source").set_value("直接输入 / 已有统计摘要").run()
    at.selectbox(key="s092_route").set_value("deepseek").run()
    check_ok(at,"provider configuration without submission")
    assert at.button(key="s110_submit").disabled
    at.button(key="s110_legacy").click().run()
    check_ok(at,"unconfigured optional legacy route")
    assert any("未附带私人 Dify 配置" in x.value for x in at.info)
    at.button(key="legacy096_studio").click().run()
    check_ok(at,"legacy to research studio")
    print("UI SMOKE PASSED: 13 route checks; no model submissions.")
    # Additional real widget interactions, all isolated and offline.
    at.radio(key="nav093").set_value("数据质量与清洗").run()
    at.file_uploader(key="dc_upload").upload("synthetic_reviews.csv",(ROOT/"docs"/"synthetic_reviews.csv").read_bytes(),"text/csv").run()
    assert any(m.label=="清洗后记录" for m in at.metric)
    assert not at.exception
    print("PASS: uploaded synthetic reviews and inspected local cleaning result")
    at.radio(key="nav093").set_value("定量研究").run()
    at.radio(key="q081_source").set_value("内置模拟问卷").run()
    check_ok(at,"quantitative demo setup")
    next(c for c in at.checkbox if c.key and c.key.endswith("_ipa_confirmed")).set_value(True).run()
    run=next(b for b in at.button if b.key and b.key.startswith("q081_") and b.key.endswith("_run"))
    run.click().run()
    check_ok(at,"offline quantitative calculation")
    topic=next(t for t in at.text_input if t.key and t.key.startswith("q081_") and t.key.endswith("_topic"))
    assert any(b.key=="q_current_transfer" for b in at.button)
    topic.set_value("修改后的模拟研究主题").run()
    assert not any(b.key=="q_current_transfer" for b in at.button)
    assert any("当前配置已变化" in x.value for x in at.warning)
    check_ok(at,"stale report guard")
    at.radio(key="nav093").set_value("专业研究工作室").run()
    at.text_area(key="s120_notes").set_value("模拟现场观察：库存信息不足").run()
    at.button(key="s122_notes_to_research").click().run()
    assert at.selectbox(key="s083_mode").value=="qualitative_analysis"
    assert "模拟现场观察" in at.text_area(key="s083_research_materials").value
    assert at.text_input(key="s083_research_topic").value==""
    check_ok(at,"interview notes to new research draft")
    at.selectbox(key="s092_route").set_value("dify").run()
    assert at.button(key="s110_submit").disabled
    assert at.button(key="s083_check").disabled
    check_ok(at,"unconfigured Dify blocked before submission")
    # Stub only the OCR engine to verify the editable text and transfer widgets
    # without requiring optional operating-system packages for the base smoke.
    from unittest.mock import patch
    from modules import local_media,media_setup
    with patch.object(media_setup,"ocr_status",return_value=(True,"")),patch.object(local_media,"ocr_pdf",return_value="PDF 页 1：模拟识别内容"):
        at.file_uploader(key="s120_ocr_pdf").upload("synthetic_scan.pdf",b"%PDF-1.4 synthetic interface fixture","application/pdf").run()
        at.button(key="s120_ocr").click().run()
        edited=next(t for t in at.text_area if t.key and t.key.startswith("s120_ocr_text_"))
        edited.set_value("PDF 页 1：校对后模拟文字").run()
        at.button(key="s122_ocr_to_research").click().run()
        assert at.text_area(key="s083_research_materials").value=="PDF 页 1：校对后模拟文字"
        assert not at.checkbox(key="s110_consent").value
        check_ok(at,"OCR edited text transfers without authorization (stub OCR engine)")
    print("USABILITY SMOKE PASSED: 7 additional checks; no model submissions.")
    # V1.3.1: local full-plan preview, export confirmation and stale guard.
    at.radio(key="nav093").set_value("数据质量与清洗").run()
    at.radio(key="sc_source").set_value("体验模拟数据").run()
    check_ok(at,"smart cleaning synthetic data")
    assert at.button(key="sc_ai_run").disabled
    assert at.button(key="sc_preview").disabled
    next(c for c in at.checkbox if c.key and c.key.startswith("sc_drop_")).set_value(True).run()
    next(c for c in at.checkbox if c.key and c.key.startswith("sc_review_ok_")).set_value(True).run()
    next(c for c in at.checkbox if c.key and c.key.startswith("sc_plan_confirm_")).set_value(True).run()
    assert not at.button(key="sc_preview").disabled
    at.button(key="sc_preview").click().run()
    check_ok(at,"smart cleaning approved complete plan")
    assert any(m.label=="清洗记录" and int(m.value)==5 for m in at.metric)
    assert any(m.label=="修改单元格" and int(m.value)==14 for m in at.metric)
    assert any(m.label=="待核对转换" and int(m.value)==3 for m in at.metric)
    next(c for c in at.checkbox if c.key and c.key.startswith("sc_confirm_")).set_value(True).run()
    check_ok(at,"smart cleaning approved Excel export")
    next(x for x in at.selectbox if x.key and x.key.startswith("sc_stat_")).set_value("年龄").run()
    check_ok(at,"smart cleaning valid numeric summary")
    next(c for c in at.checkbox if c.key and c.key.startswith("sc_drop_")).set_value(False).run()
    assert not any(m.label=="清洗记录" for m in at.metric)
    # Stub a conservative AI draft to exercise the new selection workflow without any API call.
    from modules import smart_clean as sc,smart_plan as sp,smart_advisor as sa
    from modules.smart_clean_ui import DEMO
    synthetic=sc.load("synthetic_dirty_demo.csv",DEMO)
    local=sp.local_rules(synthetic)
    local["备注"]={"kind":"text"}
    with patch.object(sa,"propose",return_value=(local,{"年龄":"测试理由；缺失待确认"},["描述统计"])) as fake:
        next(c for c in at.checkbox if c.key and c.key.startswith("sc_ai_ok_")).set_value(True).run()
        at.button(key="sc_ai_run").click().run()
        fake.assert_called_once()
    check_ok(at,"mock AI draft and complete reasons")
    # Use the same explicitly selected options as the known demo contract.
    options=sp.quick_options(synthetic,local,True)
    wanted=[i for i,o in enumerate(options) if o["action"] in ("missing","mapping","keep") or o["action"]=="range" and o["value"] in ([0,120],[1,5])]
    next(m for m in at.multiselect if m.key and m.key.startswith("sc_quick_pick_")).set_value(wanted).run()
    at.button(key="sc_quick_apply").click().run()
    check_ok(at,"apply selected suggestions")
    next(c for c in at.checkbox if c.key and c.key.startswith("sc_drop_")).set_value(True).run()
    next(c for c in at.checkbox if c.key and c.key.startswith("sc_review_ok_")).set_value(True).run()
    next(c for c in at.checkbox if c.key and c.key.startswith("sc_plan_confirm_")).set_value(True).run()
    at.button(key="sc_preview").click().run()
    check_ok(at,"quick option preview")
    assert any(m.label=="修改单元格" and int(m.value)==14 for m in at.metric)
    assert any(m.label=="待核对转换" and int(m.value)==3 for m in at.metric)
    print("SMART CLEANING SMOKE PASSED: complete plan, review gate, export, numeric stats, stale guard, mocked AI draft and quick suggestions; no model submissions.")



def main():
    if "--isolated" in sys.argv:
        check();return
    with tempfile.TemporaryDirectory(prefix="insight_smoke_") as td:
        p=Path(td)
        shutil.copy2(ROOT/"insight_app.py",p/"insight_app.py")
        shutil.copy2(Path(__file__),p/"smoke_ui.py")
        shutil.copytree(ROOT/"modules",p/"modules",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
        shutil.copytree(ROOT/"docs",p/"docs")
        env=os.environ.copy()
        env["LOCALAPPDATA"]=str(p/"local_app_data")
        for key in ("DEEPSEEK_API_KEY","DASHSCOPE_API_KEY"):env.pop(key,None)
        subprocess.run([sys.executable,str(p/"smoke_ui.py"),"--isolated"],cwd=p,check=True,env=env)
if __name__=="__main__":main()
