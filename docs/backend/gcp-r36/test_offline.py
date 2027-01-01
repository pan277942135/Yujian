import unittest,tempfile,subprocess,sys,json,os,csv
import contextlib,io
from unittest.mock import patch
from pathlib import Path
import audit,join
class Cases(unittest.TestCase):
    def test_baseline(self):
        audit.verify(); self.assertEqual(len(audit.checkbase()),6)
    def test_sql_guards(self):
        for k in audit.SQL:
            q=audit.sql_payload(k,'yujian_r3')
            self.assertIn("transaction_read_only",q)
            self.assertTrue(q.startswith('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;'))
            self.assertTrue(q.endswith('ROLLBACK;\n'))
            self.assertNotRegex(q.upper(),r'\b(INSERT|UPDATE|DELETE|GRANT|REVOKE|COPY|CREATE|DROP|TRUNCATE|CALL|ALTER|EXECUTE|MERGE)\b')
    def test_paging(self):
        def get(url,**p):
            return {'items':[1],'nextPageToken':'X'} if not p else {'items':[2]}
        self.assertEqual(audit.listing(get,'u','items',2),[1,2])
        with self.assertRaises(OverflowError):audit.listing(get,'u','items',1)
    def test_identity(self):
        with self.assertRaises(ValueError):audit.identity(lambda *a,**kw:{'name':'projects/wrong'},audit.CFG['new'])
    def test_link(self):
        key='fish-assets/fish-knowledge/carp/ECO/v9.webp'
        salt=b'x'
        d=audit.objects(lambda *a,**kw:{'items':[dict(name=key,size='19',generation='9')]},'b',1,salt)
        r=audit.canonicalize(dict(role='ECO',species='carp',ref='c1',object_ref='/api/v1/fish/knowledge-media/carp/ECO/v9.webp'),salt,'b')
        self.assertNotIn(key,json.dumps([d,r]))
        self.assertEqual(audit.reconcile([r],d['objects'])[0]['lookup'],'LISTED')
        self.assertEqual(audit.reconcile([r],{})[0]['lookup'],'UNVERIFIED')
    def test_old(self):
        self.assertIsNone(audit.normalize('/api/v1/fish/knowledge-media/x/ECO/v5.webp','y','c8'))
        self.assertNotIn('artifact_ref_id',audit.canonicalize({'artifact_ref':'https://example.invalid'},b'x','b'))
    def test_no_connection(self):
        with patch('audit.subprocess.run') as fn:
            with self.assertRaises(ValueError):audit.query('x / y','catalog',audit.CFG['new'],b'a')
            fn.assert_not_called()
    def test_sheets(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            join.produce(dict(utc='now',status={},results={}),out)
            with (out/'roles.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),180)
            self.assertTrue(all(r['old_result']=='UNKNOWN' and r['decision']=='HOLD' for r in rows))
            self.assertTrue(join.safe(' =bad').startswith("'"))
    def test_blocked(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'HOME':tmp,'R36_OLD_SERVICE':'','R36_NEW_SERVICE':''}),patch.object(sys,'argv',['audit.py','--cloud','--db']),patch('audit.subprocess.run',side_effect=FileNotFoundError):
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(audit.run(),3)
            f=next(Path(tmp).rglob('inventory.json'));self.assertEqual(f.stat().st_mode & 0o777,0o600)
            self.assertEqual(json.loads(f.read_text())['status']['new.db'],'NO_EXISTING_READ_SERVICE')
    def test_prior(self):
        import prior
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'manifest.json').write_text(json.dumps({'fish-assets/private.webp':[7,888,'abc']}))
            (root/'inventory.json').write_text(json.dumps({'fish-assets':dict(source=4,referenced=1,orphan=3,missing=0)}))
            s=prior.summary(root)
            self.assertNotIn('private.webp',json.dumps(s))
            self.assertEqual(s['mismatch'],[])
            self.assertEqual(s['bytes']['fish-assets'],888)
    def test_both_dbs(self):
        for config in audit.CFG.values():
            self.assertIn(config['database'],audit.sql_payload('catalog',config['database']))
        with self.assertRaises(ValueError):audit.sql_payload('catalog','other')
    def test_ambiguous(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            join.produce(dict(utc='now',status={},results={'old.active':[dict(species='grass_carp',role='ECO',candidates=2)]}),out)
            self.assertIn('BINDING_REVIEW',(out/'roles.csv').read_text())
    def test_sheet_no_match(self):
        out=audit.reconcile([dict(ref='c1')],{})
        self.assertEqual(out[0]['lookup'],'UNRESOLVED')
if __name__=='__main__':unittest.main()
