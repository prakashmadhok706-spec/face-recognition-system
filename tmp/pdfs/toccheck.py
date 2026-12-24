from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
import json
for k,n in [('T','times'),('B','timesbd')]:fm.registerFont(TTFont(k,'C:/Windows/Fonts/'+n+'.ttf'))
c=Canvas('tmp/pdfs/newcontents.pdf',pagesize=A4)
data=json.load(open('tmp/pdfs/rows.json'))
titles={'1.2':'Background of the project idea','1.3':'Objectives of the proposed system','1.4':'Feasibility study, need and significance','1.5':'Project novelty and contribution','1.6':'Technical specifications','2.1':'Existing systems and approaches','2.2':'Face detection and recognition methods','2.3':'Design implications of prior research','4.3':'Major modules and their functions','5.1':'Class design','5.3':'Activity diagram for recognition','5.4':'Data flow diagram of the project','5.5':'Database design and relationships','5.7':'PERT chart and task dependencies','6.1':'Database tables, fields and data types','6.2':'Recognition algorithms and approaches','6.3':'Implementation of continuous attendance','7.1':'User interfaces and output capture','7.2':'Web page layouts and application screens','7.3':'Test design, steps and criteria','11.1':'Paper status and publication evidence','12.1':'Software and test environment','12.2':'Steps to run the project','12.3':'Code extract and implementation notes'}
extra={'1.6':('Table 1.1','Hardware and software required','2'),'4.1':('a)','Use case diagram and shared functions','9'),'5.5':('Fig. 5.5','Entity relationship diagram','16')}
for j,rows in enumerate(data):
 c.setFont('B',12);c.drawCentredString(312,772,'TABLE of CONTENTS'+(' (continued)' if j else ''))
 c.drawCentredString(101,742,'CHAPTER NO.');c.drawCentredString(283,742,'TITLE');c.drawCentredString(500,742,'PAGE NO.')
 y=722
 if not j:
  for t,n in [('ABSTRACT','v'),('LIST OF TABLES','viii'),('LIST OF FIGURES','ix'),('LIST OF SYMBOLS AND ABBREVIATIONS','xi')]:
   c.drawString(121,y,t);c.drawRightString(513,y,n);y-=16
  y-=5
 for k,t,n in rows:
  if k=='2.2':titles[k]='Research on face detection and recognition'
  b=k.endswith('.');y-=2 if b else 0
  t=titles.get(k,t)
  c.setFont('B' if b else 'T',14.04)
  c.drawString(82 if b else 132,y,k)
  x=121 if b else 170
  assert x+fm.stringWidth(t,'B' if b else 'T',14.04)<491,t
  c.drawString(x,y,t);c.drawRightString(513,y,n);y-=15.3 if not j else 16.1
  if k in extra:
   for a,v,z in [extra[k]]+([('b)','Use case descriptions','10')] if k=='4.1' else []):
    c.drawString(158,y,a);c.drawString(222,y,v);c.drawRightString(513,y,z);y-=15.3 if not j else 16.1
 print(y)
 c.setFont('T',14);c.drawRightString(A4[0]-63,44,['vi','vii'][j]);c.showPage()
c.save()

