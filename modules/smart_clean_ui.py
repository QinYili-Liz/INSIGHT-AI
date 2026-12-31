"""Guided local preparation with explicit rules and opt-in advisory."""
import hashlib,json,textwrap
import streamlit as st
from modules import smart_clean as sc, smart_plan as sp

DEMO='用户编号,城市,年龄,金额,满意度,备注\n001, 上海 ,24,"1,200",5,首次购买\n002,上海市,200,-100,4,可能退款\n003,北京,999,350,--,缺失待确认\n003,北京,999,350,--,缺失待确认\n004,北京,31,SGD 50,6,核对币种\n005,上海,27,80,3,正常\n'.encode('utf-8-sig')
MIME='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
KINDS={'保留原样':'keep','编号（保护）':'id','文本 / 分类':'text','数字（允许明确千位逗号）':'number','日期':'date'}
LABELS={v:k for k,v in KINDS.items()}
def show_audit(a):
    st.dataframe([{'字段':r['column'],'建议核对':r['hint'],'空值':r['missing'],'疑似缺失编码':r['candidate_missing_codes'],'首尾空格':r['whitespace'],'不同值':r['distinct'],'重复值(不代表重复记录)':r['repeated_values'],'编号重复(额外)':'未指定' if r['id_duplicate_excess'] is None else str(r['id_duplicate_excess']),'格式异常':r['invalid_format'],'范围异常':r['out_of_range']} for r in a['columns']],hide_index=True,width='stretch')
    st.caption(f"完全相同记录的额外重复数：{a['exact_duplicate_excess']}。疑似缺失编码（如 999）只是提示，不自动替换。")
    if a['examples']:st.dataframe([{k:str(v) if v is not None else '' for k,v in row.items()} for row in a['examples']],hide_index=True,width='stretch')

