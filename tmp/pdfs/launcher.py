from docx import Document
from docx.shared import Mm,Pt,RGBColor
from docx.oxml import OxmlElement as O
from docx.oxml.ns import qn
from docx.enum.text import WD_TAB_ALIGNMENT as TAB
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from pathlib import Path
import json,re,io
from PIL import Image
root=Path('tmp/pdfs')
data,shots=json.load(open(root/'reflow.json'))
data={int(k):v for k,v in data.items()}
data[48][2][1]='Install Python, Node.js with npm and curl.exe on Windows. Use an isolated database and enrolled test accounts for demonstrations.'
data[48][4:]=[['p',x] for x in [
'1. Double-click start_coopsync.bat in the project folder. It switches to that folder, defaults to development mode and prefers Python from .venv. If imports fail, run the displayed installation commands and try again.',
'2. The launcher initializes the configured database and checks that FastAPI loads. It then starts the backend on port 8000 and waits for http://127.0.0.1:8000/api/health to respond.',
'3. If node_modules is missing, the launcher runs npm install. It starts the React interface with Vite on port 5173. Once it responds, the browser opens http://localhost:5173/.',
'4. Keep both server windows open. Sign in as a trainer, check the roster, then open Face AI and allow camera access. Start continuous attendance and present one student at a time.',
'5. Stop scanning and refresh the roster. For QR testing, use a different unmarked account. To shut down, press Ctrl+C in each server window.']]
source=Document('output/CoopSync_AI_Report.docx')
d=Document()
d.core_properties.author=''
d.core_properties.title='CoopSync AI | Face Recognition and Attendance Management'
def tag(parent,t,**args):
 e=O('w:'+t)
 for k,v in args.items():e.set(qn('w:'+k),str(v))
 parent.append(e);return e
def sty(st,size,bold=False,space=1.5):
 s=d.styles[st] if st in d.styles else d.styles.add_style(st,WD_STYLE_TYPE.PARAGRAPH)
 s.font.name='Times New Roman';s.font.size=Pt(size);s.font.bold=bold;s.font.italic=False;s.font.color.rgb=RGBColor.from_string('000000')
 fmt=s.paragraph_format;fmt.space_before=Pt(0);fmt.space_after=Pt(0);fmt.line_spacing=space;fmt.widow_control=False
 return s
sty('Normal',14);sty('Heading 1',16,True,1);sty('Heading 2',14,True,1.15);sty('Heading 3',14,True,1.15);sty('Caption',13,True,1);sty('Preliminary',14,False,2);sty('Reference',14,False,1);sty('Index entry',14,False,1);sty('Tabular',12,False,1)
def run(p,t,size=14,b=False,it=False):
 r=p.add_run(t);r.font.name='Times New Roman';r.font.size=Pt(size);r.bold=b;r.italic=it;return r
def field(p,inst,cache):
 x=tag(p._p,'fldSimple',instr=inst);r=tag(x,'r');tag(r,'t').text=str(cache)
def setup(s,roman):
 s.page_width=Mm(210);s.page_height=Mm(297);s.left_margin=Mm(35);s.right_margin=Mm(20);s.top_margin=Mm(30);s.bottom_margin=Mm(25);s.footer_distance=Mm(13)
 s.footer.is_linked_to_previous=False
 f=s.footer.paragraphs[0];f.alignment=2;field(f,'PAGE','i' if roman else '1')
 tag(s._sectPr,'pgNumType',fmt='lowerRoman' if roman else 'decimal',start=1)
setup(d.sections[0],True)
bid=0
def mark(p,id):
 global bid
 bid+=1
 e=tag(p._p,'bookmarkStart',id=bid,name=id);p._p.insert(1 if p._p.pPr is not None else 0,e);tag(p._p,'bookmarkEnd',id=bid)
def par(t='',style='Normal',size=14,b=False,align=0,after=0,indent=False):
 p=d.add_paragraph(style=style);p.alignment=align
 if t:run(p,t,size,b)
 pf=p.paragraph_format;pf.space_after=Pt(after)
 if indent:pf.first_line_indent=Mm(20)
 return p
def start(new=True,offset=0):
 p=par();f=p.paragraph_format;f.page_break_before=new;f.line_spacing=Pt(max(1,offset));return p
