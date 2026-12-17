import datetime as dt,unittest
from release_schedule import due_releases
class ReleaseTests(unittest.TestCase):
 def test_exact_release_and_missed_release_catchup(self):
  catalog={'items':[{'id':key,'releaseAt':'2026-12-18T15:00:00-05:00'} for key in ('doom-crax-regular','doom-crax-chase')]}
  self.assertEqual(due_releases(catalog,[],dt.datetime.fromisoformat('2026-12-18T19:59:59+00:00')),[])
  due=due_releases(catalog,[],dt.datetime.fromisoformat('2026-12-18T20:00:00+00:00'))
  self.assertEqual(len(due),2)
  self.assertEqual(due_releases(catalog,[],dt.datetime.fromisoformat('2026-12-19T09:00:00+00:00')),due)
  self.assertEqual(due_releases(catalog,due,dt.datetime.fromisoformat('2026-12-19T09:00:00+00:00')),[])
if __name__=='__main__':unittest.main()
