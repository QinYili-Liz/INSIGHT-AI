"""Editable local/AI proposals, never executable code. All rules remain user-confirmed."""
from collections import Counter
import math
from modules import smart_clean as sc

KINDS={'保留原样':'keep','编号（保护）':'id','文本 / 分类':'text','数字':'number','日期':'date'}
LABELS={v:k for k,v in KINDS.items()}
DEMO_RULES={'用户编号':{'kind':'id'},'城市':{'kind':'text','mapping':{'上海市':'上海'}},'年龄':{'kind':'number','missing':['999'],'min':0,'max':120},'金额':{'kind':'number'},'满意度':{'kind':'number','missing':['--'],'min':1,'max':5},'备注':{'kind':'keep'}}
def candidates(data):
    """Only known conventional tokens; no arbitrary category/raw values sent to AI."""
    return {c:dict(Counter(str(v).strip() for row in data['rows'] if (v:=row.get(c)) is not None and str(v).strip().casefold() in sc.PLACEHOLDERS)) for c in data['columns']}

def local_rules(data,demo=False):
    if demo:
        if data['columns']!=list(DEMO_RULES):raise ValueError('模拟资料字段已改变，请使用普通方案。')
        from copy import deepcopy
        return deepcopy(DEMO_RULES)
    guesses=sc.suggested_rules(data)
    return {c:guesses.get(c,{'kind':'keep'}) for c in data['columns']}

def editor_rows(data,rules,notes=None):
    cand=candidates(data); notes=notes or {}
    return [{'字段':c,'处理方式':LABELS[rules.get(c,{'kind':'keep'})['kind']],
             '缺失编码（|分隔）':'|'.join(rules.get(c,{}).get('missing',[])),
             '最小值':str(rules.get(c,{}).get('min')) if rules.get(c,{}).get('min') is not None else '',
             '最大值':str(rules.get(c,{}).get('max')) if rules.get(c,{}).get('max') is not None else '',
             '分类映射（|分隔）':'|'.join(a+' => '+b for a,b in rules.get(c,{}).get('mapping',{}).items()),
             '依据 / 待核对':notes.get(c,sc.hint(c)) + (('；疑似缺失编码 '+', '.join(f'{k}×{v}' for k,v in cand[c].items())) if cand[c] else '')}
            for c in data['columns']]

def parse_editor(data,records):
    if [r.get('字段') for r in records]!=data['columns']:raise ValueError('字段行不可增加、删除或重排。')
    rules={}
    def val(row,k):
        v=row.get(k)
        if v is None or isinstance(v,float) and math.isnan(v):return ''
        return str(v).strip()
    for row in records:
        c=row['字段']
        if row.get('处理方式') not in KINDS:raise ValueError(f'{c}：处理方式无效。')
        kind=KINDS[row['处理方式']]
        if sc.suggested_rules({'columns':[c]}).get(c,{}).get('kind')=='id' and kind not in ('keep','id'):
            raise ValueError(f'{c}：疑似编号，必须保留或保护，不能自动转换。')
        r={'kind':kind}
        missing=val(row,'缺失编码（|分隔）')
        if missing:r['missing']=list(dict.fromkeys(x.strip() for x in missing.split('|') if x.strip()))
        for k,field in [('最小值','min'),('最大值','max')]:
            v=val(row,k)
            if v:
                try:r[field]=sc.num(v)
                except ValueError:raise ValueError(f'{c}：{k}不是明确数字。') from None
        mapping=val(row,'分类映射（|分隔）')
        if mapping:
            r['mapping']={}
            for part in mapping.split('|'):
                a,sep,b=part.partition('=>');a=a.strip();b=b.strip()
                if not sep or not a or not b or a in r['mapping']:raise ValueError(f'{c}：分类映射需为 原值 => 标准值，且原值不能重复。')
                r['mapping'][a]=b
        rules[c]=r
    sc.validate_rules(data,rules)
    return rules

