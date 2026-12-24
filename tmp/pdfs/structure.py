import json
from reportlab.lib.utils import simpleSplit
spec={int(k):v for k,v in json.load(open(root/'spec.json')).items()}
spec.update({169:'1. INTRODUCTION',176:'1.5.1 Hardware and Software required',182:'a) '+spec[182],183:'b) '+spec[183]})
indexes=[169,177,179,180,186,194,199,205,206,207,208,209]
chap=[spec[k].split(' ',1)[1] for k in indexes]
mapping=dict(zip([k for k in spec if k>=169],[1,1,1,1,2,2,2,2,4,4,6,9,9,9,10,10,10,12,12,13,14,15,16,16,17,19,19,20,20,24,24,25,40,40,43,45,46,47,48,48,48,49],strict=True))
sections={spec[k].split()[0].rstrip('.'):spec[k] for k in mapping if k not in indexes}
def sub(t):
 global y
 m=re.match(r'^(\d+\.\d+(?:\.\d+)?)\s+(.+)',t)
 if m:t=sections.get(m[1],m[2])
 c.setFont('B',14)
 for row in simpleSplit(t,'B',14,A):
  c.drawString(L,y,row);y-=17
 y-=12
def chapter(i):
 global y
 if i!=11:page(nums[i-1],chap[i-1],i);return
 page(47);c.bookmarkPage('47');c.addOutlineEntry(chap[10],'47')
 y=H-152;line('CHAPTER 11','B',16,38)
 for row in simpleSplit(chap[10],'B',16,A):line(row,'B',16,19)
 y-=23
for j in range(2):
 page(['vi','vii'][j])
 c.setFont('B',12)
 if not j:
  c.drawCentredString(314,760,'TABLE of CONTENTS')
  c.drawCentredString(95,726,'CHAPTER NO.');c.drawCentredString(270,726,'TITLE');c.drawCentredString(493,726,'PAGE NO.')
  y=700
  for k,n in zip(range(164,168),['v','viii','ix','xi']):
   c.drawString(118,y,spec[k].rsplit(' ',1)[0]);c.drawRightString(510,y,n);y-=18
  y-=9
 else:y=H-100
 for k,n in mapping.items():
  if (k>=199)!=bool(j):continue
  a,t=spec[k].split(' ',1);major=k in indexes
  x=118 if major else 166 if k in (176,182,183,192) else 132
  f='B' if major else 'T'
  if major:y-=4
  c.setFont(f,14.04)
  if major:c.drawString(82,y,a)
  else:t=a+' '+t
  c.drawRightString(510,y,str(n))
  for row in simpleSplit(t,f,14.04,481-x):
   c.drawString(x,y,row);y-=16.1
 print('contents',j,y)
