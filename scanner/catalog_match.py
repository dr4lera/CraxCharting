"""Conservative title matching; unknown titles stay in the review queue."""
import re
def base_match(t):
 t=t.lower()
 if any(z in t for z in ['picnic','grocery','arakni','greyson','piccolo','minidisc','masala','namkeen','cracker']):return None
 if any(z in t for z in ['bundle','bundel','reg &','original red & secret','complete sit and smile']):return 'crax-mixed-bundle'
 if 'plush' in t:return 'crax-flower-pillow' if 'flower' in t else 'crax-og-plush'
 if 'pillow' in t:return 'crax-flower-pillow'
 if 'sit' in t and ('smile' in t or '‘n' in t):
  if any(z in t for z in ['v.2','v2','series 2']):
   for col in ['silver','candy','colombia','fett','inverted','cane','cool gray']:
    if col in t:return 'sns2-'+col.replace(' ','-')
   return 'sit-n-smile-vol-2-single-box' if 'single sealed' in t else 'crax-unidentified'
  for col in ['parker','domino','vice','dodger','stack','void','og']:
   if col in t:return 'sns1-'+col
  return 'crax-unidentified'
 if 'box' in t and ('vol.1' in t or 'vol. 1' in t):return 'blindbox1-black' if 'black' in t else 'crax-unidentified'
 if 'silver raider' in t:return 'vegas-crax-2026-chase'
 if 'designercon' in t or 'dcon' in t:
  if 'hangover' in t or 'tyson' in t:return 'vegas-crax-2025'
  if 'las vegas 2026' in t:return 'vegas-crax-2026'
  if 'domino' in t:return 'domino-crax-dcon-2026'
  return 'crax-unidentified'
 if 'jumbo' in t:return 'jumbo-crax-og-1000%'
 if 'world cup' in t or 'wc crax' in t:return 'world-cup-crax-gold' if any(z in t for z in ['gold','chase']) else 'world-cup-crax'
 if 'trax' in t:
  if 'plumber' in t:return 'plumber-trax-chase' if any(z in t for z in ['chase','secret','/150']) else 'plumber-trax-regular'
  if any(z in t for z in ['spyda','spady']):return 'spyda-trax-noir-chase' if any(z in t for z in ['chase','noir','secret']) else 'spyda-trax'
  return 'og-trax-chase' if any(z in t for z in ['chase','secret']) else 'og-trax'
 if 'plumber' in t or 'mario' in t:return 'plumber-crax-chase' if any(z in t for z in ['chase','/150']) else 'plumber-crax-regular'
 if 'killa' in t or 'jason' in t:return 'killer-crax-chase' if any(z in t for z in ['chase','secret']) else 'killer-crax'
 if 'vice city' in t:return 'vice-city-crax-chase' if any(z in t for z in ['secret','chase','/150']) else 'vice-city-crax'
 if 'domino' in t:return 'domino-crax-chase' if any(z in t for z in ['secret','chase']) else 'domino-crax-dcon-2026'
 if 'supercrax' in t:return 'supercrax-chase' if any(z in t for z in ['secret','chase']) else 'supercrax-regular'
 if 'fantastic' in t or 'f4 crax' in t:return 'fantasticrax-chase' if any(z in t for z in ['chase','future']) else 'fantasticrax-regular'
 if 'spooky' in t or 'ghostface' in t:return 'spooky-crax-bloody' if 'bloody' in t else 'spooky-crax-face'
 if 'lucky' in t:return 'lucky-gold-crax'
 if 'symbi' in t:return 'symbioticrax'
 if 'spyda' in t and ('black' in t or 'chase' in t):return 'black-spyda-crax-chase' if 'chase' in t or 'secret' in t else 'black-suit-spyda-crax'
 if 'spider' in t or 'spidey' in t or 'spidy' in t:
  if 'black' in t:return 'black-suit-spyda-crax'
  return 'spidey-crax' if any(z in t for z in ['first','1st','/250']) else 'crax-unidentified'
 if 'first ever' in t:return 'og-crax-first'
 return 'crax-unidentified'
