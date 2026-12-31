import ast,io,json,unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from openpyxl import load_workbook
from modules import smart_clean as s,smart_plan as p,smart_advisor as a

def demo():
    node=next(x.value for x in ast.parse((Path(__file__).parent/'modules/smart_clean_ui.py').read_text(encoding='utf-8')).body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DEMO' for t in x.targets))
    return s.load('synthetic_dirty_demo.csv',ast.literal_eval(node.func.value).encode('utf-8-sig'))
class Tests(unittest.TestCase):
    def setUp(self):
        self.d=demo();self.rules=p.local_rules(self.d,True)
        self.r=s.execute(self.d,self.rules,True)
    def test_complete_plan(self):
        self.assertEqual(p.parse_editor(self.d,p.editor_rows(self.d,self.rules)),self.rules)
        self.assertEqual((self.r['changed'],self.r['deleted'],len(self.r['issues'])),(14,1,3))
        self.assertEqual(self.r['data']['source_rows'],[2,3,4,6,7])
        self.assertEqual(self.r['data']['rows'][0]['金额'],1200)
        self.assertEqual(self.r['data']['rows'][1]['金额'],-100)
        self.assertEqual(self.r['data']['rows'][0]['用户编号'],'001')
    def test_stats(self):
        age=s.validated_summary(self.r['data'],'年龄',self.rules['年龄'])
        self.assertEqual([age[k] for k in ('total','valid','missing','invalid_format','out_of_range')],[5,3,1,0,1])
        self.assertAlmostEqual(age['mean'],82/3)
        score=s.validated_summary(self.r['data'],'满意度',self.rules['满意度'])
        self.assertEqual(score['mean'],4)
        amount=s.validated_summary(self.r['data'],'金额',self.rules['金额'])
        self.assertEqual((amount['valid'],amount['invalid_format']),(4,1))
    def test_analysis_copy(self):
        out,masked=s.analysis_data(self.r)
        self.assertEqual({(x['row'],x['column']) for x in masked},{(3,'年龄'),(6,'金额'),(6,'满意度')})
        self.assertEqual(out['source_rows'],self.r['data']['source_rows'])
        self.assertEqual(self.r['data']['rows'][1]['年龄'],'200')
        self.assertIsNone(out['rows'][1]['年龄'])
    def test_real_conservative(self):
        rules=p.local_rules(self.d)
        self.assertNotIn('missing',rules['年龄']);self.assertNotIn('min',rules['满意度'])
        self.assertTrue(any('999' in x for x in p.warnings(self.d,rules)))
    def test_invalid_editor(self):
        rows=p.editor_rows(self.d,self.rules)
        rows[0]['处理方式']='数字'
        with self.assertRaises(ValueError):p.parse_editor(self.d,rows)
        rows=p.editor_rows(self.d,self.rules);rows[1]['分类映射（|分隔）']='a'
        with self.assertRaises(ValueError):p.parse_editor(self.d,rows)
        with self.assertRaises(ValueError):p.parse_editor(self.d,rows[:-1])
    def response(self):
        return {'fields':[{'field':c,'kind':('id' if c=='用户编号' else 'keep'),'missing':[],'min':None,'max':None,'reason':'待核对','risk':'未知'} for c in self.d['columns']],'analysis':['描述统计']}
    def test_ai_schema(self):
        r=self.response();p.validate_ai(self.d,r)
        r['fields'][0]['kind']='number'
        with self.assertRaises(ValueError):p.validate_ai(self.d,r)
        r=self.response();r['fields'][2].update(kind='number',missing=['unseen'])
        with self.assertRaises(ValueError):p.validate_ai(self.d,r)
        r=self.response();r['fields'][2].update(kind='number',missing=['999'],min=0,max=120)
        self.assertEqual(p.validate_ai(self.d,r)[0]['年龄']['missing'],['999'])
    def test_ai_io(self):
        ctx=json.dumps(a.plan_context(self.d),ensure_ascii=False)
        for x in ['SGD 50','上海','001','首次购买','synthetic_dirty_demo.csv']:self.assertNotIn(x,ctx)
        class Fake:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,*args):return json.dumps({'choices':[{'finish_reason':'stop','message':{'content':json.dumps(result)}}]}).encode()
        result=self.response()
        with patch('urllib.request.build_opener') as opener:
            with self.assertRaises(ValueError):a.propose('deepseek','deepseek-flash','fake',self.d,False)
            opener.assert_not_called()
            opener.return_value.open.return_value=Fake()
            rules,notes,analysis=a.propose('deepseek','deepseek-flash','sk-1234567890123',self.d,True)
            self.assertEqual(rules['用户编号']['kind'],'id')
            self.assertEqual(opener.return_value.open.call_count,1)
    def test_verification_tampering(self):
        for mutate in [lambda r:r['log'][0].update(after='wrong'),lambda r:r['data']['rows'][0].update(用户编号='9'),lambda r:r['data']['source_rows'].reverse()]:
            r=deepcopy(self.r);mutate(r)
            with self.assertRaises(RuntimeError):s.verify_result(self.d,r,True)
    def test_excel_contract(self):
        w=load_workbook(io.BytesIO(s.export(self.r)))
        self.assertEqual(len(w.sheetnames),9)
        for sh in w:
            self.assertEqual(sh.freeze_panes,'A2')
            self.assertTrue(sh.auto_filter.ref)
            self.assertEqual(sh['A1'].fill.fgColor.rgb[-6:],'17646B')
        self.assertEqual(w['清洗数据']['B2'].value,'001')
        sh=w['初步统计']
        self.assertTrue(any(c.number_format=='0.0%' for c in sh['D']))
        b=s.data_workbook(s.analysis_data(self.r)[0])
        ws=load_workbook(io.BytesIO(b)).active
        self.assertIsNone(ws['C3'].value);self.assertEqual(ws['A2'].value,'001')
if __name__=='__main__':unittest.main()
