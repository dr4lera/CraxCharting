import unittest,tempfile
from pathlib import Path
from research_images import references
class Photos(unittest.TestCase):
 def test_exact_unique_title_only(self):
  with tempfile.TemporaryDirectory() as folder:
   p=Path(folder);photo='https://i.ebayimg.com/images/g/real/s-l140.jpg'
   (p/'active-1.html').write_text('<li data-listingid="123456789012"><img alt="CRAX SPAX" src="'+photo+'"></li>')
   rows=[{'id':'sale','title':'CRAX SPAX','evidenceType':'eBay Product Research'}]
   self.assertEqual(references(p,rows)['sale']['listingImage'],photo)
   (p/'active-2.html').write_text('<li data-listingid="123456789013"><img alt="CRAX SPAX" src="'+photo+'"></li>')
   self.assertEqual(references(p,rows),{})
if __name__=='__main__':unittest.main()
