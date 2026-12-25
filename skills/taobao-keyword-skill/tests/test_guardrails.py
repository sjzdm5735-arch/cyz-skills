import copy
import unittest
import test_exports as fixtures
query=fixtures.query
from build_workbook import load_capture,build
from checkpoint import initialize,record,plan,write_checked
from research_project import root_queries

class Guardrails(unittest.TestCase):
    def setUp(self):fixtures.Exports.setUp(self)
    def tearDown(self):fixtures.Exports.tearDown(self)
    def write(self):fixtures.Exports.write(self)
    def test_single_mode_rejects_batch(self):
        self.data['capture_mode']='single_query';self.write()
        with self.assertRaises(ValueError):load_capture(self.path)
    def test_manual_mode_rejects_agent_input(self):
        self.data['queries'][0]['input_operator']='agent';self.write()
        with self.assertRaises(ValueError):load_capture(self.path)
    def test_uncertain_risk_cannot_be_ok(self):
        self.data['queries'][0]['risk_check']='unknown';self.write()
        with self.assertRaises(ValueError):load_capture(self.path)
    def test_single_layer_does_not_claim_two_layers(self):
        self.data.update(roots=['甲'],queries=[query('甲',0,['共同教程'])],expansion_depth=1,capture_mode='single_query')
        self.data['queries'][0]['input_operator']='agent';self.write()
        self.assertEqual(build(self.path,self.base/'single.xlsx'),(1,1,0))
        self.assertTrue(root_queries(self.data,'甲')[1])
        with self.assertRaises(ValueError):plan(self.data)
    def test_offline_plan_only_adds_pending_and_preserves_source(self):
        original=copy.deepcopy(self.data);result=plan(self.data)
        self.assertEqual(self.data,original)
        self.assertEqual(len(result['queries']),3)
        result['queries']=result['queries'][:2]
        planned=plan(result)
        self.assertEqual(planned['queries'][-1]['status'],'pending')
        self.assertEqual(planned['queries'][-1]['suggestions'],[])
    def test_risk_event_stops_further_recording(self):
        data=initialize('甲');data['queries'].append(dict(query='乙',depth=0,status='pending',suggestions=[]));data['roots'].append('乙')
        blocked=dict(query='甲',depth=0,status='blocked',note='synthetic captcha',captured_at='2026-11-21T12:00:00Z',suggestions=[])
        stopped=record(data,blocked)
        self.assertEqual(len(stopped['risk_events']),1)
        with self.assertRaises(ValueError):record(stopped,query('乙',0,[]))
    def test_record_does_not_overwrite_previous_attempt(self):
        with self.assertRaises(ValueError):record(self.data,query('甲',0,['新结果']))
    def test_checkpoint_refuses_existing_destination(self):
        with self.assertRaises(FileExistsError):write_checked(self.data,self.path)

if __name__=='__main__':unittest.main()
