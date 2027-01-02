import json
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
import kit
import probe


class KitTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sid = "black_carp"
        self.url = "/api/v1/fish/knowledge-media/black_carp/eco/v3.webp"
        self.s = dict(id=self.sid)
        self.asset = dict(asset_role="ECO", image_url=self.url, version=3, version_id=27,
                          asset_status="ACTIVE", publication_source="VERSIONED_ASSET", card_id=38)
        self.card = dict(card_type="ECO", image_url=self.url, asset_version_id=27,
                         status="ACTIVE", species_id=self.sid, id=38,publication_source="VERSIONED_ASSET")
        self.d = dict(species=self.s,knowledge_assets={"ECO":self.asset},cards=[self.card])

    def select(self):
        return probe.select(self.sid,"ECO",self.s,self.d)

    def test_matrix(self):
        kit.check()

    def test_pixels(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow unavailable")
        for row in kit.rows("slots.csv"):
            if row["candidate"]:
                with Image.open(kit.HERE / row["candidate"]) as im:
                    im.load()
                    self.assertEqual(im.size, (int(row["width"]),int(row["height"])))
                    self.assertEqual(im.format,"WEBP")

    def test_active_and_legacy(self):
        self.assertEqual(self.select(),(self.url,27))
        self.asset.update(publication_source="LEGACY_CARD",version=None,version_id=None)
        self.card.update(asset_version_id=None,publication_source="LEGACY_CARD")
        self.assertEqual(self.select(),(self.url,"c38"))
        self.d["cards"].append(self.card)
        self.assertRaises(ValueError,self.select)

    def test_cover(self):
        props=dict(cover_hero_image=self.url.replace("/eco/","/cover_hero/"),
                   cover_hero_status="ACTIVE",cover_hero_version_id=2)
        self.s.update(props)
        self.d.update(props)
        self.assertEqual(probe.select(self.sid,"COVER_HERO",self.s,self.d)[1],2)
        self.d.update(cover_hero_version_id=3)
        self.assertRaises(ValueError,probe.select,self.sid,"COVER_HERO",self.s,self.d)

    def test_inactive_wrong_id_and_wrong_origin(self):
        for obj,key,val in [(self.asset,"asset_status","DRAFT"),(self.card,"species_id","grass_carp"),
                            (self.card,"asset_version_id",34),(self.asset,"asset_role","GEAR"),
                            (self.asset,"publication_source","unknown")]:
            old=obj[key]
            obj[key]=val
            self.assertRaises(ValueError,self.select)
            obj[key]=old
        for url in ("https://example.org"+self.url,self.url+"?x",self.url.replace("/eco/","/hero/")):
            self.asset["image_url"]=self.card["image_url"]=url
            self.assertRaises(ValueError,self.select)

    def test_resume(self):
        with redirect_stdout(StringIO()):
            kit.init(self.root)
            p=self.root/"acceptance.csv"
            p.write_text(p.read_text().replace("NOT_RUN,,,","BLOCKED,,,device",1))
            before=p.read_bytes()
            kit.init(self.root)
            self.assertEqual(before,p.read_bytes())
            self.assertEqual(kit.report(self.root),3)
            p.write_text(p.read_text().replace("BLOCKED,,,device","PASS,,,",1))
            self.assertRaises(ValueError,kit.report,self.root)

    def test_config(self):
        p=self.root/"config.json"
        cfg=dict(project=kit.TARGET["project"], service=kit.TARGET["gateway"],public_verified=True,
                 url="https://yujian-r31-mobile-fixture.asia-east1.run.app",
                 revision="yujian-r31-mobile-00001-tst", image_digest="sha256:"+"a"*64,backend_sha="a"*40)
        p.write_text(json.dumps(cfg))
        p.chmod(0o600)
        self.assertEqual(kit.verify_config(p),cfg)
        p.chmod(0o644)
        self.assertRaises(ValueError,kit.verify_config,p)
        p.chmod(0o600)
        p.write_text(json.dumps(dict(cfg,url=cfg["url"]+".example.org")))
        self.assertRaises(ValueError,kit.verify_config,p)
        p.write_text(json.dumps(dict(cfg,public_verified=False)))
        self.assertRaises(ValueError,kit.verify_config,p)
