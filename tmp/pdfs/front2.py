from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
import json
for k,n in [('T','times'),('B','timesbd'),('I','timesi')]:fm.registerFont(TTFont(k,'C:/Windows/Fonts/'+n+'.ttf'))
w,h=A4
c=Canvas('tmp/pdfs/insert.pdf',pagesize=A4)
def end(n):
 c.setFont('T',14);c.drawRightString(w-63,44,n);c.showPage()
end('iv')
c.setFont('T',24);c.drawCentredString(316,699,'Abstract')
t='An attendance camera may see a student several times. CoopSync AI checks a daily roster so that a return visit need not create a second record. A trainer starts the camera once and students approach individually. The software compares three frames with enrolled face samples. At least two matches must agree and no match may conflict. A separate check-in uses a temporary QR code and the location reported by the device. One participant matched in nine well-lit scans. A dimmer attempt failed to detect a clear face. A three-account replay tested sequential processing. These observations cannot establish classroom accuracy. The laptop location was too imprecise for acceptance, although controlled readings demonstrated recovery. A broader field trial should compare each saved record with an independent attendance list.'
p=Paragraph(t,ParagraphStyle('a',fontName='I',fontSize=14.04,leading=16.1,alignment=4))
p.drawOn(c,81.66,626.9-p.wrap(466,600)[1])
end('v')
for j,rows in enumerate(json.load(open('tmp/pdfs/rows.json'))):
 c.setFont('B',12);c.drawCentredString(316,777,'TABLE of CONTENTS'+(' (continued)' if j else ''))
 c.drawCentredString(98,750,'CHAPTER NO.');c.drawCentredString(283,750,'TITLE');c.drawCentredString(496,750,'PAGE NO.')
 y=728
 if not j:
  for t,n in [('DECLARATION','iv'),('ABSTRACT','v'),('LIST OF TABLES','viii'),('LIST OF FIGURES','ix'),('SYMBOLS AND ABBREVIATIONS','xi')]:
   c.drawString(118,y,t);c.drawRightString(510,y,n);y-=17
  y-=6
 for k,t,n in rows:
  b=k.endswith('.');y-=3 if b else 0
  c.setFont('B' if b else 'T',14.04)
  c.drawString(82 if b else 128,y,k)
  x=118 if b else 162
  assert x+fm.stringWidth(t,'B' if b else 'T',14.04)<490,t
  c.drawString(x,y,t);c.drawRightString(510,y,n);y-=16.1
 print(y)
 end(['vi','vii'][j])
c.save()

