"""Local-first assisted cleaning: no automatic business corrections or model execution."""
import csv, hashlib, io, json, math, re, zipfile
from collections import Counter
from copy import deepcopy
from datetime import date, datetime
from statistics import median, mean
from decimal import Decimal, InvalidOperation
from openpyxl import Workbook, load_workbook
from modules.data_loader import decode_text, validate_headers
from modules.data_audit import is_missing
from modules.data_cleaner import normalize_date

MAX_BYTES=8*1024*1024
MAX_ROWS=100_000
MAX_CELLS=500_000
PLACEHOLDERS={'na','n/a','null','none','--','-','未知','未填写','不详','999','-999'}
NUMERIC=re.compile(r'^[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$')
FORMULA_PREFIX=('=','+','-','@','\t','\r','\n')

def _bounds(cols,rows):
    if not cols or len(cols)>250 or rows>MAX_ROWS or len(cols)*rows>MAX_CELLS:
        raise ValueError('表格超出本模块安全范围（250 列、10 万行、50 万单元格）。请拆分。')

def sheets(name,raw):
    if len(raw)>MAX_BYTES:raise ValueError('单文件最多 8 MiB，请拆分。')
    if name.lower().endswith('.csv'):return ['CSV']
    if not name.lower().endswith('.xlsx'):raise ValueError('仅支持 CSV / XLSX。')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(x.file_size for x in z.infolist())>64*1024*1024 or len(z.infolist())>2000:raise ValueError('Excel 解压体积或内部文件数超限，请拆分。')
    w=load_workbook(io.BytesIO(raw),read_only=True,data_only=False)
    try:return w.sheetnames
    finally:w.close()

def load(name,raw,sheet=None):
    names=sheets(name,raw)
    if name.lower().endswith('.csv'):
        txt,_=decode_text(raw); reader=csv.reader(io.StringIO(txt,newline=''));cols=validate_headers(next(reader,[]));rows=[];loc=[]
        # Logical CSV record numbering including blank records, not physical line numbering.
        for rn,values in enumerate(reader,2):
            if not values:continue
            if len(values)!=len(cols):raise ValueError(f'CSV 记录 {rn} 列数与表头不一致。')
            _bounds(cols,len(rows)+1);rows.append(dict(zip(cols,values)));loc.append(rn)
    else:
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=False)
        try:
            ws=w[sheet or names[0]]
            # Reject an overlarge declared sheet rather than silently crop.
            if ws.max_column and ws.max_row:_bounds(range(ws.max_column),max(0,ws.max_row-1))
            it=ws.iter_rows(); header=next(it,()); cols=validate_headers([c.value for c in header]);rows=[];loc=[]
            if any(c.data_type=='f' for c in header):raise ValueError('表头含公式，请另存为值。')
            for rn,cells in enumerate(it,2):
                if any(c.data_type in ('f','e') for c in cells):
                    raise ValueError(f'第 {rn} 行含公式或 Excel 错误值；请先核对并另存为值。')
                if all(c.value is None for c in cells):continue
                _bounds(cols,len(rows)+1)
                rows.append(dict(zip(cols,[c.value for c in cells])));loc.append(rn)
        finally:w.close()
    return {'columns':cols,'rows':rows,'source_rows':loc,'source':{'file':name,'sheet':sheet or names[0],'sha256':hashlib.sha256(raw).hexdigest()}}

def num(v):
    if isinstance(v,bool) or is_missing(v):raise ValueError('非数值')
    if isinstance(v,(int,float)):
        if not math.isfinite(v) or abs(v)>1e15:raise ValueError('非有限数字或数值范围需核对')
        return v
    s=str(v).strip()
    if not NUMERIC.fullmatch(s):raise ValueError('非明确数字格式；货币、百分比、单位须核对')
    try:d=Decimal(s.replace(',',''))
    except InvalidOperation:raise ValueError('非数值') from None
    if not d.is_finite() or abs(d)>Decimal('1e15') or len(d.as_tuple().digits)>15:raise ValueError('数字精度或范围需核对')
    return int(d) if d==d.to_integral_value() else float(d)

def hint(c):
    s=c.strip().casefold().replace('_',' ').replace(' ','')
    if s in ('年龄','age'):return '疑似年龄；建议确认上下限（如成年人样本 18–120）'
    if s in ('金额','价格','amount','price','销售额','订单金额'):return '疑似金额；负值可能是退款，先核对币种和口径'
    if s in ('评分','满意度','rating','satisfaction'):return '疑似量表；核对量表范围及缺失值编码'
    if s in ('id','userid','customerid','用户id','用户编号','订单id','订单编号'):return '疑似标识符；保留前导零，确认唯一性与记录粒度'
    if '日期' in s or s in ('date','orderdate'):return '疑似日期；确认日期格式、时间范围'
    return '请按业务定义确认字段含义'