reject=re.compile(r'taxidermy|new balance|bisque|crab |matchcover|megowen|bazooka|egg opener|keds |rocawear|fuwawa|suriname|kellogg|addams|hot wheels|bird mount|snack|biscuit|cracker|puffs|greyson|piccolo|clarinet|flute|basket|bread box|arakni|flesh|curls|masala|namkeen|polo',re.I)
def match_preliminary(t):
 low=t.lower()
 if 'spyda' in low and 'trax' not in low:
  if any(z in low for z in ['chase','secret','/150']):return 'black-spyda-crax-chase'
  if 'noir' in low or 'black' in low:return 'spyda-noir'
 if 'silver' in low and not any(z in low for z in ['spyda','spidey','noir','trax','raider']) and ('1/144' in low or ('sit' in low and 'smile' in low)):return 'sns2-silver'
 if reject.search(t):return None
 if ('blind box' in low or 'mystery crax' in low or 'og black crax' in low or 'og inverted' in low or 'le100 black' in low or 'red hoodie' in low) and not ('sit' in low or 'smile' in low):
  if any(w in low for w in ['bundle','full set','all 6']):return 'blindbox1-full-set'
  for col in ['inverted','gold','pink','green','red','black']:
   if col in low or (col=='black' and 'balck' in low):return 'blindbox1-'+col
 if 'sit' in low and ('smile' in low or '‘n' in low):
  v2=any(z in low for z in ['volume 2','vol. 2','vol.2','vol 2','v.2','v2','series 2'])
  v1=any(z in low for z in ['volume 1','vol. 1','vol.1','vol 1','v.1','v1','series 1'])
  if any(z in low for z in ['case','set of 6','box of 6','6 blind']):
   if v2:return 'sit-n-smile-vol2-bundle'
   if v1:return 'sns1-sealed-case'
   return 'crax-unidentified'

  if any(w in low for w in ['6 blind','set of 6','full case']):return 'sns1-sealed-case'
  if 'sealed' in low and 'single' in low and not ('v2' in low or 'v.2' in low):return 'sns1-sealed-single'
 if 'fifa' in low or 'soccer trophy' in low:return 'world-cup-crax-gold' if 'gold' in low or 'secret' in low else 'world-cup-crax'
 if 'designer' in low or 'dcon' in low or 'design con' in low:
  if 'set blue' in low:return 'crax-mixed-bundle'
  if 'la sunset' in low:return 'dcon-la-sunset'
  if 'pasadena' in low or 'la dcon' in low or 'dodger' in low:return 'dcon-la-chase' if any(z in low for z in ['secret','chase','/50','50 pcs']) else 'dcon-la-blue'
  if 'la blue' in low or ('pasadena' in low and '/150' in low):return 'dcon-la-blue'
  if '/50' in low and 'silver raider' not in low:return 'dcon-la-chase'
  if '2026' in low and 'vegas' in low:return 'vegas-crax-2026-chase' if any(z in low for z in ['chase','secret','/50']) else 'vegas-crax-2026'
  if '2025' in low and 'vegas' in low or 'tyson' in low:return 'vegas-crax-2025'
 if re.search(r'spidey|spidy|spider|spydacrax',low) and 'trax' not in low and any(w in low for w in ['second gen','second edition','500 made']):return 'spidey-crax-second'
 if 'super crax' in low or 'superman' in low:return 'supercrax-chase' if 'chase' in low else 'supercrax-regular'
 if 'fantaticrax' in low:return 'fantasticrax-chase' if 'chase' in low else 'fantasticrax-regular'
 if 'original crax' in low or 'very first edition' in low or 'og crax limited' in low:return 'og-crax-first'
 if 'venom' in low:return 'symbioticrax'
 if 'noir' in low and 'trax' not in low:return 'spyda-noir'
 result=base_match(t)
 if result=='crax-unidentified' and not re.search(r'crax\s*toys?|craxtoys|blind.?box|sit.?n.?smile|designer.?con|dcon|spax|fifa|vinyl.*figure|figure.*vinyl',low):return None
 return result

ALIASES={'black-suit-spyda-crax':'spyda-noir','domino-crax-dcon-2026':'vegas-crax-2026','domino-crax-chase':'vegas-crax-2026-chase','west-coast-crax-dcon-2026':'dcon-la-blue','dcon-la-chase':'dcon-la-sunset'}
def match(t):
 low=t.lower()
 if re.search(r'\bdoom\s*crax\b|\bcrax(?:toys)?\b.*\bdoom\b|\bdoom\b.*\bcrax(?:toys)?\b',low):
  if re.search(r'\bbundle\b|\blot of\b|\bset of\b|regular.*chase|chase.*regular',low):return 'crax-unidentified'
  return 'doom-crax-chase' if re.search(r'\bchase\b|\bsecret\b|\bwhite\b',low) else 'doom-crax-regular'
 if re.search(r'\bflasks?\b',t,re.I) or ('spooky' in t.lower() and 'crax' not in t.lower()):return None
 result=match_preliminary(t)
 return ALIASES.get(result,result)