def front(t,id):
 start(True,53)
 p=par(t,'Heading 1',16,True,1,32);mark(p,id)
def prelim(t):par(t,'Preliminary',14,False,3,8,True)
def centered(t,size=14,b=False,after=10):
 p=par(t,'Reference',size,b,1,after);return p
def fixend(p):p.paragraph_format.line_spacing=Pt(1);p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0)
# Bordered title page
cover=d.add_table(rows=1,cols=1);cover.autofit=False;cover.columns[0].width=Mm(155)
bdr=tag(cover._tbl.tblPr,'tblBorders')
for side in ['top','left','bottom','right']:tag(bdr,side,val='single',sz=10,color='000000')
cell=cover.cell(0,0)
def cv(t,size,b,after):
 p=cell.add_paragraph() if cell.paragraphs[0].text else cell.paragraphs[0];p.style='Reference';p.alignment=1;run(p,t,size,b);p.paragraph_format.space_after=Pt(after);return p
cv('A Report on',13,True,16).paragraph_format.space_before=Pt(17)
cv('CoopSync AI: Face Recognition and\nAttendance Management',20,False,17)
cv('Submitted in partial fulfillment of the requirements for the award of',13,False,7)
cv('BACHELOR OF TECHNOLOGY',13,True,6)
cv('degree',12,False,11);cv('In',13,False,6);cv('Computer Science & Engineering',13,False,15)
cv('By',13,False,7);cv('____________________________________',13,False,1);cv('(Student name and roll number)',12,False,15)
cv('____________________________________',12,False,1);cv('SUPERVISOR',13,False,10)
cv('',12,False,9).add_run().add_picture(str(root/'logo.png'),width=Mm(29))
cv('INDERPRASTHA ENGINEERING COLLEGE, GHAZIABAD',13,True,11)
cv('Dr. A. P. J. ABDUL KALAM TECHNICAL UNIVERSITY',14,True,1)
cv('LUCKNOW',14,True,11);cv('________________________',14,True,1);cv('Month and year of submission',12,False,18)
front('CERTIFICATE','cert')
prelim('Certified that ________________________ has carried out the project entitled “CoopSync AI: Face Recognition and Attendance Management” under my supervision in partial fulfillment of the requirements for the award of the degree of Bachelor of Technology from Inderprastha Engineering College, Ghaziabad.')
prelim('The report presents the original work of the student. To the best of my knowledge, this work has not formed the basis for the award of another degree to the candidate or to any other person.')
for t in ['Signature    __________________________','Name    _____________________________','SUPERVISOR','Academic designation    __________________________','Department    __________________________________','Institution address    _____________________________','Date    _______________________']:
 par(t,'Reference',14,t=='SUPERVISOR',0,6)
front('ACKNOWLEDGEMENT','ack')
prelim('We thank our teachers and friends for their support throughout this project. We are especially grateful to our project supervisor for the time and guidance given to the design, development and evaluation of CoopSync AI.')
prelim('We thank the Head of the Department of Computer Science and Engineering and the faculty of Inderprastha Engineering College, Ghaziabad, for their encouragement and technical guidance.')
prelim('We also thank the participants who helped us examine the effect of lighting and camera position on attendance records.')
for j,t in enumerate(['Signature    ______________________________','NAME    __________________________________','Roll number    ____________________________']):
 p=par(t,'Reference',14,False,0,13)
 if not j:p.paragraph_format.space_before=Pt(52)