def suggested_rules(data):
    # Deliberately narrow aliases; no automatic missing codes, range or deletion.
    aliases={
        'id':{'id','userid','customerid','用户编号','用户id','客户编号','订单编号','订单id','orderid'},
        'number':{'年龄','age','金额','amount','订单金额','价格','price','满意度','satisfaction','评分','rating'},
        'text':{'城市','city','地区','region','渠道','channel'},
        'date':{'日期','date','orderdate','订单日期','交易日期'}
    }
    out={}
    for c in data['columns']:
        name=c.strip().casefold().replace('_','').replace(' ','')
        for kind,words in aliases.items():
            if name in words:out[c]={'kind':kind};break
    return out

def token(v):
    return (type(v).__name__,str(v))

def audit(data,rules=None):
    rules=rules or {}; rows=data['rows']; out=[]; examples=[]; n=len(rows)
    for c in data['columns']:
        rule=rules.get(c,{})
        values=[r.get(c) for r in rows]
        present=[v for v in values if not is_missing(v)]
        counts=Counter(token(v) for v in present)
        candidate=0; invalid=0; spaces=0; range_errors=0
        numeric=[]
        for i,v in enumerate(values):
            if is_missing(v):continue
            if isinstance(v,str) and v.strip()!=v:spaces+=1
            if str(v).strip().casefold() in PLACEHOLDERS or str(v).strip() in rule.get('missing',[]):candidate+=1
            if str(v).strip() in rule.get('missing',[]):continue
            if rule.get('kind')=='number':
                try:
                    x=num(v)
                    if ((rule.get('min') is not None and x<rule['min']) or (rule.get('max') is not None and x>rule['max'])):
                        range_errors+=1
                        if len(examples)<100:examples.append({'列':c,'来源记录':data['source_rows'][i],'问题':'超出确认范围','值':v})
                    else:numeric.append(x)
                except ValueError:
                    invalid+=1
                    if len(examples)<100:examples.append({'列':c,'来源记录':data['source_rows'][i],'问题':'数值格式需核对','值':v})
            elif rule.get('kind')=='date':
                try:normalize_date(v)
                except ValueError:
                    invalid+=1
                    if len(examples)<100:examples.append({'列':c,'来源记录':data['source_rows'][i],'问题':'日期格式需核对','值':v})
        out.append({'column':c,'hint':hint(c),'missing':n-len(present),'candidate_missing_codes':candidate,'whitespace':spaces,'distinct':len(counts),'repeated_values':sum(k-1 for k in counts.values()),'id_duplicate_excess':sum(k-1 for k in counts.values()) if rule.get('kind')=='id' else None,'types':dict(Counter(type(v).__name__ for v in present)),'invalid_format':invalid,'out_of_range':range_errors})
    dup=sum(v-1 for v in Counter(tuple(token(r.get(c)) for c in data['columns']) for r in rows).values())
    return {'rows':n,'columns':out,'exact_duplicate_excess':dup,'examples':examples}

