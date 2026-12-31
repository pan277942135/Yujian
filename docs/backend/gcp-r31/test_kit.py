import csv,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
class Kit(unittest.TestCase):
    def setUp(self):
        stub=SimpleNamespace(Session=object)
        with patch.dict(sys.modules,{"requests":stub}):
            import mobile_probe
            self.m=mobile_probe
        self.cfg=dict(project="project-9ed80efd-dc7c-4960-b6b",service="yujian-r31-mobile",public_verified=True,
                      url="https://yujian-r31-mobile-example.run.app")
    def test_target(self):
        self.assertEqual(self.m.origin(self.cfg),self.cfg["url"])
        for url in ("http://yujian-r31-mobile-x.run.app","https://81.71.1.11",
                    "https://yujian-r3-test-x.run.app","https://yujian-r31-mobile-x.run.app/foo"):
            self.assertRaises(ValueError,self.m.origin,dict(self.cfg,url=url))
        self.assertRaises(ValueError,self.m.origin,dict(self.cfg,public_verified=False))
    def test_guest(self):
        c=Mock()
        responses=[Mock(status_code=i) for i in (200,401,401,401,404,404,404,200)]
        responses[-1].json.return_value=[{"id":"test"}]
        c.get.side_effect=responses
        self.m.check(c)
        c.get.side_effect=[Mock(status_code=200),Mock(status_code=200)]
        self.assertRaises(RuntimeError,self.m.check,c)
    def test_routes(self):
        with Path(__file__).with_name("routes.csv").open() as f:
            r=list(csv.DictReader(f))
        self.assertEqual(len({(x["方法"],x["路径"]) for x in r}),31)
        self.assertEqual(sum(x["R31_policy"]=="DENY" for x in r),2)
        for x in r:
            if x["路径"].startswith(("/api/v1/me","/api/v1/catches")):
                self.assertIn(x["R31_policy"],("USER_BEARER","DISABLED"))
    def test_matrix(self):
        with Path(__file__).with_name("acceptance.csv").open() as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len({r["ID"] for r in rows}),33)
        self.assertTrue(all(r["结果"]=="NOT_RUN" for r in rows))