def render():
    st.header('智能数据清洗与分析')
    st.caption('上传或尝试模拟数据 → 阅读体检 → 确认字段规则 → 预览并执行 → 下载。所有步骤默认在本机，不需要 API Key。')
    source=st.radio('数据来源',['上传实际文件','体验模拟数据'],horizontal=True,key='sc_source')
    if source=='体验模拟数据':
        st.info('虚构示例，包含重复、非标准金额、异常年龄和缺失编码，不是真实市场数据。')
        name,raw='synthetic_dirty_demo.csv',DEMO
        st.download_button('下载模拟原始数据',raw,name,'text/csv',key='sc_demo')
    else:
        f=st.file_uploader('上传 CSV 或 Excel（首行为字段名）',type=['csv','xlsx'],key='sc_upload')
        if not f:return
        name,raw=f.name,f.getvalue()
    try:
        names=sc.sheets(name,raw); sid=hashlib.sha256(raw).hexdigest()[:16]
        sheet=st.selectbox('选择 Excel 工作表',names,key='sc_sheet_'+sid) if len(names)>1 else names[0]
        data=sc.load(name,raw,sheet)
        st.success(f"已读取 {len(data['rows']):,} 条记录、{len(data['columns'])} 个字段 · {sheet}")
        if not data['rows']:st.warning('没有可处理的记录。');return
        with st.expander('关联另一份资料（可选，如用户表 + 订单表）'):
            f2=st.file_uploader('上传右表：匹配字段必须唯一',type=['csv','xlsx'],key='sc_right')
            if f2:
                b=f2.getvalue(); n2=sc.sheets(f2.name,b); sh2=st.selectbox('右表工作表',n2,key='sc_right_sheet_'+hashlib.sha256(b).hexdigest()[:16])
                right=sc.load(f2.name,b,sh2)
                lk=st.selectbox('左表匹配字段',data['columns'],key='sc_lkey_'+sid+str(sheet))
                rk=st.selectbox('右表匹配字段',right['columns'],key='sc_rkey_'+hashlib.sha256(b).hexdigest()[:16]+str(sh2))
                if st.checkbox('确认使用精确左连接（保留全部左表行、不自动转换编号）',key='sc_join_'+sid+hashlib.sha256(b).hexdigest()[:16]+str([sheet,sh2,lk,rk])):
                    data=sc.left_join(data,right,lk,rk);j=data['join_summary']
                    st.info(f"左表 {j['left_rows']} 行，匹配 {j['matched']} 行，未匹配 {j['left_rows']-j['matched']} 行；右表未使用键 {j['unmatched_right_keys']} 个。")
    except (ValueError,OSError,KeyError,TypeError) as e:
        st.warning('无法准备数据：'+str(e));return
    except Exception:
        st.warning('无法解析文件，请确认是有效 CSV 或 XLSX。');return
    identity=sc.fingerprint(data,{},False)[:20]
    st.subheader('1 · 数据体检')
    st.dataframe([{c:str(row.get(c,'')) if row.get(c) is not None else '' for c in data['columns']} for row in data['rows'][:20]],hide_index=True,width='stretch')
    # A proposal is just editable data; no automatic rule application.
    demo=source=='体验模拟数据' and 'join_summary' not in data
    draft_key='sc_draft_'+identity
    if draft_key not in st.session_state:
        st.session_state[draft_key]={'rules':sp.local_rules(data,demo),'notes':{},'rev':0,'origin':'模拟资料已知规则' if demo else '免费本地字段推荐'}
    draft=st.session_state[draft_key]
    base=sc.audit(data,sp.local_rules(data,False))
    show_audit(base)
    with st.expander('AI 生成整份清洗方案（可选、可能付费）'):
        from modules.smart_advisor import propose,plan_context
        from modules.research_studio_provider import PROVIDERS
        provider=st.selectbox('服务商',list(PROVIDERS),format_func=lambda p:PROVIDERS[p]['label'],key='sc_provider')
        model=st.selectbox('模型',PROVIDERS[provider]['models'],key='sc_model_'+provider)
        api_key=st.text_input('API Key（不会写入项目文件）',type='password',key='sc_key_'+provider)
        ctx=plan_context(data); fp=hashlib.sha256(json.dumps(ctx,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        st.caption('仅发送字段名、类型、汇总计数和已出现的常见缺失编码（如 999 / --）。不发送完整行、原文、文件名、分类值或编号值。字段名仍可能敏感。模型只建议规则，不删除记录；分类映射需在本机确认。')
        st.json(ctx,expanded=False)
        ok=st.checkbox('确认以上信息已脱敏并允许发送，了解费用',key='sc_ai_ok_'+identity+fp+provider+model)
        if st.button('生成 AI 方案（将替换下方待确认草稿）',disabled=not ok or len(data['columns'])>35,key='sc_ai_run'):
            try:
                with st.spinner('正在生成方案（不会自动重试）…'):
                    rules,notes,analysis=propose(provider,model,api_key,data,confirmed=ok)
                draft={'rules':rules,'notes':notes,'analysis':analysis,'rev':draft['rev']+1,'origin':'AI 建议（未执行）'}
                st.session_state[draft_key]=draft
            except ValueError as e:st.warning(str(e))
        if len(data['columns'])>35:st.caption('AI 单次最多35列；本地方案仍可使用。')
    st.subheader('2 · 一次性审核清洗方案')
    st.caption('所有字段集中在一张表。双击要修改的单元格；缺失编码用 | 隔开，分类映射用 原值 => 标准值，多组用 | 隔开。无需逐列保存。')
    st.info('当前草稿：'+draft['origin']+'。建议不是已执行的清洗规则，请确认实际业务含义。不确定则保留原样。')
    if draft.get('analysis'):
        with st.expander('AI 推荐的分析方法'):
            for item in draft['analysis']:st.text(textwrap.fill(item,width=76,replace_whitespace=False))
    if st.button('恢复免费本地建议（重置草稿）',key='sc_reset_plan'):
        st.session_state[draft_key]={'rules':sp.local_rules(data,demo),'notes':{},'rev':draft['rev']+1,'origin':'模拟资料已知规则' if demo else '免费本地字段推荐'}
        st.rerun()
    if demo:
        if draft['origin']=='模拟资料已知规则':
            st.caption('初始模拟草稿预填年龄 0–120 / 999、满意度 1–5 / --、城市上海市 => 上海；实际执行以当前表格为准。')
        else:
            st.caption('当前不是初始模拟草稿。已知模拟口径：年龄 0–120 / 999、满意度 1–5 / --、城市上海市 => 上海。可在表下选择建议，或恢复模拟草稿。')
    if draft.get('notes'):
        with st.expander('查看完整 AI 字段理由与风险（不截断）'):
            for field,note in draft['notes'].items():
                st.text(field)
                st.text(textwrap.fill(note,width=76,replace_whitespace=False))
    editor=st.data_editor(sp.editor_rows(data,draft['rules'],draft.get('notes')),num_rows='fixed',hide_index=True,width='stretch',
        disabled=['字段','依据 / 待核对'],
        column_config={'处理方式':st.column_config.SelectboxColumn('处理方式',options=list(sp.KINDS),required=True),
                       '最小值':st.column_config.TextColumn('最小值（可空）'),
                       '最大值':st.column_config.TextColumn('最大值（可空）'),
                       '依据 / 待核对':st.column_config.TextColumn('依据 / 待核对',width='large')},
        key='sc_editor_'+identity+'_'+str(draft['rev']))
    if hasattr(editor,'to_dict'):editor=editor.to_dict('records')
    drop=st.checkbox('删除完全相同的原始记录（确认确属重复时选择）',key='sc_drop_'+identity)
    valid=True; rules={}; current=''
    try:
        rules=sp.parse_editor(data,editor)
        current=sc.fingerprint(data,rules,drop)

    except ValueError as e:
        valid=False;st.warning(str(e))
    review=[]
    if valid:
        options=sp.quick_options(data,rules,demo)
        if options:
            st.markdown('**快速补齐规则（可选）**')
            st.caption('只选择你已经确认的业务定义，一次填入表格，无需手打编码。未选择的规则保留，仍可手动编辑。')
            choices=st.multiselect('选择确认采纳的建议',list(range(len(options))),format_func=lambda i:options[i]['label'],key='sc_quick_pick_'+identity+current)
            if st.button('将所选建议填入草稿',disabled=not choices,key='sc_quick_apply'):
                try:
                    updated=sp.apply_quick_options(data,rules,choices,demo)
                    st.session_state[draft_key]={**draft,'rules':updated,'rev':draft['rev']+1,'origin':draft['origin'].split(' + ')[0]+' + 已采纳建议'}
                    st.rerun()
                except ValueError as e:st.warning(str(e))
        review=sp.review_items(data,rules,drop,base)
        st.markdown('**执行前核对清单**')
        if review:
            st.dataframe(review,hide_index=True,width='stretch')
            st.caption('这些项目是待确认业务口径，不代表所有值错误。可修改规则，也可明确保留不确定项。')
        else:st.success('当前未发现本检查清单中的待确认项目；仍需核实实际业务定义。')
    unresolved_ok=True
    if valid and review:
        unresolved_ok=st.checkbox('我已核对上述项目，未解决事项暂按当前规则保留；统计结果仅供初步参考',key='sc_review_ok_'+identity+current)
    st.subheader('3 · 预览、执行与核对')
    accepted=st.checkbox('我已审核整份方案，确认按当前规则生成本地预览',key='sc_plan_confirm_'+identity+current,disabled=not valid or not unresolved_ok)
    if st.button('生成本地清洗预览（不覆盖原始文件）',key='sc_preview',disabled=not valid or not unresolved_ok or not accepted):
        try:st.session_state['sc_result_'+identity]=sc.execute(data,rules,drop)
        except (ValueError,RuntimeError) as e:st.warning(str(e))
    result=st.session_state.get('sc_result_'+identity)
    ready=valid and unresolved_ok and accepted and result is not None and result['fingerprint']==current
    if ready:
        st.success('结构核验通过：来源记录、删除资格、修改坐标、保护字段和行数全部核对。业务原值仍需人工确认。')
        for col,label,value in zip(st.columns(4),['原始记录','清洗记录','修改单元格','待核对转换'],[result['before']['rows'],result['after']['rows'],result['changed'],len(result['issues'])]):col.metric(label,value)
        st.write('清洗后数据质量')
        show_audit(result['after'])
        if result['issues']:st.dataframe([{'来源记录':r['row'],'字段':r['column'],'原值':str(r['value']),'原因':r['reason']} for r in result['issues'][:100]],hide_index=True,width='stretch')
        if result['log']:
            st.dataframe([{'来源记录':r['row'],'字段':r['column'],'操作':'标准化' if r['action']=='normalize' else '删除完全重复行','修改前':repr(r['before']),'修改后':repr(r['after'])} for r in result['log'][:100]],hide_index=True,width='stretch')
        st.caption('上方最多预览100项，导出含完整日志。引号表示文本，便于区分文本数字与真正数字。')
    else:
        if result:st.info('当前方案已变化或未确认，请重新生成预览后再下载。')
        else:st.info('审核规则后勾选确认，再生成预览。')
    st.subheader('下载交付文件')
    st.caption('清洗数据保留异常原值；分析副本仅将已确认规则下的数字／日期异常设为空值，不删除整行。两者均需人工核对业务含义。')
    st.markdown('**如何选择文件？**')
    st.markdown('- **Excel 清洗交付包**：提交给同事或主管复核，含规则、修改记录、异常和统计。\n- **清洗后数据表**：继续核查原始异常值或修订业务规则。\n- **分析用数据表**：完成业务核对后，用于定量研究、Excel 或其他统计工具。空值不是零，不能自动填零。')
    if ready and review:st.warning('仍有待确认的业务口径；下载不代表所有问题已解决。')
    confirmed=st.checkbox('已检查预览，确认下载此版本（异常仍需人工核对）',key='sc_confirm_'+identity+current,disabled=not ready)
    enabled=ready and confirmed
    files=[b'',b'',b'']; err=None
    if enabled:
        try:
            cache_key='sc_exports_'+identity
            cached=st.session_state.get(cache_key)
            if not cached or cached[0]!=current:
                analysis,masked=sc.analysis_data(result)
                cached=(current,[sc.export(result),sc.data_workbook(result['data']),sc.data_workbook(analysis)])
                st.session_state[cache_key]=cached
            files=cached[1]
        except (ValueError,RuntimeError) as e:err=str(e);enabled=False
    if err:st.warning(err)
    if not enabled:st.caption('完成预览并勾选下载确认后，以下按钮将解锁。')
    for lab,name,b,key in zip(['下载 Excel 清洗交付包（含审计）','下载清洗后数据表（保留异常原值）','下载分析用数据表（已确认格式／范围异常空置）'],
                            ['insight_cleaning.xlsx','insight_cleaned_data.xlsx','insight_analysis_data.xlsx'],files,['sc_export','sc_export_data','sc_export_analysis']):
        st.download_button(lab,b,name,MIME,key=key,disabled=not enabled)
    if not ready:return
    st.subheader('4 · 初步统计（本机）')
    st.caption('数值统计只纳入符合已确认规则的有效数字。范围、格式异常及缺失值单独计数；不删除原始行。币种、单位和样本口径仍需人工确认。')
    variables=[c for c in data['columns'] if rules[c]['kind'] in ('text','number')]
    if not variables:st.info('请先确认可分析的文本分类或数字字段。编号默认不做分布统计。');return
    variable=st.selectbox('统计字段',variables,key='sc_stat_'+identity+'_'+hashlib.sha256(str(variables).encode()).hexdigest()[:10])
    r=rules[variable]
    if r['kind']=='text':
        stats=sc.summary(result['data'],variable,'category')
        st.dataframe(stats[:100],hide_index=True,width='stretch',column_config={'有效记录占比':st.column_config.NumberColumn('有效记录占比',format='percent')})
        if stats:
            import plotly.graph_objects as go
            top=stats[:15]
            names=[x['类别'] if len(x['类别'])<=35 else x['类别'][:32]+'…（'+str(i+1)+'）' for i,x in enumerate(top)]
            fig=go.Figure(go.Bar(x=[x['频数'] for x in top],y=names,orientation='h',text=[f"{x['频数']} 条 · {x['有效记录占比']:.1%}" for x in top],textposition='auto',marker_color='#167c80',customdata=[x['类别'] for x in top],hovertemplate='%{customdata}<br>频数：%{x}<extra></extra>'))
            fig.update_layout(xaxis_title='记录数',yaxis_title=None,yaxis=dict(autorange='reversed',type='category'),height=max(260,70+34*len(top)),margin=dict(l=12,r=30,t=25,b=25),font=dict(family='Microsoft YaHei, Noto Sans CJK SC, sans-serif'))
            st.plotly_chart(fig,width='stretch')
        st.caption('占比以非空记录为分母；图表显示前15类。')
    else:
        q=sc.validated_summary(result['data'],variable,r)
        st.dataframe([{'指标':sc.METRIC_LABELS[k],'值':v} for k,v in q.items()],hide_index=True,width='stretch')
        if q['invalid_format'] or q['out_of_range']:st.warning('有数值未参与统计：请检查待人工核对记录。')
        import plotly.express as px
        values=[sc.num(row.get(variable)) for row in result['data']['rows'] if sc.exclusion(row.get(variable),r)=='valid']
        if values:
            fig=px.histogram(x=values,nbins=min(20,max(1,len(values))),color_discrete_sequence=['#167c80'])
            fig.update_layout(xaxis_title=variable,yaxis_title='记录数',height=320,margin=dict(l=12,r=20,t=20,b=30),font=dict(family='Microsoft YaHei, Noto Sans CJK SC, sans-serif'),bargap=0.08)
            st.plotly_chart(fig,width='stretch')