front('DECLARATION','decl')
prelim('I hereby declare that this submission is my own work and that, to the best of my knowledge and belief, it contains no material previously published or written by another person, or material accepted for any other degree or diploma of this university or another institution of higher learning, except where due acknowledgement has been made in the text.')
for t in ['Signature','Name','Roll number','Date']:par(t+'    __________________________','Preliminary',14,False,0,8)
front('ABSTRACT','abs')
prelim('A student may approach the attendance camera several times in one day. CoopSync AI checks the daily roster so a return visit can be confirmed without adding a second record. The trainer starts the camera once and students approach individually.')
prelim('The software compares three images with enrolled samples. At least two matches must agree and none may conflict. Students can also use a temporary QR code and a location reading from their device.')
prelim('One participant matched in nine well-lit scans. A dimmer attempt failed to detect a clear face. Stored samples from three accounts tested sequential processing. The laptop location was too imprecise to accept. A simulated reading demonstrated recovery. A larger classroom trial is needed to measure missed visits and incorrect assignments.')
chapters=['INTRODUCTION','LITERATURE REVIEW','PROPOSED SYSTEM','SOFTWARE REQUIREMENT ANALYSIS','SYSTEM ANALYSIS & DESIGN','IMPLEMENTATION / CORE MODULE','RESULTS / OUTPUTS & TESTING','CONCLUSIONS / RECOMMENDATIONS','REFERENCES','PLAGIARISM','RESEARCH PAPER PUBLICATION','APPENDICES']
titles={'1.1':'Problem definition','1.2':'Background of the project idea','1.3':'Objectives of the proposed system','1.4':'Feasibility study, need and significance','1.5':'Novelty of the project','1.6':'Technical specifications','1.6.1':'Hardware and software requirements','2.1':'Existing systems and research methods','4.1':'Functional requirements','4.1.1':'Use case diagram and shared functions','4.1.2':'Use case descriptions','4.2':'Nonfunctional requirements','4.3':'Major modules and their functions','5.1':'Class design','5.2':'Sequence diagram','5.3':'Activity diagram','5.4':'Data flow diagram','5.5':'Database design','5.5.1':'Entity relationship diagram','5.6':'Gantt chart and PERT network','6.1':'Database fields and data types','6.2':'Algorithms and approaches','6.3':'Implementation of modules and algorithms','7.1':'User interfaces and output screens','7.2':'Web page layouts and screens','7.3':'Test design, steps and criteria','7.4':'Testing process','12.1':'Software and test environment','12.2':'Steps to run the project','12.3':'Code extracts'}
def heading(t):
 if t.startswith('a)'):return '4.1.1'
 if t.startswith('b)'):return '4.1.2'
 k=t.split()[0]
 return '1.6.1' if k=='1.5.1' else k
def index(p,t,n,id,bold=False,size=14,gap=1,indent=0):
 p.paragraph_format.tab_stops.add_tab_stop(Mm(153),TAB.RIGHT);p.paragraph_format.left_indent=Mm(indent)
 p.paragraph_format.space_after=Pt(gap);run(p,t,size,bold);p.add_run('\t');field(p,'PAGEREF '+id+' \\h',n)
def ident(k):return 'sec'+k.replace('.','_')
for j in range(2):
 front('TABLE OF CONTENTS'+(' (CONTINUED)' if j else ''),'contents'+str(j))
 q=par('CHAPTER NO.\tTITLE\tPAGE NO.','Index entry',12,True,0,10)
 q.paragraph_format.tab_stops.add_tab_stop(Mm(50));q.paragraph_format.tab_stops.add_tab_stop(Mm(153),TAB.RIGHT)
 if j==0:
  for t,n,id in [('Abstract','v','abs'),('List of tables','viii','tables'),('List of figures','ix','figures'),('List of symbols and abbreviations','xi','symbols')]:index(par(style='Index entry'),t.upper(),n,id,True,12,3,10)
 for n,items in data.items():
  if (n>=19)!=bool(j):continue
  for typ,t,*rest in items:
   if typ=='chapter':index(par(style='Index entry'),str(t)+'.    '+chapters[t-1],n,'ch'+str(t),True,14,2)
   if typ=='sub' and heading(t) in titles:
    k=heading(t);index(par(style='Index entry'),k+'   '+titles[k],n,ident(k),False,14,1,8 if k.count('.')==1 else 14)
for kind,name,tagid in [('table','TABLES','tables'),('fig','FIGURES','figures')]:
 front('LIST OF '+name,tagid)
 for n,items in data.items():
  for typ,t,*rest in items:
   if typ!=kind:continue
   if kind=='fig' and n==25:front('LIST OF FIGURES (CONTINUED)','figcont')
   text=('Figure ' if kind=='fig' else '')+t
   q=par();index(q,text,n,kind+str(n),False,13,6)
