"""One catch-up eBay scan per explicitly timed catalog release."""
import datetime as dt

def due_releases(catalog, completed, now):
 due=[]
 for item in catalog.get('items',[]):
  stamp=item.get('releaseAt')
  if not stamp:continue
  try:when=dt.datetime.fromisoformat(stamp.replace('Z','+00:00'))
  except ValueError:continue
  key=item['id']+'@'+stamp
  if when.tzinfo is not None and when<=now and key not in completed:due.append(key)
 return due
