import unittest
from safari_bridge import research_rows,source_urls
class Tests(unittest.TestCase):
 def test_research_text_uses_sold_columns_not_summary_or_shipping(self):
  text='Avg sold price\n$999.00\nDate last sold\n, preview full size image\nCrax Toys Killa\n$240.00\nFixed price\n$10.00\n0% Free shipping\n1\n$240.00\n–\nDec 12, 2026\nCrax Toys Plumber\n$180.00\nFixed price\n$0.00\n100% Free shipping\n3\n$540.00\n–\nDec 11, 2026\nPage 1'
  rows=research_rows(text,1);self.assertEqual(len(rows),2);self.assertEqual(rows[0]['title'],'Crax Toys Killa');self.assertEqual(rows[0]['price'],'$240.00');self.assertEqual(rows[1]['quantity'],'3');self.assertEqual(rows[1]['total'],'$540.00')
 def test_active_or_unreadable_research_page_cannot_become_sold(self):
  self.assertRaises(RuntimeError,research_rows,'Avg listing price\n$200.00\nActive\nPage 1',1)
 def test_only_real_platform_item_links_are_discovered(self):
  html='<a href="/us/item/m123/?ref=one">Crax</a><a href="https://evil.example/us/item/m124/">Crax</a><a href="/checkout/">Buy</a>'
  self.assertEqual(source_urls(html,'Mercari','https://www.mercari.com/search/?keyword=crax'),{'https://www.mercari.com/us/item/m123/'})
if __name__=='__main__':unittest.main()
