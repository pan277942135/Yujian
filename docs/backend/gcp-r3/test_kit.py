import unittest, preflight as p, routes
from pathlib import Path
class Kit(unittest.TestCase):
    def test_old(self):
        self.assertNotIn("billing",p.check(lambda *a:p.OLD,p.OLD))
    def test_unavailable(self):
        self.assertEqual(p.check(lambda *a:None)["summary"],"REVIEW")
    def test_metadata(self):
        def fake(*args):
            if "list" in args and "storage" in args: return "private_name"
            return "True"
        r=p.check(fake,"candidate")
        self.assertEqual(r["summary"],"BASIC_METADATA_ONLY")
        self.assertNotIn("private_name",str(r))
        self.assertEqual(p.check(fake)["summary"],"REVIEW")
    def test_contract(self):
        doc={"paths":{}}
        for line in Path(__file__).with_name("routes.txt").read_text().splitlines():
            verb,path=line.split()
            doc["paths"].setdefault(path.replace("{catch_id}","{id}"),{})[verb.lower()]={}
        self.assertEqual(routes.missing(doc),[])
        del doc["paths"]["/api/v1/me/profile"]["patch"]
        self.assertEqual(routes.missing(doc),["PATCH /api/v1/me/profile"])
