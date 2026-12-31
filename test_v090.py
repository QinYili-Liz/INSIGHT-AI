import io,json,unittest,tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
from openpyxl import Workbook,load_workbook
from modules import retail_engine as e,retail_reports as r,research_studio_report as sr
from modules.research_studio_core import validate_inputs
def row(i,qty,p,c,day=1,stock='S',desc='gift',country='UK'):
    return (i,stock,desc,qty,datetime(2011,1,day),p,c,country)
ROWS=[row('1',2,1.2345,'A'),row('1',2,1.2345,'A'),row('2',1,5,'A',3),row('3',1,3,'B'),row('4',1,4,None),row('C5',-1,5,'A'),row('6',-1,8,'B'),row('7',1,0,'B')]
class Tests(unittest.TestCase):
    def setUp(self):self.a=e.analyze_rows(ROWS)
    def test_exact(self):
        self.assertEqual(self.a['summary']['positive_gbp'],14.469)
        self.assertEqual(self.a['audit']['raw_positive_gbp'],16.938)
        self.assertEqual(self.a['audit']['duplicate_positive_gbp'],2.469)
    def test_audit(self):
        a=self.a['audit'];self.assertEqual(a['raw_rows'],8);self.assertEqual(a['positive_rows'],4);self.assertEqual(a['cancel_negative_gbp'],-5);self.assertEqual(a['other_negative_qty_rows'],1);self.assertEqual(a['nonpositive_price_rows'],1);self.assertEqual(a['missing']['CustomerID'],1)
    def test_customer(self):
        s=self.a['summary'];self.assertEqual((s['orders'],s['identified_customers'],s['repeat_customers'],s['repeat_pct']),(4,2,1,50))
    def test_reconcile(self):self.assertTrue(all(self.a['checks'].values()))
    def test_conflict(self):
        a=e.analyze_rows([row('1',1,2,'a'),row('1',1,2,'b'),row('2',1,2,'a')])
        self.assertEqual(a['audit']['customer_conflict_orders'],1);self.assertEqual(a['summary']['identified_customers'],1);self.assertEqual(a['summary']['repeat_customers'],0)
    def test_missing_no_divide(self):
        a=e.analyze_rows([row('1',1,2,None)])
        self.assertIsNone(a['summary']['repeat_pct']);self.assertEqual(a['segments'],[])
    def test_cutoff(self):
        a=e.analyze_rows([row('1',1,2,'a'),('2','S','gift',1,datetime(2011,2,1),2,'a','UK'),('3','S','gift',1,datetime(2011,2,28),1,'b','UK')])
        self.assertEqual(a['cohorts'][0]['next_month_pct'],100);self.assertEqual(len(a['cohorts']),1)
    def test_workbook(self):
        w=Workbook();w.active.append(e.HEADERS)
        for x in ROWS:w.active.append(x)
        b=io.BytesIO();w.save(b);bb=b.getvalue()
        a=e.analyze_workbook(bb,'Online Retail.xlsx')
        self.assertEqual(a['summary'],self.a['summary']);self.assertNotIn('doi',a['source'])
    def test_summary(self):
        self.assertNotIn('description',e.ai_summary(self.a))
        # Template must fit the actual current contract.
        a=json.loads(Path(__file__).parent.joinpath('modules/retail_case.json').read_text(encoding='utf8'))
        self.assertLess(len(e.ai_summary(a)),20000)
        validate_inputs(dict(research_mode='quantitative_analysis',research_topic='Retail',brand_name='Unknown',market_scope='UK',research_objective='Growth',target_population='Observed',product_context='',research_materials=e.ai_summary(a)))
    def test_export_safety(self):
        a=e.analyze_rows([row('1',1,2,'a',desc='=1+1'),row('2',1,2,'b',stock='T',desc='<script>')])
        w=load_workbook(io.BytesIO(r.make_xlsx(a)));cells=[c for sh in w for rr in sh for c in rr if c.value=='=1+1'];self.assertTrue(cells);self.assertTrue(all(c.data_type=='s' for c in cells))
        self.assertNotIn('<script>',r.make_html(a));self.assertIn('&lt;script&gt;',r.make_html(a))
    def test_store(self):
        with tempfile.TemporaryDirectory() as d,patch.object(r,'STORE',Path(d)):
            k=r.save_report(self.a);self.assertEqual(r.load_report(k),self.a);self.assertEqual(k,r.save_report(self.a));self.assertEqual(len(r.list_reports()),1)
    def test_actual_case(self):
        a=json.loads(Path(__file__).parent.joinpath('modules/retail_case.json').read_text(encoding='utf8'))
        self.assertEqual(a['audit']['raw_rows'],541909);self.assertEqual(a['summary']['orders'],19960);self.assertEqual(a['summary']['positive_gbp'],10642110.804);self.assertEqual(a['summary']['identified_customers'],4338);self.assertEqual(a['summary']['repeat_customers'],2845);self.assertTrue(all(a['checks'].values()))
        self.assertEqual(len(load_workbook(io.BytesIO(r.make_xlsx(a))).worksheets),10)
    def test_counterevidence_label(self):
        self.assertEqual(sr.SECTIONS['counterevidence'],'反例检查记录')
if __name__=="__main__":unittest.main(verbosity=2)
