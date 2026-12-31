import io,json,unittest
from unittest.mock import patch
from openpyxl import Workbook,load_workbook
from modules import smart_clean as s
from modules import smart_advisor as a

def load(txt):return s.load('demo.csv',txt.encode('utf-8'))
class Tests(unittest.TestCase):
    def setUp(self):
        self.d=load('id,年龄,金额,城市\n001,999,"1,200", 上海 \n002,200,-100,上海市\n002,200,-100,上海市\n003,30,SGD 50,北京\n')
        self.rules={'id':{'kind':'id'},'年龄':{'kind':'number','missing':['999'],'min':0,'max':120},'金额':{'kind':'number'},'城市':{'kind':'text','mapping':{'上海市':'上海'}}}
    def test_plan_and_balance(self):
        r=s.execute(self.d,self.rules,True)
        self.assertEqual((r['changed'],r['deleted'],len(r['issues'])),(6,1,2))
        self.assertEqual(r['data']['rows'][0],{'id':'001','年龄':None,'金额':1200,'城市':'上海'})
        self.assertEqual(r['data']['rows'][1]['年龄'],'200')
        self.assertEqual(r['data']['rows'][1]['金额'],-100)
        self.assertEqual(r['data']['rows'][2]['金额'],'SGD 50')
        self.assertEqual(self.d['rows'][0]['年龄'],'999')
        self.assertEqual(r['data']['source_rows'],[2,3,5])
        self.assertEqual(r['after']['rows']+r['deleted'],r['before']['rows'])
    def test_no_implicit_changes(self):
        r=s.execute(self.d,{})
        self.assertEqual(r['data'],self.d)
        self.assertEqual(r['changed'],0)
        self.assertEqual(r['deleted'],0)
    def test_invalid_rules(self):
        with self.assertRaises(ValueError):s.execute(self.d,{'id':{'kind':'id','missing':['001']}})
        with self.assertRaises(ValueError):s.execute(self.d,{'年龄':{'kind':'number','min':10,'max':2}})
    def test_excel_export(self):
        r=s.execute(self.d,self.rules,True)
        w=load_workbook(io.BytesIO(s.export(r)))
        self.assertEqual(w.sheetnames,['清洗说明','清洗数据','清洗前审计','清洗后审计','修改记录','待人工核对','初步统计','规则总览','复核结果'])
        self.assertEqual(w['清洗数据']['B2'].value,'001')
        self.assertEqual(w['清洗数据'].max_row,4)
        w2=load_workbook(io.BytesIO(s.data_workbook(r['data'])))
        self.assertEqual(w2.active['A2'].value,'001')
        self.assertEqual(w2.active['C2'].value,1200)
    def test_formula_injection(self):
        d=load('id,comment\n001,=1+1\n002,@SUM(1)\n')
        for b in (s.data_workbook(d),s.export(s.execute(d,{}))):
            w=load_workbook(io.BytesIO(b)); ws=w['清洗数据'] if '清洗数据' in w.sheetnames else w.active
            self.assertEqual(ws.cell(2,3 if '清洗数据' in w.sheetnames else 2).data_type,'s')
    def test_multisheet_and_formulas(self):
        w=Workbook();w.active.title='说明';w.active.append(['first']);w.active.append(['x'])
        sh=w.create_sheet('orders');sh.append(['id','value']);sh.append(['001',5]);sh.append([None,None]);sh.append(['002',7])
        b=io.BytesIO();w.save(b)
        self.assertEqual(s.sheets('d.xlsx',b.getvalue()),['说明','orders'])
        self.assertEqual(s.load('d.xlsx',b.getvalue(),'orders')['source_rows'],[2,4])
        sh['B2']='=1+2';b=io.BytesIO();w.save(b)
        with self.assertRaises(ValueError):s.load('d.xlsx',b.getvalue(),'orders')
    def test_csv_locations(self):
        d=load('id,notes\n1,"first\nsecond"\n\n2,ok\n')
        self.assertEqual(d['source_rows'],[2,4])
    def test_join_cardinality(self):
        right=load('id,segment\n001,A\n002,B\n004,C\n')
        joined=s.left_join(self.d,right,'id','id')
        self.assertEqual(joined['join_summary'],{'left_rows':4,'matched':3,'unmatched_right_keys':1})
        self.assertEqual(joined['rows'][0]['右表_segment'],'A')
        self.assertIsNone(joined['rows'][3]['右表_segment'])
        with self.assertRaises(ValueError):s.left_join(self.d,load('id,segment\n001,A\n001,B\n'),'id','id')
        with self.assertRaises(ValueError):s.left_join(self.d,load('id,segment\n,A\n'),'id','id')
    def test_advisor_privacy_consent(self):
        ctx=a.context(s.audit(self.d,self.rules))
        dump=json.dumps(ctx,ensure_ascii=False)
        self.assertNotIn('SGD 50',dump);self.assertNotIn('上海市',dump);self.assertNotIn('examples',ctx)
        with patch('urllib.request.build_opener') as opener:
            with self.assertRaises(ValueError):a.advise('deepseek','deepseek-flash','fake',s.audit(self.d),False)
            opener.assert_not_called()
        result={'advice':[{'field':'年龄','problem':'范围需确认','recommendation':'确认后处理','risk':'不要直接删除'}],'analysis':['描述统计']}
        class Fake:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,*args):return json.dumps({'choices':[{'finish_reason':'stop','message':{'content':json.dumps(result)}}]}).encode()
        with patch('urllib.request.build_opener') as opener:
            opener.return_value.open.return_value=Fake()
            self.assertEqual(a.advise('deepseek','deepseek-flash','sk-1234567890123',s.audit(self.d),True),result)
            req=opener.return_value.open.call_args.args[0]
            self.assertNotIn('SGD 50',req.data.decode())
    def test_statistics(self):
        d=load('id,n\n1,10\n2,20\n3,bad\n4,\n')
        self.assertEqual(s.summary(d,'n','number'),{'valid':2,'missing':1,'invalid':1,'mean':15,'median':15.0,'min':10,'max':20})
    def test_large_sample(self):
        d=load('id,n\n'+''.join(f'{i},{i%100}\n' for i in range(10000)))
        r=s.execute(d,{'n':{'kind':'number'}})
        self.assertEqual(r['changed'],10000);self.assertEqual(r['after']['rows'],10000)
        self.assertEqual(s.summary(r['data'],'n','number')['mean'],49.5)
if __name__=='__main__':unittest.main()
