import datetime as dt,unittest
from core import canonical,parse_ui,observe,due_slot,validate_times,ZONE
class Tests(unittest.TestCase):
 def test_tracking_links_do_not_change_identity(self):
  self.assertEqual(canonical('Mercari','https://mercari.com/us/item/m123/?ref=one'),canonical('Mercari','https://www.mercari.com/us/item/m123/?ref=two'))
 def test_own_mercari_price_not_recommendations(self):
  title='Crax Toys Killer Crax Jason Voorhees Brand New Sealed In Hand';body=title+'\nSimilar items\nCrax Chase\n$400.00\n'+title+'\nNew\n$240.00\n$300.00\n+$8.64 Buyer Protection\nItem sold\nDetails\nPosted\n11/12/26'
  row=parse_ui('Mercari','https://www.mercari.com/us/item/m123/',title,body);self.assertEqual(row['price'],240);self.assertEqual(row['status'],'sold');self.assertIsNone(row['actual_sold_at'])
 def test_depop_seller_count_not_sale(self):
  row=parse_ui('Depop','https://www.depop.com/products/test-crax/','Action figures','Action figures\n$200.00\n$250.00\nBuy now\nAdd to bag\nCrax Toys Regular Trax OG\n142 sold\nRecent reviews\nYou might also like\n$99.00\nSold')
  self.assertEqual(row['price'],200);self.assertEqual(row['status'],'active')
 def test_unknown_and_repeats_preserve_first_observation(self):
  state={'listings':{}};row=parse_ui('Mercari','https://www.mercari.com/us/item/m123/','Crax Toy','Crax Toy\n$240.00\nItem sold\nDetails')
  observe(state,row,'2026-12-12T12:00:00+00:00');observe(state,{**row,'status':'unknown','price':None},'2026-12-13T12:00:00+00:00');self.assertEqual(len(state['listings']),1);saved=next(iter(state['listings'].values()));self.assertEqual(saved['price'],240);self.assertEqual(saved['first_sold_seen_at'],'2026-12-12T12:00:00+00:00')
 def test_missed_slots_coalesce_and_no_repeat(self):
  when=dt.datetime(2026,12,12,16,0,tzinfo=ZONE);slot=due_slot(when,['00:15','06:15','12:15','18:15']);self.assertIn('12:15',slot);self.assertIsNone(due_slot(when,['00:15','06:15','12:15','18:15'],slot));self.assertRaises(ValueError,validate_times,['25:00'])
if __name__=='__main__':unittest.main()