def warnings(data,rules):
    """Flag unreviewed known columns and unresolved candidate codes, never assume actual missingness."""
    cand=candidates(data); guesses=sc.suggested_rules(data); out=[]
    for c in data['columns']:
        r=rules.get(c,{'kind':'keep'}); kind=r['kind']
        if c in guesses and kind in ('keep',) or (c in guesses and kind!=guesses[c]['kind']):
            out.append(f'{c}：建议类型未采用；如有业务原因可保留。')
        pending=set(cand[c])-set(r.get('missing',[]))
        if pending and kind not in ('id','keep'):
            out.append(f'{c}：尚未确认疑似缺失编码 '+ '、'.join(sorted(pending))+'；并非必然缺失。')
        name=c.casefold().strip()
        if kind=='number' and name in ('年龄','age','满意度','satisfaction','评分','rating') and (r.get('min') is None or r.get('max') is None):
            out.append(f'{c}：未设完整业务范围，请核对量表或口径。')
    return out

def validate_ai(data,result):
    """A model may propose only an allowlisted field rule. No mapping, arbitrary code or deletion."""
    if not isinstance(result,dict) or set(result)!={'fields','analysis'} or not isinstance(result['fields'],list) or not isinstance(result['analysis'],list):
        raise ValueError('AI 方案结构无效。')
    cand=candidates(data); rules={}; notes={}
    if len(result['fields'])!=len(data['columns']) or len(result['analysis'])>30:raise ValueError('AI 方案未完整覆盖字段。')
    for item in result['fields']:
        if not isinstance(item,dict) or set(item)!={'field','kind','missing','min','max','reason','risk'}:raise ValueError('AI 方案字段结构无效。')
        c=item['field'];k=item['kind'];mv=item['missing']
        if not isinstance(c,str) or c not in cand or c in rules or not isinstance(k,str) or k not in LABELS:raise ValueError('AI 方案字段或类型无效。')
        if not isinstance(mv,list) or any(not isinstance(v,str) or v not in cand[c] for v in mv) or len(mv)!=len(set(mv)):raise ValueError('AI 只能建议已检出的常见缺失编码。')
        r={'kind':k}
        if mv:r['missing']=mv[:]
        for field in ('min','max'):
            v=item[field]
            if v is not None:
                if type(v) not in (float,int) or not math.isfinite(v) or abs(v)>1e15:raise ValueError('AI 上下限无效。')
                r[field]=v
        if sc.suggested_rules({'columns':[c]}).get(c,{}).get('kind')=='id' and k not in ('id','keep'):raise ValueError('AI 不得转换疑似编号。')
        if any(not isinstance(item[x],str) or len(item[x])>1000 for x in ('reason','risk')):raise ValueError('AI 解释无效。')
        rules[c]=r;notes[c]=item['reason']+'；风险：'+item['risk']
    if any(not isinstance(x,str) or len(x)>1000 for x in result['analysis']):raise ValueError('AI 分析建议无效。')
    sc.validate_rules(data,rules)
    return rules,notes

def field_name(c):
    return c.casefold().strip().replace('_','').replace(' ','')

def review_items(data,rules,drop=False,base=None):
    """Plain-language checklist including unconfirmed assumptions; not a claim of correctness."""
    cand=candidates(data); guesses=sc.suggested_rules(data); items=[]
    for c in data['columns']:
        r=rules.get(c,{'kind':'keep'}); kind=r['kind']
        if c in guesses and kind!=guesses[c]['kind']:
            items.append({'字段':c,'待核对':'字段类型','说明':'当前类型与本地字段名建议不同；若业务需要可保留。'})
        if kind not in ('id','keep'):
            pending=sorted(set(cand[c])-set(r.get('missing',[])))
            for code in pending:
                items.append({'字段':c,'待核对':'疑似缺失编码','说明':f'{code} 出现 {cand[c][code]} 次；需确认是否表示未填写。'})
            configured=set(r.get('missing',[]))
            if configured:
                observed={str(row.get(c)).strip() for row in data['rows'] if row.get(c) is not None}
                for code in sorted(configured-observed):
                    items.append({'字段':c,'待核对':'未出现的缺失编码','说明':f'{code} 不在当前资料中；核对是否输错，或是预留规则。'})
        name=field_name(c)
        if kind=='number' and name in ('年龄','age','满意度','satisfaction','评分','rating') and (r.get('min') is None or r.get('max') is None):
            items.append({'字段':c,'待核对':'业务范围未完整设置','说明':'请依据问卷量表、样本年龄或业务定义确认范围。未设范围的可解析数字仍可能参与统计。'})
        if kind=='number' and name in ('金额','amount','价格','price','订单金额','销售额'):
            items.append({'字段':c,'待核对':'金额口径','说明':'确认币种、单位、退款与税费口径；负数不自动删除。'})
    if base is None:base=sc.audit(data)
    if base['exact_duplicate_excess'] and not drop:
        items.append({'字段':'全表','待核对':'完全重复记录','说明':f"发现 {base['exact_duplicate_excess']} 条额外重复记录。默认保留，只有确认确属重复才删除。"})
    return items

