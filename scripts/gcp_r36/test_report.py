import csv,unittest
from collections import Counter
import report,traffic

class Receipt(unittest.TestCase):
    def rows(self,name):
        with (report.out/(name+'.csv')).open() as f:return list(csv.DictReader(f))

    def test_drift(self):
        with self.assertRaises(ValueError):list(report.serving(dict(name='x',trafficStatuses=[dict(percent=99)])))
        with self.assertRaises(ValueError):report.index([dict(species='a',role='x')]*2)

    def test_denied(self):
        def deny(*a,**kw):raise PermissionError()
        inv={'results':{'old.project':{'name':'projects/'+traffic.audit.CFG['old']['number']}}}
        with self.assertRaises(PermissionError):traffic.collect(deny,'old',inv)

    def test_receipt(self):
        roles=self.rows('roles')
        self.assertEqual(len(report.index(roles)),180)
        self.assertEqual(sum(bool(r['candidate']) for r in roles),119)
        self.assertEqual(len(self.rows('gaps')),107)
        self.assertTrue(all(r['now']=='HOLD' for r in self.rows('decision')))
        self.assertEqual(Counter(r['r3_policy'] for r in self.rows('db-diff')),dict(HISTORY=25,WRITE_TARGET_ONLY=2,OUTSIDE_HISTORY=24))
        self.assertTrue(all(r['current_active_gateway_generation']=='UNKNOWN' for r in roles))

    def test_no_private_links(self):
        for f in report.out.glob('*.csv'):
            self.assertNotRegex(f.read_text(),r'gs://|https?://|Bearer |/home/|@|projects/|\.run\.app')
if __name__=='__main__':unittest.main()
