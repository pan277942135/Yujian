"""No live network, credentials or deployment needed."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts.gcp_r3 import private as net, run


class Private(unittest.TestCase):
    def setUp(self):
        self.link = "projects/target/global/networks/default"
        self.sub = dict(name="default", network=self.link, region="asia-east1",
                        ipCidrRange="10.4.0.0/20")
        self.sql = dict(state="RUNNABLE", ipAddresses=[dict(type="PRIVATE")],
                        settings=dict(ipConfiguration=dict(ipv4Enabled=False,
                            privateNetwork=self.link), availabilityType="ZONAL",
                            dataDiskSizeGb="10", deletionProtectionEnabled=True,
                            storageAutoResize=False, userLabels={"r3-owner": "a"*24}))
        self.s = SimpleNamespace(approval="a"*64, link=self.link, project="target",
                                 state={}, scope={"number": "12"}, g=Mock(), query=Mock())
        self.s.checkpoint = self.s.state.update

    def test_private_instance(self):
        self.s.query.side_effect = [[], self.sql]
        net.instance(self.s, "yujian-r3")
        args = self.s.g.call_args.args
        for flag in ("--no-assign-ip", "--network="+self.link,
                     "--connector-enforcement=REQUIRED", "--tier=db-f1-micro"):
            self.assertIn(flag, args)

    def test_wrong_owner(self):
        self.s.approval = "b"*64
        self.s.query.side_effect = [[dict(name="yujian-r3")], self.sql]
        with self.assertRaises(ValueError):
            net.instance(self.s, "yujian-r3")
        self.s.g.assert_not_called()

    def test_public_rejected(self):
        self.sql["ipAddresses"].append(dict(type="PRIMARY"))
        with self.assertRaises(ValueError):
            net.validate_sql(self.sql, self.link)

    @patch.dict("os.environ", {"R3_PRIVATE_VPC":"1","R3_SUBNET":""})
    @patch.object(net, "vm_network", return_value="default")
    def test_psa_reuse(self, _):
        self.s.query.side_effect = [[self.sub], [dict(reservedPeeringRanges=["existing"])]]
        self.s.g.return_value = net.PSA
        net.configure(self.s)
        self.assertEqual(self.s.g.call_count, 1)
        self.assertEqual(self.s.state["direct_vpc"]["subnet"], "default")

    @patch.dict("os.environ", {"R3_PRIVATE_VPC":"1","R3_SUBNET":""})
    @patch.object(net, "vm_network", return_value="default")
    def test_psa_first_time(self, _):
        addr = dict(network="https://example/"+self.link, purpose="VPC_PEERING",
                    description="yujian-r3-managed")
        self.s.query.side_effect = [[self.sub], [], [], addr,
                                    [dict(reservedPeeringRanges=[net.RANGE])]]
        self.s.g.return_value = ""
        net.configure(self.s)
        self.assertEqual(self.s.g.call_args_list[-1].args[:3],
                         ("services","vpc-peerings","connect"))

    def test_subnet_bounds(self):
        for bad in [dict(region="us-central1"),dict(ipCidrRange="10.1.1.0/27"),
                    dict(network="other"),dict(purpose="REGIONAL_MANAGED_PROXY")]:
            with self.assertRaises(ValueError):
                net.subnet([dict(self.sub, **bad)], "default")

    def test_approval_boundary(self):
        old = dict(sha=net.PARENT, bucket="media", number="12", source=[1])
        scope = dict(old, sha="new")
        self.assertTrue(net.compatible(old, scope, dict(bucket="media")))
        for delta in (dict(number="34"),dict(source=[2]),dict(bucket="other")):
            self.assertFalse(net.compatible(old,dict(scope,**delta),dict(bucket="media")))
        self.assertFalse(net.compatible(old,scope,dict(bucket="media",instance="other")))

    def test_redaction(self):
        exc = run.failure(["gcloud", "beta", "sql", "instances", "create"],
            SimpleNamespace(returncode=1, stderr=b"HTTPError 400 password=abc constraints/sql.restrictPublicIp"))
        self.assertIn("constraints/sql.restrictPublicIp", str(exc))
        self.assertNotIn("abc",str(exc))

    @patch.dict("os.environ", {"R3_PRIVATE_VPC":"1"})
    def test_upgrade_checkpoint(self):
        from scripts.gcp_r3 import objects, restore
        with tempfile.TemporaryDirectory() as tmp:
            s = object.__new__(run.Session)
            s.folder = Path(tmp)
            s.connect = Mock()
            s.storage = Mock()
            s.source = Mock()
            s.bucket = "media"
            s.image = "new"
            old = dict(sha=net.PARENT, bucket=s.bucket, source=[1,2,"crc"])
            new = dict(old,sha="new")
            summary = dict(refs=[],counts=dict(users=13,fish_species=20),issues={})
            history = s.folder/"history.jsonl"
            history.write_text("fixture")
            sha = objects.sha(history)
            prior = run.digest([old,sha,sha,{},"previous"])
            s.state = dict(scope=old, bucket=s.bucket, approval=prior, approved_apis=[],identity="keep")
            run.write(s.folder/"prepare.json",dict(key=run.digest(old),rows=sha,sha256=sha,summary=summary))
            plan = dict(scope=new,missing_apis=[])
            def command(*args,**kwargs):
                if args[0]=="git":
                    return ""
                return "previous" if "yujian-r3:"+net.PARENT in args else "next"
            with patch.object(objects,"download",return_value=history), \
                 patch.object(objects,"inventory",return_value=({},{})), \
                 patch.object(run,"command",side_effect=command), \
                 patch.object(run.subprocess,"check_output",return_value=b""), \
                 patch.object(restore,"restore",side_effect=AssertionError):
                s.prepare(plan)
                s.authorize(plan,"resume")
                self.assertEqual(s.state["previous"]["approval"],prior)
                self.assertEqual(s.state["identity"],"keep")
                self.assertEqual(s.state["scope"],new)
                del s.previous
                s.prepare(plan)
                s.authorize(plan,"resume")

    def test_run_private_rollout(self):
        from scripts.gcp_r3 import deploy as dep
        s = self.s
        s.plan = lambda: dict(scope={})
        s.state["approved_apis"] = []
        s.sha = "release"
        s.folder = Path(".")
        s.rows_sha = "same"
        s.bucket = "media"
        s.network = s.subnet = "default"
        s.query.side_effect = [[dict(locationId="asia-east1")],
                               [dict(tier="db-f1-micro", region=["asia-east1"])], []]
        desc = {"status":dict(latestCreatedRevisionName="rev",latestReadyRevisionName="rev")}
        with patch.object(net,"configure"), patch.object(dep,"identity"), \
             patch.object(dep,"media"), patch.object(dep,"database"), \
             patch.object(dep.objects,"sha",return_value="same"), \
             patch.object(dep,"push",return_value="img"), patch.object(dep,"service",return_value=desc):
            dep.apply(s,dict(scope={},missing_apis=[]))
        args = s.g.call_args.args
        self.assertIn("--no-allow-unauthenticated",args)
        self.assertIn("--vpc-egress=private-ranges-only",args)
        self.assertIn("--subnet=default",args)
        self.assertIn("--network=default",args)
        self.assertIn("R3_SQL_IP=PRIVATE", " ".join(args))
        self.assertEqual(s.state["revision"],"rev")

    def test_private_smoke(self):
        from scripts.gcp_r3 import deploy as dep
        import json
        s = self.s
        s.state.update(revision="rev", scope={"sha":"build"}, image="img@hash",
                       direct_vpc=dict(vpc="default",subnet="east"),pending_fish_assets=45)
        url = "https://example.run.app"
        status = dict(url=url, latestReadyRevisionName="rev",
                      traffic=[dict(revisionName="rev",percent=100)])
        annotations = {"run.googleapis.com/network-interfaces":
                       json.dumps([dict(network="default",subnetwork="east")]),
                       "run.googleapis.com/vpc-access-egress":"private-ranges-only"}
        s.query.return_value = dict(metadata=dict(annotations=annotations),
            spec=dict(serviceAccountName=dep.runtime(s)), status=dict(imageDigest="img@hash"))
        row = dict(id="test",cover_hero_image=None,cover_hero_version_id=None,
                   cover_hero_status="MISSING")
        with tempfile.TemporaryDirectory() as tmp, patch.object(dep,"service",return_value=dict(status=status)), \
             patch.object(dep.requests,"get",return_value=Mock(status_code=403)), \
             patch.object(dep,"Client") as client, patch.object(dep,"exercise") as smoke:
            s.folder = Path(tmp)
            c = client.return_value.__enter__.return_value
            def response(value):
                r = Mock(status_code=200)
                r.json.return_value = value
                return r
            c.get.side_effect = [response(dict(git_commit="build",revision="rev")),
                                 response([row]),response(row)]
            dep.verify(s)
            smoke.assert_called_once()
            self.assertEqual(run.read(s.folder/"verified.json")["pending_fish_assets"],45)
            annotations["run.googleapis.com/vpc-access-egress"]="all-traffic"
            with self.assertRaises(ValueError):
                dep.verify(s)

    def test_database_private_transaction(self):
        from scripts.gcp_r3 import deploy as dep
        from google.cloud.sql.connector import IPTypes
        from unittest.mock import MagicMock
        s = self.s
        s.creds = Mock()
        s.folder = Path(".")
        s.summary = dict(counts={"users":13})
        s.sql = self.sql
        s.sql.update(region=dep.REGION,databaseVersion="POSTGRES_15",connectionName="target:asia-east1:yujian-r3")
        s.sql["settings"].update(tier="db-f1-micro",connectorEnforcement="REQUIRED",
                                 backupConfiguration={"enabled":True})
        s.sql["settings"]["userLabels"]["deployment"]="yujian-r3"
        s.state.update(migrator="op")
        s.query.return_value = dict(status="DONE")
        s.g.return_value = "abcde"*10
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        eng = MagicMock()
        conn = eng.begin.return_value.__enter__.return_value
        conn.scalar.side_effect = [True,False]
        with patch.object(net,"instance",return_value=s.sql), patch.object(dep,"Connector") as connector, \
             patch.object(dep,"create_engine",return_value=eng) as factory, \
             patch.object(dep.data,"load",create=True) as loader, \
             patch.object(dep.data,"tables",return_value=[],create=True):
            client = connector.return_value.__enter__.return_value
            client.connect.return_value = db
            dep.database(s)
            factory.call_args.kwargs["creator"]()
            self.assertEqual([x.kwargs["db"] for x in client.connect.call_args_list],
                             ["postgres","yujian_r3"])
            self.assertTrue(all(x.kwargs["ip_type"] == IPTypes.PRIVATE
                                for x in client.connect.call_args_list))
            loader.assert_called_once_with(eng, s.folder/"history.jsonl",s.approval,s.summary["counts"])
            self.assertTrue(s.state["migrated"])
            self.assertTrue(eng.dispose.called)

    def test_freeze_requires_explicit_write_fence(self):
        from scripts.gcp_r3 import deploy as dep
        s = self.s
        s.state.update(revision="rev")
        desc = {"status":dict(latestReadyRevisionName="rev",url="https://example.run.app")}
        with patch.object(dep,"service",return_value=desc), patch.object(dep,"Client") as client:
            c = client.return_value.__enter__.return_value
            c.post.return_value.status_code=503
            c.post.return_value.json.return_value={"detail":"unavailable"}
            c.get.return_value.status_code=200
            with self.assertRaises(ValueError):
                dep.freeze(s)
            self.assertNotIn("frozen",s.state)
            c.post.return_value.json.return_value={"detail":"writes paused"}
            dep.freeze(s)
            self.assertEqual(s.state["frozen"],"rev")