def quick_options(data,rules,demo=False):
    """Suggestions only. Each option is explicit; never changes input rules."""
    out=[]; cand=candidates(data)
    def add(c,action,value,label):
        out.append({'field':c,'action':action,'value':value,'label':label})
    for c in data['columns']:
        r=rules.get(c,{'kind':'keep'}); kind=r['kind']; name=field_name(c)
        if kind not in ('id','keep'):
            for code,n in sorted(cand[c].items()):
                if code not in r.get('missing',[]):
                    add(c,'missing',code,f'{c}：将 {code}（出现 {n} 次）视为缺失｜确认其确实表示未填写')
            if r.get('missing'):
                observed={str(row.get(c)).strip() for row in data['rows'] if row.get(c) is not None}
                for code in sorted(set(r['missing'])-observed):
                    add(c,'remove_missing',code,f'{c}：移除未出现的编码 {code}｜仅确认是误填时选择')
        if kind=='number' and (r.get('min') is None or r.get('max') is None):
            ranges=[]
            if name in ('年龄','age'):
                ranges=[(0,120,'全龄样本的宽松参考'),(18,120,'仅限成人样本')]
            elif name in ('满意度','satisfaction','评分','rating'):
                ranges=[(1,5,'五分制'),(1,7,'七分制'),(0,10,'0–10 分制')]
            for lo,hi,why in ranges:
                if (r.get('min') is None or r.get('min')==lo) and (r.get('max') is None or r.get('max')==hi):
                    add(c,'range',[lo,hi],f'{c}：{lo}–{hi}｜{why}，仅在业务定义匹配时采用')
        if name in ('备注','comment','comments','note','notes','评论','访谈原文') and kind=='text':
            add(c,'keep',None,f'{c}：保留原样｜自由文本属于原始研究证据')
        if demo and c=='城市' and kind=='text' and '上海市' not in r.get('mapping',{}):
            add(c,'mapping',['上海市','上海'],'城市：上海市 → 上海｜仅内置模拟资料已知口径')
    return out

def apply_quick_options(data,rules,indices,demo=False):
    from copy import deepcopy
    options=quick_options(data,rules,demo); new=deepcopy(rules)
    if not indices or len(set(indices))!=len(indices) or any(type(i)!=int or i<0 or i>=len(options) for i in indices):raise ValueError('请先选择有效的待采纳建议。')
    selected=[options[i] for i in indices]
    for c in data['columns']:
        actions=[o['action'] for o in selected if o['field']==c]
        if actions.count('range')>1 or ('keep' in actions and len(actions)>1):
            raise ValueError(f'{c}：选择了互相冲突的建议，请只选一项范围或保留原样。')
    for o in selected:
        c,act,v=o['field'],o['action'],o['value'];r=new[c]
        if act=='missing':r['missing']=list(dict.fromkeys(r.get('missing',[])+[v]))
        elif act=='remove_missing':
            remaining=[x for x in r.get('missing',[]) if x!=v]
            if remaining:r['missing']=remaining
            else:r.pop('missing',None)
        elif act=='range':r.update(min=v[0],max=v[1])
        elif act=='mapping':r['mapping']={**r.get('mapping',{}),v[0]:v[1]}
        elif act=='keep':new[c]={'kind':'keep'}
    sc.validate_rules(data,new)
    return new
