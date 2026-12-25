import copy
import unittest
import test_exports as fixtures
from build_workbook import load_capture,build
from capture_scope import planned_queries,source_paths
from checkpoint import authorize
from research_project import root_queries
from openpyxl import load_workbook

class ScopedStudy(unittest.TestCase):
    def setUp(self):
        fixtures.Exports.setUp(self)
        self.data['capture_mode']='scoped_stepwise'
        self.data['scope']=dict(user_request='用户明确要求两个根词两层及一个二级词继续查询',roots=self.data['roots'][:],max_queries=10,third_level_queries=['结果'])
        self.data['queries'].append(fixtures.query('结果',2,['末级']))
        self.write()
    def tearDown(self):fixtures.Exports.tearDown(self)
    def write(self):fixtures.Exports.write(self)
    def test_third_layer_preserves_both_source_paths(self):
        self.assertEqual(build(self.path,self.base/'scope.xlsx'),(8,4,0))
        wb=load_workbook(self.base/'scope.xlsx')
        third=[row for row in wb['关键词表'].iter_rows(min_row=2,values_only=True) if row[1]==3]
        self.assertEqual(len(third),2)
        self.assertEqual(third[0][14],'甲 → 共同教程 → 结果 → 末级')
        self.assertEqual(third[0][12],'结果')
    def test_selected_third_query_missing_is_incomplete(self):
        self.data['queries'].pop();self.write();load_capture(self.path)
        self.assertFalse(root_queries(self.data,'甲')[1])
        self.assertEqual(planned_queries(self.data)['结果'],2)
    def test_unselected_second_terms_do_not_expand(self):
        plan=planned_queries(self.data)
        self.assertNotIn('=1+1',plan)
        self.assertNotIn('末级',plan)
        self.assertEqual(len(plan),4)
    def test_scope_requires_user_request_and_limit(self):
        for key,value in [('user_request',''),('max_queries',3)]:
            altered=copy.deepcopy(self.data);altered['scope'][key]=value
            import json
            self.path.write_text(json.dumps(altered),encoding='utf-8')
            with self.assertRaises(ValueError):load_capture(self.path)
    def test_only_one_observed_third_branch(self):
        self.data['scope']['third_level_queries']=['结果','=1+1'];self.write()
        with self.assertRaises(ValueError):load_capture(self.path)
        self.data['scope']['third_level_queries']=['编造二级词'];self.write()
        with self.assertRaises(ValueError):load_capture(self.path)
    def test_no_queries_after_failure(self):
        self.data['queries'][2].update(status='error',suggestions=[],note='Synthetic unknown effect',captured_at='2026-11-21T12:00:04Z')
        self.data['queries'][3]['captured_at']='2026-11-21T12:00:05Z';self.write()
        with self.assertRaises(ValueError):load_capture(self.path)
    def test_authorize_is_offline_and_preserves_data(self):
        original=copy.deepcopy(self.data)
        new=authorize(self.data,'明确授权',12,'结果')
        self.assertEqual(self.data,original)
        self.assertEqual(new['scope']['max_queries'],12)
    def test_report_provenance_includes_third_layer(self):
        paths=source_paths(self.data,'甲')
        self.assertEqual([p['depth'] for p in paths],[1,2,2,3])
        self.assertEqual(paths[-1]['positions'],[1,2,1])

if __name__=='__main__':unittest.main()