def fingerprint(data,rules,drop=False):
    return hashlib.sha256(json.dumps([data,rules,drop],ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()

def validate_rules(data,rules):
    if set(rules)-set(data['columns']):raise ValueError('规则引用了不存在的字段。')
    for c,r in rules.items():
        if r.get('kind') not in ('keep','text','number','date','id'):raise ValueError('不支持的规则。')
        if r.get('kind') in ('id','keep') and (r.get('missing') or r.get('mapping')):raise ValueError('保护字段不能替换。')
        if r.get('kind')!='text' and r.get('mapping'):raise ValueError('分类映射只能用于文本列。')
        if r.get('kind')!='number' and (r.get('min') is not None or r.get('max') is not None):raise ValueError('上下限只适用于数字列。')
        lo,hi=r.get('min'),r.get('max')
        if lo is not None and hi is not None and lo>hi:raise ValueError('最小值大于最大值。')

def execute(data,rules,drop=False):
    validate_rules(data,rules)
    clean=deepcopy(data);clean['rows']=[];clean['source_rows']=[]
    log=[];issues=[];seen=set()
    for rn,row in zip(data['source_rows'],data['rows']):
        sig=tuple(token(row.get(c)) for c in data['columns'])
        if drop and sig in seen:
            log.append({'row':rn,'column':'','action':'delete_exact_duplicate','before':json.dumps(row,ensure_ascii=False,default=str),'after':None});continue
        seen.add(sig);new=deepcopy(row)
        for c,r in rules.items():
            kind=r['kind']; old=row.get(c);v=old
            if kind in ('keep','id'):continue
            if is_missing(old) or str(old).strip() in r.get('missing',[]):v=None
            else:
                try:
                    if kind=='number':
                        v=num(old)
                        if ((r.get('min') is not None and v<r['min']) or (r.get('max') is not None and v>r['max'])):raise ValueError('超出确认范围，保留原值')
                    elif kind=='date':v=normalize_date(old)
                    elif kind=='text':
                        v=str(old).strip() if isinstance(old,str) else old
                        if isinstance(v,str):v=r.get('mapping',{}).get(v,v)
                except ValueError as e:
                    issues.append({'row':rn,'column':c,'value':old,'reason':str(e)});v=old
            if token(old)!=token(v):
                log.append({'row':rn,'column':c,'action':'normalize','before':old,'after':v})
            new[c]=v
        clean['rows'].append(new);clean['source_rows'].append(rn)
    before=audit(data,rules);after=audit(clean,rules)
    # verify exact row and changed cell balance independently.
    orig=dict(zip(data['source_rows'],data['rows']))
    actual=sum(token(orig[rn].get(c))!=token(row.get(c)) for rn,row in zip(clean['source_rows'],clean['rows']) for c in data['columns'])
    deleted=len(data['rows'])-len(clean['rows'])
    if actual!=sum(x['action']=='normalize' for x in log) or deleted!=sum(x['action']=='delete_exact_duplicate' for x in log):
        raise RuntimeError('修改记录核对未通过。')
    result={'data':clean,'before':before,'after':after,'log':log,'issues':issues,'changed':actual,'deleted':deleted,'rules':deepcopy(rules),'fingerprint':fingerprint(data,rules,drop)}
    result['verification']=verify_result(data,result,drop)
    return result

def left_join(left,right,left_key,right_key):
    """Many-to-one only; exact type-sensitive keys, no blank or duplicate right keys."""
    if left_key not in left['columns'] or right_key not in right['columns']:raise ValueError('连接字段不存在。')
    index={}
    for row,rn in zip(right['rows'],right['source_rows']):
        v=row.get(right_key)
        if is_missing(v):raise ValueError('右表匹配键有空值，请先核对。')
        k=token(v)
        if k in index:raise ValueError('右表匹配键重复；连接可能扩大行数，已阻止。')
        index[k]=(row,rn)
    added={c:'右表_'+c for c in right['columns'] if c!=right_key}
    extra=['右表_来源记录','右表_匹配状态']
    cols=left['columns']+list(added.values())+extra
    if len(set(cols))!=len(cols):raise ValueError('连接后字段名冲突，请先重命名。')
    _bounds(cols,len(left['rows']))
    rows=[];used=set()
    for row in left['rows']:
        v=row.get(left_key); k=token(v); match=index.get(k) if not is_missing(v) else None
        if match:used.add(k)
        rows.append({**row,**{out:match[0].get(c) if match else None for c,out in added.items()},extra[0]:match[1] if match else None,extra[1]:'已匹配' if match else '未匹配'})
    return {'columns':cols,'rows':rows,'source_rows':left['source_rows'][:],'source':{'left':left['source'],'right':right['source'],'left_key':left_key,'right_key':right_key},'join_summary':{'left_rows':len(rows),'matched':sum(r[extra[1]]=='已匹配' for r in rows),'unmatched_right_keys':len(index)-len(used)}}

def summary(data,column,kind):
    values=[r.get(column) for r in data['rows'] if not is_missing(r.get(column))]
    if kind=='number':
        nums=[]; invalid=0
        for v in values:
            try:nums.append(num(v))
            except ValueError:invalid+=1
        return {'valid':len(nums),'missing':len(data['rows'])-len(values),'invalid':invalid,'mean':mean(nums) if nums else None,'median':median(nums) if nums else None,'min':min(nums) if nums else None,'max':max(nums) if nums else None}
    counts=Counter(str(v) for v in values)
    return [{'类别':v,'频数':n,'有效记录占比':n/len(values)} for v,n in counts.most_common()]

def verify_result(original,result,drop):
    """Reconcile coordinates and deleted-row eligibility independently of execution counters."""
    d=result['data']; cols=original['columns']; orig=dict(zip(original['source_rows'],original['rows']))
    expected=[]; removed=[]; seen=set()
    for rn,row in orig.items():
        sig=tuple(token(row.get(c)) for c in cols)
        if drop and sig in seen:removed.append(rn)
        else:expected.append(rn)
        seen.add(sig)
    if d['source_rows']!=expected or d['columns']!=cols or len(d['rows'])!=len(expected):raise RuntimeError('来源记录或列核验失败。')
    changes={(rn,c):(token(orig[rn].get(c)),token(row.get(c))) for rn,row in zip(d['source_rows'],d['rows']) for c in cols if token(orig[rn].get(c))!=token(row.get(c))}
    entries=[x for x in result['log'] if x['action']=='normalize']
    logged={(x['row'],x['column']):(token(x['before']),token(x['after'])) for x in entries}
    deletes=[x for x in result['log'] if x['action']=='delete_exact_duplicate']
    protected=[c for c in cols if result['rules'].get(c,{}).get('kind','keep') in ('id','keep')]
    if logged!=changes or len(entries)!=len(changes) or [x['row'] for x in deletes]!=removed or any(c in protected for rn,c in changes):raise RuntimeError('修改坐标、删除资格或保护字段核验失败。')
    if any(json.loads(x['before'])!=json.loads(json.dumps(orig[x['row']],ensure_ascii=False,default=str)) for x in deletes):raise RuntimeError('删除原文日志核验失败。')
    if result['changed']!=len(changes) or result['deleted']!=len(removed):raise RuntimeError('修改数量核验失败。')
    return {'来源行及列':'通过','重复删除资格':'通过','修改坐标及前后值':'通过','保护字段不变':'通过','删除原文可追溯':'通过','行数及修改数平衡':'通过'}

def exclusion(v,r):
    """Single, exclusive classification: missing / format / range / valid."""
    if is_missing(v) or str(v).strip() in r.get('missing',[]):return 'missing'
    try:
        if r.get('kind')=='number':
            x=num(v)
            if (r.get('min') is not None and x<r['min']) or (r.get('max') is not None and x>r['max']):return 'range'
        elif r.get('kind')=='date':normalize_date(v)
    except ValueError:return 'format'
    return 'valid'

def validated_summary(data,column,rule):
    if rule.get('kind')!='number':raise ValueError('只对已确认数字字段计算数值统计。')
    counts=Counter(); nums=[]
    for row in data['rows']:
        v=row.get(column); state=exclusion(v,rule);counts[state]+=1
        if state=='valid':nums.append(num(v))
    n=len(data['rows'])
    if sum(counts.values())!=n:raise RuntimeError('统计分母核验失败。')
    return {'total':n,'valid':len(nums),'missing':counts['missing'],'invalid_format':counts['format'],'out_of_range':counts['range'],'mean':mean(nums) if nums else None,'median':median(nums) if nums else None,'min':min(nums) if nums else None,'max':max(nums) if nums else None}

def analysis_data(result):
    """Separate analysis input: blank only unresolved numeric/date cells, retain rows and audit copy."""
    d=deepcopy(result['data']); masked=[]
    for rn,row in zip(d['source_rows'],d['rows']):
        for c,r in result['rules'].items():
            if r.get('kind') not in ('number','date'):continue
            v=row.get(c);status=exclusion(v,r)
            if status in ('format','range'):
                masked.append({'row':rn,'column':c,'value':v,'reason':status})
                row[c]=None
    return d,masked

METRIC_LABELS={'total':'总记录','valid':'有效数值数','missing':'缺失数','invalid_format':'格式异常数（不参与）','out_of_range':'范围异常数（不参与）','mean':'平均值','median':'中位数','min':'最小值','max':'最大值'}
AUDIT_LABELS={'column':'字段','hint':'核对建议','missing':'空值数','candidate_missing_codes':'疑似缺失编码数','whitespace':'首尾空格数','distinct':'不同值数','repeated_values':'重复值数（非重复行）','id_duplicate_excess':'重复编号额外数','types':'类型分布','invalid_format':'格式异常数','out_of_range':'范围异常数'}
KIND_LABELS={'keep':'保留原样','id':'编号保护','text':'文本 / 分类','number':'数字','date':'日期'}

def _write_table(w,name,headers,rows,percent=()):
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.utils import get_column_letter
    s=w.create_sheet(name); s.freeze_panes='A2'
    # Fixed, bounded widths; long metadata wraps. Set before streaming first row.
    for i,h in enumerate(headers,1):
        wide=any(x in h for x in ('说明','规则','依据','原值','前值','后值','建议','原因','数值','映射','备注','来源','指标'))
        s.column_dimensions[get_column_letter(i)].width=40 if wide else max(16,min(30,len(str(h))*2+3))
    def cell(v,i,head=False):
        if isinstance(v,(dict,list,tuple)):v=json.dumps(v,ensure_ascii=False,default=str)
        if isinstance(v,str) and (len(v)>32767 or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]',v)):raise ValueError('单元格超过 Excel 长度限制或含不支持的控制字符，请核对原文。')
        c=WriteOnlyCell(s,value=v)
        if isinstance(v,str):c.data_type='s'
        c.font=Font(name='Microsoft YaHei',size=10,bold=head,color='FFFFFF' if head else '182C3A')
        c.alignment=Alignment(vertical='center',wrap_text=True)
        if head:c.fill=PatternFill('solid',fgColor='17646B')
        elif i in percent and isinstance(v,(float,int)):c.number_format='0.0%'
        elif isinstance(v,float):c.number_format='0.00############'
        return c
    s.row_dimensions[1].height=30
    s.append([cell(v,i,True) for i,v in enumerate(headers)])
    count=1
    for values in rows:
        count+=1
        values=list(values)
        lines=max((max(1, sum(2 if ord(ch)>255 else 1 for ch in str(v or '')) // max(1,int(s.column_dimensions[get_column_letter(i+1)].width)-2)+1, str(v or '').count('\n')+1) for i,v in enumerate(values)),default=1)
        s.row_dimensions[count].height=min(120,max(18,15*lines))
        s.append([cell(v,i) for i,v in enumerate(values)])
    s.auto_filter.ref=f'A1:{get_column_letter(len(headers))}{count}'

def export(result):
    w=Workbook(write_only=True)
    d=result['data']; _,masked=analysis_data(result)
    def write(name,cols,rows,percent=()):_write_table(w,name,cols,rows,percent)
    write('清洗说明',['项目','数值 / 说明'],[['来源',d['source']],['清洗前行数',result['before']['rows']],['清洗后行数',result['after']['rows']],['改动单元格',result['changed']],['删除重复记录',result['deleted']],['未解决转换问题',len(result['issues'])],['分析副本排除单元格',len(masked)],['输入及规则指纹',result['fingerprint']],['关联统计',d.get('join_summary','不适用')],['限制','清洗数据保留异常。初步统计排除已确认数字范围及格式异常，未做业务真实性验证，币种、单位及样本口径须另行确认；分析副本仅空置这些单元格，保留全部清洗后记录。']])
    source_col='来源记录号'
    while source_col in d['columns']:source_col='_'+source_col
    write('清洗数据',[source_col]+d['columns'],([rn]+[r.get(c) for c in d['columns']] for rn,r in zip(d['source_rows'],d['rows'])))
    for label,key in [('清洗前审计','before'),('清洗后审计','after')]:
        rows=result[key]['columns'];cols=list(rows[0]) if rows else [];write(label,[AUDIT_LABELS.get(c,c) for c in cols],([r.get(c) for c in cols] for r in rows))
    actions={'normalize':'标准化','delete_exact_duplicate':'删除完全重复行'}
    write('修改记录',['来源记录号','字段','操作','修改前值','修改后值'],([r['row'],r['column'],actions[r['action']],r['before'],r['after']] for r in result['log']))
    write('待人工核对',['来源记录号','字段','原值','原因'],([r.get(c) for c in ('row','column','value','reason')] for r in result['issues']))
    stats=[]
    for c,r in result['rules'].items():
        if r['kind']=='number':
            q=validated_summary(d,c,r)
            for metric,value in q.items():stats.append([c,METRIC_LABELS[metric],value,None])
        elif r['kind']=='text':
            for item in summary(d,c,'category')[:20]:
                stats.append([c,'类别：'+item['类别'],item['频数'],item['有效记录占比']])
    write('初步统计',['字段','指标（类别最多20项）','值','非空记录占比'],stats,(3,))
    write('规则总览',['字段','处理方式','缺失编码','最小值','最大值','分类映射'],([c,KIND_LABELS[r.get('kind','keep')],r.get('missing',[]),r.get('min'),r.get('max'),r.get('mapping',{})] for c in d['columns'] for r in [result['rules'].get(c,{'kind':'keep'})]))
    write('复核结果',['核验项目','结果'],list(result['verification'].items())+[['分析副本排除数',len(masked)],['注意','结构核验通过不等于业务真值正确；异常原值仍保存在清洗数据和待人工核对。']])
    buf=io.BytesIO();w.save(buf);return buf.getvalue()

def data_workbook(data):
    """Standalone first-sheet table; caller distinguishes audit and analysis copies."""
    w=Workbook(write_only=True)
    _write_table(w,'数据',data['columns'],([r.get(c) for c in data['columns']] for r in data['rows']))
    b=io.BytesIO();w.save(b);return b.getvalue()
