import unittest
from copy import deepcopy
from test_v131 import demo
from modules import smart_plan as p,smart_clean as s

class Tests(unittest.TestCase):
    def setUp(self):
        self.d=demo()
        self.rules=p.local_rules(self.d)
        self.rules['备注']={'kind':'text'}
    def picks(self,opts):
        return [i for i,o in enumerate(opts) if o['action'] in ('missing','mapping','keep') or o['action']=='range' and o['value'] in ([0,120],[1,5])]
    def test_selected_demo_reaches_verified_baseline(self):
        before=deepcopy(self.rules)
        opts=p.quick_options(self.d,self.rules,True)
        r=p.apply_quick_options(self.d,self.rules,self.picks(opts),True)
        self.assertEqual(self.rules,before)
        self.assertEqual(r,p.DEMO_RULES)
        result=s.execute(self.d,r,True)
        self.assertEqual((result['before']['rows'],result['after']['rows'],result['changed'],len(result['issues'])),(6,5,14,3))
    def test_real_no_mapping_or_implicit_bounds(self):
        opts=p.quick_options(self.d,self.rules)
        self.assertFalse(any(o['action']=='mapping' for o in opts))
        self.assertNotIn('min',self.rules['年龄'])
        self.assertNotIn('missing',self.rules['年龄'])
        with self.assertRaises(ValueError):p.apply_quick_options(self.d,self.rules,[])
    def test_individual_approval_preserves_manual_edits(self):
        self.rules['金额']['min']=-200
        opts=p.quick_options(self.d,self.rules)
        i=next(i for i,o in enumerate(opts) if o['field']=='年龄' and o['action']=='missing')
        r=p.apply_quick_options(self.d,self.rules,[i])
        self.assertEqual(r['年龄']['missing'],['999'])
        self.assertEqual(r['金额']['min'],-200)
        self.assertNotIn('missing',r['满意度'])
    def test_conflict_rejected(self):
        opts=p.quick_options(self.d,self.rules)
        choices=[i for i,o in enumerate(opts) if o['field']=='满意度' and o['action']=='range']
        with self.assertRaises(ValueError):p.apply_quick_options(self.d,self.rules,choices)
        with self.assertRaises(ValueError):p.apply_quick_options(self.d,self.rules,[999])
        with self.assertRaises(ValueError):p.apply_quick_options(self.d,self.rules,[0,0])
    def test_typo_detected_and_explicit_removal(self):
        self.rules['年龄']['missing']=['99']
        review=p.review_items(self.d,self.rules)
        self.assertTrue(any(x['待核对']=='未出现的缺失编码' and '99' in x['说明'] for x in review))
        opts=p.quick_options(self.d,self.rules)
        i=[i for i,o in enumerate(opts) if o['field']=='年龄' and o['action'] in ('missing','remove_missing')]
        r=p.apply_quick_options(self.d,self.rules,i)
        self.assertEqual(r['年龄']['missing'],['999'])
    def test_checklist_demonstrates_scope(self):
        initial=p.review_items(self.d,self.rules)
        self.assertTrue(any(i['待核对']=='疑似缺失编码' for i in initial))
        self.assertTrue(any(i['待核对']=='业务范围未完整设置' for i in initial))
        self.assertTrue(any(i['待核对']=='完全重复记录' for i in initial))
        final=p.review_items(self.d,p.DEMO_RULES,True)
        self.assertEqual([x['待核对'] for x in final],['金额口径'])
    def test_never_override_existing_bound_or_protected_id(self):
        self.rules['年龄']['min']=21
        opts=p.quick_options(self.d,self.rules)
        self.assertFalse(any(o['field']=='年龄' and o['action']=='range' for o in opts))
        self.assertFalse(any(o['field']=='用户编号' for o in opts))
    def test_candidate_counts_case_sensitive(self):
        d=s.load('d.csv',b'id,n\n001,NA\n002,na\n003,NA\n')
        rules={'id':{'kind':'id'},'n':{'kind':'text'}}
        opts=p.quick_options(d,rules)
        self.assertEqual({o['value'] for o in opts},{'NA','na'})
        self.assertTrue(any('出现 2 次' in o['label'] for o in opts))
        i=next(i for i,o in enumerate(opts) if o['value']=='NA')
        r=p.apply_quick_options(d,rules,[i])
        self.assertEqual(r['n']['missing'],['NA'])
if __name__=='__main__':unittest.main()