front('LIST OF SYMBOLS AND ABBREVIATIONS','symbols')
for a,b in [('AI','Artificial intelligence'),('API','Application programming interface'),('DFD','Data flow diagram'),('ER','Entity relationship'),('ERP','Enterprise resource planning'),('GPS','Global Positioning System'),('LBPH','Local Binary Patterns Histograms'),('LMS','Learning management system'),('PERT','Program Evaluation and Review Technique'),('QR','Quick response'),('SQL','Structured Query Language'),('UI','User interface'),('d','Distance returned by the face recognizer'),('m','Metres')]:
 p=par(after=6);p.paragraph_format.tab_stops.add_tab_stop(Mm(30));run(p,a,14,True);run(p,'\t'+b)
s=d.add_section(WD_SECTION.NEW_PAGE);setup(s,False)
fixend(d.paragraphs[-1])
data[45]=[data[45][i] for i in [0,1,5,2,3,4,6,7]]
for n,items in data.items():
 start(n!=1,53 if items[0][0]=='chapter' else 1)
 for typ,t,*rest in items:
  if typ=='chapter':
   q=centered('CHAPTER '+str(t),16,True,15);mark(q,'ch'+str(t))
   par(chapters[t-1],'Heading 1',16,True,1,26)
  if typ=='sub':
   k=heading(t)
   if k in titles:
    q=par(k+'  '+titles[k],'Heading 3' if k.count('.')>1 else 'Heading 2',14,True,0,10);mark(q,ident(k))
   else:
    text=re.sub(r'^\d+(?:\.\d+)+\s+','',t)
    par(text,'Reference',14,True,0,9)
   
  if typ=='p':
   if n==45:
    t=t.replace('Face Description with Local Binary Patterns: Application to Face Recognition (2006).','Ahonen, T., Hadid, A. and Pietikäinen, M. (2006). Face Description with Local Binary Patterns: Application to Face Recognition.').replace('Rapid Object Detection Using a Boosted Cascade of Simple Features (2001).','Viola, P. and Jones, M. (2001). Rapid Object Detection Using a Boosted Cascade of Simple Features.')
    par(t,'Reference',14,False,0,12)
   else:
    t=t.replace('This anonymous edition','This edition').replace('The cascade study (2001)','Viola and Jones (2001)').replace('The face description study (2006) compares','Ahonen et al. (2006) compare').replace('The university is identified by its acronym on the cover. The bibliography uses publication titles in place of personal author names.','Check the supervisor details and submission date against the approved title page.')
    par(t,'Normal',14,False,3,8,True)
    if n==49 and 'variance of intensity' in t:
     for x in ['laplacian_var = float(cv2.Laplacian(gray_roi, cv2.CV_64F).var())','is_live = bool(laplacian_var > 45.0)']:
      q=par(x,'Reference',10,False,0,5);q.runs[0].font.name='Courier New'
  if typ=='line':centered(t,12,False,12)
  if typ=='table':
   q=par(t,'Caption',13,True,1,6);mark(q,'table'+str(n))
   rows=rest[0].split('|')
   table=d.add_table(rows=0,cols=2);table.autofit=False;table.style='Table Grid'
   widths=[Mm(55),Mm(100)]
   for col,width in zip(table.columns,widths):col.width=width
   for j,row in enumerate(rows):
    rr=table.add_row();tag(rr._tr.get_or_add_trPr(),'cantSplit')
    if not j:tag(rr._tr.get_or_add_trPr(),'tblHeader')
    for cell,v,width in zip(rr.cells,row.split('~'),widths):
     cell.width=width;q=cell.paragraphs[0];q.style='Tabular';q.paragraph_format.space_before=Pt(3);q.paragraph_format.space_after=Pt(3)
     run(q,v,12,not j)
     if not j:tag(cell._tc.get_or_add_tcPr(),'shd',fill='E8EDF1')
   start(False,9)
  if typ=='fig':
   f=root/'screens'/(shots[n-25][0]+'.png') if n>=25 else root/f'diagram{n}.png'
   im=Image.open(f)
   width=min(435,{9:186,12:194,13:340,14:361,15:321,16:340,17:250,18:128}.get(n,310)*im.width/im.height)
   p=par(style='Reference',align=1,after=7);p.add_run().add_picture(str(f),width=Pt(width));p.paragraph_format.keep_with_next=True
   q=par('Figure '+t,'Caption',13,True,1,9);mark(q,'fig'+str(n))
d.save('output/CoopSync_AI_Launcher_Guide.docx')
