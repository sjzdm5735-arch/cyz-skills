"""Synthetic fixtures test software invariants, never platform behavior."""
import base64
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_workbook import load_capture, build, pending_queries
from research_project import append, root_queries, render
from openpyxl import load_workbook

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jT1kAAAAASUVORK5CYII=')

def query(term,depth,terms):
    return dict(query=term,depth=depth,status='ok' if terms else 'empty',input_operator='human',risk_check='clear',observed_input=term,page_url_before='https://www.taobao.com/',page_url='https://www.taobao.com/',captured_at='2026-11-21T12:00:03Z',screenshots=['evidence/synthetic.png'],suggestions=[dict(term=t,rank=i+1) for i,t in enumerate(terms)],empty_confirmation='Synthetic fixture: no live browser',stability_samples=[dict(observed_input=term,terms=terms,captured_at=f'2026-11-21T12:00:0{i}Z') for i in [1,3]])

class Exports(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.base=Path(self.temp.name)
        (self.base/'evidence').mkdir();(self.base/'evidence'/'synthetic.png').write_bytes(PNG)
        self.path=self.base/'capture.json'
        self.data=dict(platform='taobao',capture_mode='manual_observation',expansion_depth=2,data_kind='synthetic',industry='general',conversion_goal='识别关键词意图并规划内容与商品信息核查',roots=['甲','乙'],queries=[query('甲',0,['共同教程']),query('乙',0,['共同教程']),query('共同教程',1,['=1+1','结果'])])
        self.write()
    def tearDown(self):self.temp.cleanup()
    def write(self):self.path.write_text(json.dumps(self.data,ensure_ascii=False),encoding='utf-8')
    def test_shared_branch_preserves_paths_and_unique_words(self):
        out=self.base/'words.xlsx'
        self.assertEqual(build(self.path,out),(6,3,0))
        wb=load_workbook(out)
        self.assertEqual(len(wb.sheetnames),6)
        self.assertEqual(wb['关键词表'].max_row,7)
        self.assertEqual(wb['去重词库'].max_row,4)
        self.assertEqual(wb['关键词表']['D3'].value,"'=1+1")
        self.assertEqual(wb['关键词表']['K3'].hyperlink.target,'evidence/synthetic.png')
        with self.assertRaises(FileExistsError):build(self.path,out)
    def test_unqueried_child_is_pending(self):
        self.data['queries'].pop();self.write()
        _,roots,mapping=load_capture(self.path)
        self.assertEqual(pending_queries(roots,mapping),[('共同教程','pending','尚未检索')])
        qs,complete=root_queries(self.data,'甲')
        self.assertFalse(complete);self.assertEqual(qs[-1]['status'],'pending')
        append(self.base/'research',self.path)
    def test_reject_missing_evidence_and_escape(self):
        for name in ['missing.png','../outside.png']:
            self.data['queries'][0]['screenshots']=[name];self.write()
            with self.assertRaises(ValueError):load_capture(self.path)
    def test_reject_stale_list_and_changed_url(self):
        self.data['queries'][0]['stability_samples'][-1]['terms']=['旧列表'];self.write()
        with self.assertRaises(ValueError):load_capture(self.path)
        self.data['queries'][0]=query('甲',0,['共同教程'])
        self.data['queries'][0]['page_url']='https://www.taobao.com/search?q=x';self.write()
        with self.assertRaises(ValueError):load_capture(self.path)
    def test_reject_duplicate_rank_query_and_orphan(self):
        for edit in ['rank','duplicate','orphan']:
            altered=copy.deepcopy(self.data)
            if edit=='rank':altered['queries'][2]['suggestions'][1]['rank']=1
            if edit=='duplicate':altered['queries'].append(copy.deepcopy(altered['queries'][0]))
            if edit=='orphan':altered['queries'].append(dict(query='孤立',depth=1,status='pending',suggestions=[]))
            self.path.write_text(json.dumps(altered),encoding='utf-8')
            with self.assertRaises(ValueError):load_capture(self.path)
    def test_idempotent_append_and_incomplete_keeps_complete(self):
        project=self.base/'research'
        append(project,self.path);append(project,self.path)
        state=json.loads((project/'research-project.json').read_text(encoding='utf-8'))
        self.assertEqual(len(state['batches']),1)
        first=state['batches'][0]['id']
        self.data['queries'][2]=dict(query='共同教程',depth=1,status='blocked',note='Synthetic block',captured_at='2026-11-21T12:01:00Z',screenshots=[],suggestions=[])
        self.write();append(project,self.path)
        state=json.loads((project/'research-project.json').read_text(encoding='utf-8'))
        self.assertEqual(len(state['batches']),2)
        page=render(state)
        payload=json.loads(page.split('<script id="projectData" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(payload['roots']['甲']['batch'],first)
        self.assertTrue(payload['roots']['甲']['complete'])
        self.assertFalse(payload['batches'][-1]['roots']['甲']['complete'])
    def test_reject_mixed_real_and_synthetic(self):
        project=self.base/'research';append(project,self.path)
        self.data['data_kind']='real';self.write()
        with self.assertRaises(ValueError):append(project,self.path)
    def test_reject_unrelated_analysis(self):
        project=self.base/'research';append(project,self.path)
        state=json.loads((project/'research-project.json').read_text(encoding='utf-8'))
        card=dict(title='test',finding='test',action='test',verification='test',source_terms=['不在本批次'])
        (project/'agent-analysis.json').write_text(json.dumps({state['batches'][0]['id']:{'甲':[card]}}),encoding='utf-8')
        original=(project/'淘宝关键词研究.html').read_bytes()
        with self.assertRaises(ValueError):append(project,self.path)
        self.assertEqual(original,(project/'淘宝关键词研究.html').read_bytes())
    def test_cross_root_query_reused_at_second_depth(self):
        self.data['queries'][0]=query('甲',0,['乙'])
        self.data['queries'][2]=query('共同教程',1,[])
        qs,complete=root_queries(self.data,'甲')
        self.assertTrue(complete);self.assertEqual(qs[1]['query'],'乙');self.assertEqual(qs[1]['depth'],1)
    def test_reject_clobbering_custom_report(self):
        project=self.base/'research';project.mkdir()
        target=project/'淘宝关键词研究.html';target.write_text('custom',encoding='utf-8')
        with self.assertRaises(FileExistsError):append(project,self.path)
        self.assertEqual(target.read_text(encoding='utf-8'),'custom')

if __name__=='__main__':unittest.main()
