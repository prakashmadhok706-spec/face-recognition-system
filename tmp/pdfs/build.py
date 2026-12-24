from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from PIL import Image
import glob
for n,f in [('T','times'),('B','timesbd'),('I','timesi')]:fm.registerFont(TTFont(n,'C:/Windows/Fonts/'+f+'.ttf'))
W,H=A4
L=105;R=W-63;M=(L+R)/2;A=R-L
c=canvas.Canvas('output/pdf/CoopSync_AI_Mini_Project.pdf',pagesize=A4)
c.setTitle('CoopSync AI | Mini Project Report');c.setAuthor('Department of Computer Science and Engineering')
def line(t,f='T',s=14,g=26):
 global y
 if fm.stringWidth(t,f,s)>A+1:print('wide',t)
 c.setFont(f,s);c.drawCentredString(M,y,t);y-=g
def para(t,g=24,s=14,indent=56):
 global y
 a=Paragraph(t,ParagraphStyle('p',fontName='T',fontSize=s,leading=g,alignment=4,firstLineIndent=indent))
 h=a.wrap(A,900)[1];a.drawOn(c,L,y-h+12);y-=h+13
def sub(t):
 global y
 c.setFont('B',14);c.drawString(L,y,t);y-=32
def page(n,title='',ch=0):
 global y,num
 if n!='i':
  if y<48:print('low',num,y)
  c.showPage()
 num=n;y=H-100
 c.setFont('T',14);c.drawRightString(R,44,str(n))
 if title:
  c.bookmarkPage(str(n));c.addOutlineEntry(title,str(n))
  if ch:y=H-152;line('CHAPTER '+str(ch),'B',16,38)
  line(title,'B',16,53)
def table(title,rows,w=143):
 global y
 line(title,'B',13,20)
 for i,row in enumerate(rows.split('|')):
  a,b=row.split('~');ps=[Paragraph(t,ParagraphStyle('a',fontName='B' if not i else 'T',fontSize=12.5,leading=16)) for t in [a,b]]
  h=max(p.wrap(z-14,500)[1] for p,z in zip(ps,[w,A-w]))+12
  if not i:c.setFillColorRGB(.92,.93,.94);c.rect(L,y-h,A,h,fill=1,stroke=0);c.setFillColorRGB(0,0,0)
  c.setLineWidth(.5);c.rect(L,y-h,A,h);c.line(L+w,y,L+w,y-h)
  for p,x in zip(ps,[L,L+w]):p.drawOn(c,x+7,y-p.height-6)
  y-=h
 y-=29
def fig(k,t,maxh=312):
 global y
 im=Image.open(glob.glob('REPORT_WORKSPACE/FIGURES/fig'+k+'*.png')[0]).convert('RGB')
 from PIL import ImageChops
 im=im.crop(ImageChops.difference(im,Image.new('RGB',im.size,'white')).getbbox())
 r=min(A/im.width,maxh/im.height);h=im.height*r
 c.drawInlineImage(im,M-im.width*r/2,y-h,im.width*r,h);y-=h+22
 line('Figure '+('7.1' if k=='7_8' else k.replace('_','.'))+'  '+t,'I',13,31)
def listing(rows,g=30):
 global y
 for t,n in rows:
  c.setFont('T',14);c.drawString(L,y,t);c.drawRightString(R,y,str(n))
  a=L+fm.stringWidth(t,'T',14)+8
  c.setDash(1,3);c.line(a,y,R-28,y);c.setDash();y-=g
page('i')
line('A Report on','T',16,43)
line('COOPSYNC AI','B',23,29)
line('Face Recognition and Attendance Management','B',17,45)
line('Submitted in partial fulfillment of the requirements for the','T',14)
line('degree of','T',14,30)
line('BACHELOR OF TECHNOLOGY','B',17)
line('in')
line('Computer Science and Engineering','B',16,44)
line('Submitted by','I')
line('________________________________________','T',14,42)
line('Under the supervision of','I')
line('________________________________________','T',14,18)
c.drawImage('tmp/pdfs/logo.png',M-49,y-100,98,98,mask='auto');y-=129
line('INDERPRASTHA ENGINEERING COLLEGE','B',16,21)
line('GHAZIABAD','B',14,32)
line('DR. A. P. J. ABDUL KALAM TECHNICAL UNIVERSITY','B',14,22)
line('LUCKNOW','B',14,36)
line('Month and year of submission  __________________')
page('ii','CERTIFICATE')
para('This is to certify that the project entitled “CoopSync AI: Face Recognition and Attendance Management” has been carried out under my supervision in partial fulfillment of the requirements for the degree of Bachelor of Technology in Computer Science and Engineering at Inderprastha Engineering College, Ghaziabad.',32)
para('To the best of my knowledge, the work presented in this report is original, and the material submitted here has not formed the basis for the award of any other degree or diploma.',32)
y-=42
for t in ['Signature of supervisor','Designation','Department','Date']:sub(t+'    __________________________')
page('iii','ACKNOWLEDGEMENT')
para('We thank our project supervisor for guidance during the design and evaluation of CoopSync AI. The practical question of how a trainer can check a saved attendance record shaped the way we approached the project.',32)
para('We are grateful to the Department of Computer Science and Engineering at Inderprastha Engineering College, Ghaziabad, for supporting this work. We also thank the participants who helped us examine how lighting and camera position affect recognition.',32)
para('Finally, we acknowledge the open-source communities whose work made it possible to combine computer vision, a browser interface and a local database in a single application.',32)
y-=42;sub('Project team signatures  _______________________')
page('iv','DECLARATION')
para('We declare that the work described in “CoopSync AI: Face Recognition and Attendance Management” is our own, except where the contributions of others are acknowledged. To the best of our knowledge, this submission contains no material previously accepted for the award of another degree or diploma.',30)
para('We distinguish observations from live tests, results from stored samples and proposed improvements. We acknowledge the software libraries and research methods on which the implementation depends.',30)
y-=32
for i in range(2):line('_____________________                 _____________________','T',14,62)
line('Signatures of project team members','I',14,56)
sub('Date  __________________      Place  Ghaziabad')
page('v','ABSTRACT')
para('A student who returns to an attendance camera should be able to check whether the first visit was recorded without creating a second entry. CoopSync AI addresses this problem through a continuous webcam mode and a roster that trainers can inspect after scanning.')
para('The trainer starts the camera once. Students approach individually, and the software compares three images with enrolled face samples. At least two images must agree on the identity, and a conflicting match prevents acceptance. The server checks the daily record before saving attendance. A separate check-in method uses a temporary QR code and the location reported by the student’s device.')
para('One enrolled participant completed nine successful scans in a well-lit trial. A dimmer attempt failed to produce a clear detection. Stored images for three accounts were also replayed in sequence. These tests demonstrate different parts of the workflow, but they do not establish accuracy across a class.')
para('The laptop reported location uncertainty above the permitted limit. Simulated readings demonstrated recovery when precision improved. Further work should test a wider range of participants and devices and enforce daily uniqueness in the database.')
chap=['INTRODUCTION','LITERATURE REVIEW','PROPOSED SYSTEM','SOFTWARE REQUIREMENT ANALYSIS','SYSTEM ANALYSIS AND DESIGN','IMPLEMENTATION AND CORE MODULES','RESULTS, OUTPUTS AND TESTING','CONCLUSIONS AND RECOMMENDATIONS','REFERENCES','PLAGIARISM REPORT','RESEARCH PAPER PUBLICATION','APPENDICES']
nums=[1,3,4,5,7,10,12,14,15,16,17,18]
def chapter(i):page(nums[i-1],chap[i-1],i)
page('vi','TABLE OF CONTENTS')
listing([('Declaration','iv'),('Abstract','v'),('List of tables','vii'),('List of figures','viii'),('Symbols and abbreviations','ix')]+[(str(i+1)+'.  '+t.capitalize(),nums[i]) for i,t in enumerate(chap)],32)
page('vii','LIST OF TABLES')
listing([('1.1   Hardware and software requirements',2),('3.1   Decisions during a three-frame scan',4),('4.1   Use cases and acceptance criteria',6),('6.1   Attendance fields and data types',10),('7.1   Test conditions and observations',13),('12.1   Roster reconciliation worksheet',19)],45)
page('viii','LIST OF FIGURES')
listing([('4.1   Roles and use cases',5),('5.1   Conceptual class diagram',7),('5.2   Attendance request sequence',8),('5.3   Training activity diagram',8),('5.4   Data flow between modules',9),('5.5   Logical entity relationships',9),('7.1   Webcam interface schematic',12)],42)
page('ix','SYMBOLS AND ABBREVIATIONS')
for a,b in [('AI','Artificial intelligence'),('API','Application programming interface'),('DFD','Data flow diagram'),('ER','Entity relationship'),('ERP','Enterprise resource planning'),('GPS','Global Positioning System'),('LBPH','Local Binary Patterns Histograms'),('LMS','Learning management system'),('QR','Quick response'),('SQL','Structured Query Language'),('UI','User interface'),('d','Distance returned by the face recognizer'),('m','Metres')]:
 c.setFont('B',14);c.drawString(L,y,a);c.setFont('T',14);c.drawString(L+92,y,b);y-=38
chapter(1)
sub('1.1  Problem definition')
para('A queue forms when a trainer must trigger a separate scan for every student. A second problem arises when a student steps back into view. Counting each camera event as an arrival would inflate the attendance total. Conversely, a missed detection can leave a student absent from the roster even after a visit.')
sub('1.2  Background')
para('The project grew from a face recognition workflow into a training portal. It connects attendance, course enrollment, certificates and placement applications through student accounts. This report concentrates on how the system converts a camera observation into a record that staff can verify.')
sub('1.3  Objectives')
para('The objectives are to process consecutive arrivals without repeated clicks, reject ambiguous matches, check for an existing daily entry and give the trainer a way to investigate exceptions. A separate QR workflow offers an alternative when face scanning is unsuitable.')
page(2)
sub('1.4  Feasibility, need and significance')
para('A laptop camera and a local database allow a small demonstration without specialist capture equipment. The practical constraints are front lighting, the quality of enrollment samples and the ability of a device to report a precise location. A trainer must remain available to resolve missed or disputed entries.')
sub('1.5  Project contribution')
para('The interface separates newly saved records from the daily roster. This distinction gives the trainer a useful way to check a repeated visit. If two enrolled students arrive and the first returns, the expected result is two distinct daily rows, provided neither was marked earlier.')
sub('1.6  Technical specifications')
table('Table 1.1  Hardware and software requirements','Component~Purpose|Computer and webcam~Run the application and capture a single face in even light.|Browser~Display the React interface and request camera or location permission.|Python and FastAPI~Handle requests and validate account access.|OpenCV with contrib~Detect faces and run the LBPH recognizer.|SQLAlchemy and SQLite~Store and query local records.|Node.js and Vite~Build and serve the development interface.')
chapter(2)
sub('2.1  Existing approaches')
para('A manual register allows a teacher to identify a student and correct an error directly. It also requires the teacher to handle every entry. QR check-in shifts the action to the student, but possession of a code alone gives limited evidence about where it was used.')
sub('2.2  Detecting and comparing faces')
para('The cascade method in [1] uses a sequence of visual tests to locate candidate regions efficiently. Locating a face answers the question of where to look. Matching it to a student requires a second step.')
para('The local binary patterns method in [2] describes a face through texture patterns in small regions. Comparing regional histograms preserves information about where those patterns occur. The project uses this approach through OpenCV [3].')
sub('2.3  Design implications')
para('Texture depends on the captured image. A shadow or blurred frame may alter the comparison. Repeated frames allow the system to reject a conflicting result, although consecutive images can share the same lighting error. Independent trials across people and conditions remain necessary.')
chapter(3)
sub('3.1  Proposed workflow')
para('A trainer selects continuous attendance in Face AI. While the view remains active, the browser collects successive groups of three frames. Each group produces a result before the next scan begins. The trainer can stop the loop and refresh the roster.')
table('Table 3.1  Decisions during a three-frame scan','Frame results~Decision|A, A, unclear~Check account A and its daily record.|A, A, B~Reject the conflicting identity.|A, unclear, unclear~Wait for a clearer scan.|Multiple faces~Ask students to approach individually.')
sub('3.2  Alternative check-in')
para('The QR route uses a short-lived token. Its default lifetime is 30 seconds. The device must supply a reading with reported uncertainty no greater than 100 m. A separate distance check uses a 50 m radius around the configured campus point. An imprecise position cannot establish that the student is outside the boundary.')
chapter(4)
sub('4.1  Functional requirements')
para('Staff must be able to enroll a student, associate training images with an account, start and stop scanning and review saved entries. Students must be able to use the QR workflow for their own accounts.')
fig('4_1','Roles and use cases')
para('Figure 4.1 groups related responsibilities. The trainer controls the camera session. The student presents a face or initiates a QR check-in. Staff review the resulting attendance record.')
page(6)
table('Table 4.1  Use cases and acceptance criteria','Use case~Expected outcome|Enroll a student~The trained label resolves to the intended student account.|Scan one student~The trainer sees a result and can locate a matching row after refresh.|Repeat a visit~A student already present retains one daily row in a sequential test.|Stop the camera loop~The system initiates no further automatic scans.|Review an exception~An authorized trainer can review and correct a disputed entry.')
sub('4.2  Nonfunctional requirements')
para('The interface should distinguish a missed detection from a duplicate. Staff should see whether a write succeeded before relying on the count. Camera capture should stop when the scanning view is hidden. Tests should use isolated records and avoid sharing identifiable images.')
sub('4.3  Major modules')
para('Student ERP maintains profiles. Face AI handles enrollment and recognition. QR Attendance checks the token and location. Attendance Roster supports review and export. Course, certificate and employment views use the same account to connect later activities.')
chapter(5)
sub('5.1  Class design')
para('The account provides the link between personal details and attendance events. The recognition service processes image data, while the attendance service decides whether an accepted match should create a new row. Figure 5.1 shows the logical responsibilities of the main components.')
fig('5_1','Conceptual class diagram',240)
para('The diagram groups related operations for explanation. The physical database uses the users table as the parent of attendances. A training label must resolve to a valid account before the server can save an entry.')
page(8)
sub('5.2  Sequence diagram')
fig('5_2','Attendance request sequence',199)
para('The request returns a decision to the browser. The trainer verifies persistence by refreshing the roster after the scan.',21)
sub('5.3  Activity diagram')
fig('5_3','Training activity diagram',208)
para('Training reads enrolled samples, builds the model and makes it available for subsequent recognition requests.',21)
page(9)
sub('5.4  Data flow diagram')
fig('5_4','Data flow between modules',191)
para('The student profile links attendance and course activity to later certificate and employment workflows.',21)
sub('5.5  Database design and ER diagram')
fig('5_5','Logical entity relationships',196)
para('One account can own many dated entries. The daily duplicate check uses the account identifier and date. A session identifier alone does not establish uniqueness.',21)
chapter(6)
sub('6.1  Database implementation')
para('The attendances table stores identity, time, capture method and optional location evidence. The following fields come from the project database model [4]. Numbers in parentheses denote string lengths.')
table('Table 6.1  Attendance fields and data types','Field~Database type and meaning|id, user_id~Integer primary key and integer reference to users.id, respectively.|student_id, student_name~String(50) and String(100), student details.|date, time~String(20) each, formatted day and time.|method, status~String(50) each, capture path and outcome.|confidence~Float, recorded match score.|liveness_verified~Boolean, stored quality flag.|latitude, longitude~Optional floats, reported coordinates.|accuracy, distance~Optional floats, measured in metres.|geofence_status~String(100), location decision.|device_info, session_id~Optional String(200) and String(100).|created_at~DateTime, record creation timestamp.',161)
page(11)
sub('6.2  Recognition algorithm')
para('OpenCV locates a face with a Haar cascade. The recognizer compares a normalized 200 by 200 grayscale face crop with enrolled patterns. A variance of the Laplacian above 45 passes the sharpness test. A clear photograph can also contain sharp edges, so the flag cannot prove physical presence.')
para('For an LBPH distance d, the project converts the result to a display score using Equation (6.1). The score must reach 65. It is a project-specific scale rather than a probability of identity.')
line('Score = min(99, max(35, round(100 - 0.46d, 1)))       (6.1)','I',14,36)
sub('6.3  Continuous attendance')
para('The browser supplies three frames approximately 160 milliseconds apart. The recognition engine looks for agreement and rejects competing identities. A successful result advances to an account lookup and a daily attendance check. Repeated requests from separate devices can still race if both check before either commits.')
sub('6.4  Location processing')
para('The QR workflow can request fresh readings when the first estimate is imprecise. The server uses the Haversine calculation to compare the reported position with the campus coordinates. The radius and reported uncertainty are independent checks.')
chapter(7)
sub('7.1  User interface and outputs')
para('The trainer opens Face AI, enables the webcam and chooses Start continuous attendance. The live result provides immediate feedback. Stop continuous attendance ends the loop. Refresh Roster loads the saved records for comparison.')
c.setFillColorRGB(.07,.12,.2)
c.roundRect(L,y-202,A,202,7,fill=1,stroke=0)
c.setFillColorRGB(1,1,1)
def label(x,z,t,f='Helvetica',s=11):
 c.setFont(f,s);c.drawString(L+x,y-z,t)
label(16,24,'Face AI   /   Continuous attendance','Helvetica-Bold',14)
c.setStrokeColorRGB(.23,.82,.71)
c.rect(L+16,y-149,213,108)
c.circle(L+122,y-82,18)
c.arc(L+85,y-164,L+159,y-107,0,180)
label(249,59,'SCAN RESULT','Helvetica-Bold',10)
label(249,83,'Attendance saved','Helvetica-Bold',14)
label(249,106,'Newly marked     1')
label(249,133,'Ready for next student')
c.roundRect(L+16,y-190,213,27,4)
c.roundRect(L+248,y-190,157,27,4)
label(48,180,'Stop continuous attendance')
label(287,180,'Refresh Roster')
c.setFillColorRGB(0,0,0);c.setStrokeColorRGB(0,0,0)
y-=225
line('Figure 7.1  Webcam interface schematic','I',13,31)
sub('7.2  Screen layout')
para('Figure 7.1 illustrates the preview and status areas using an existing project mock-up. The roster is the point of verification. A successful check requires the expected account, date and attendance status. The counter alone cannot identify an incorrectly matched student.')
page(13)
sub('7.3  Test design and criteria')
para('For a clean roster, present A, then B, then A again. Expect exactly one new row for each account and none for any other account. Keep the participant list separately so that missed visits can be measured.')
table('Table 7.1  Test conditions and observations','Condition~Recorded observation [5]|Well-lit webcam~One volunteer matched in 9 of 9 three-frame scans. All 27 frames matched.|Dim webcam~No clear face was detected in the dimmer attempt.|Stored samples~Three enrolled identities were replayed in sequence to exercise continuous processing.|Later roster review~One earlier entry, zero new marks and no duplicate rows. The expected headcount was unavailable.|Live laptop location~Reported uncertainty of 127 to 146 m exceeded the 100 m limit.|Simulated location~A 146 m reading followed by a 5 m reading demonstrated recovery in a controlled test.')
sub('7.4  Testing process')
para('The project notes also record 57 browser action checks and 34 frontend tests. Browser checks exercise navigation and responses. They cannot establish the error rate of a camera in a classroom. The live GPS success case remains open.')
chapter(8)
sub('8.1  Conclusions')
para('The continuous workflow removes the need for a trainer to initiate every scan. It handles sequential arrivals and allows staff to inspect the result. The single-participant trial demonstrates repeatability under one lighting condition. The dimmer attempt shows that the same setup can fail before identification begins.')
para('An absence of duplicates is only one part of correctness. In the later roster review no new entries appeared. Without an independent attendance list, it was impossible to determine how many participants should have been recorded.')
sub('8.2  Recommendations')
para('First, compare expected and observed identities in a supervised trial. Include repeat visits and people who have no enrolled account. Report wrong identities, missed visits and extra rows separately.')
para('Second, add a database uniqueness rule for the intended attendance period and test concurrent requests. If the institution needs one record per class, define the class session before changing the daily rule. Finally, verify QR check-in on a device capable of supplying a precise live location.')
chapter(9)
sub('9.1  Research and software references')
for t in ['[1]  “Rapid Object Detection Using a Boosted Cascade of Simple Features.” Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition, 2001, Vol. 1, pp. 511-518. DOI 10.1109/CVPR.2001.990517.',
'[2]  “Face Description with Local Binary Patterns: Application to Face Recognition.” IEEE Transactions on Pattern Analysis and Machine Intelligence, Vol. 28, No. 12, 2006, pp. 2037-2041. DOI 10.1109/TPAMI.2006.244.',
'[3]  OpenCV 4.x documentation. Face Recognition with OpenCV. Sections on local binary patterns and histogram comparison. docs.opencv.org/4.x/da/d60/tutorial_face_main.html']:
 para(t,18,14,0);y-=12
sub('9.2  Project materials')
para('[4]  CoopSync AI source distribution. The backend files database.py and face_engine.py define the attendance schema, image quality check and recognition score.',18,14,0)
para('[5]  CoopSync AI project test notes. INTERVIEW_QUESTIONS.txt, questions 17, 24-26 and 37. The associated test programs are browser_check.py and check_continuous.py.',18,14,0)
chapter(10)
sub('10.1  Similarity review status')
para('The project materials do not include a verified similarity report for this edition. A similarity percentage cannot be inferred from the references or the contents of an earlier draft. The institution can record its review below and attach the original result to this chapter.')
y-=24
for t in ['Review platform','Report reference','Date of review','Similarity percentage','Reviewer signature']:sub(t+'    __________________________');y-=16
sub('Review comments')
for i in range(2):line('_____________________________________________________','T',14,38)
chapter(11)
sub('11.1  Publication status')
para('No acceptance letter, publication identifier or conference record was available for this edition. The following research outline describes a possible evaluation of the project. It does not claim submission or publication.')
sub('11.2  Proposed study')
para('The proposed study would compare single-frame recognition with three-frame agreement during sequential classroom attendance. The central question is whether agreement reduces wrong assignments without causing too many missed check-ins.')
para('With participant consent, collect separate enrollment and evaluation samples under varied lighting. Use the same arrival sequences for both methods. Include students who return to the camera and volunteers who are absent from the enrollment set.')
para('Report incorrect assignments, rejected visits, duplicate records and time per decision. Aggregate results by participant so that repeated scans of one person do not dominate the findings.')
chapter(12)
sub('12.1  Software and setup')
para('Use the project’s Python environment and the frontend dependencies. Select an isolated demonstration database and confirm that enrollment labels correspond to the test accounts before enabling the camera.')
sub('12.2  Execution procedure')
for t in ['1.  Run start_coopsync.bat from the repository root. Check the health response at http://127.0.0.1:8000/api/health.',
'2.  Open http://localhost:5173/ and sign in with a trainer account. Record the initial attendance rows for the test date.',
'3.  Open Face AI and grant camera access. Start continuous attendance. Keep the tab visible and present one person at a time.',
'4.  Wait for each result before advancing. Stop the session, refresh the roster and compare each expected entry with the saved rows.',
'5.  For a separate QR trial, use an unmarked test account. Record the reported uncertainty and check-in outcome without retaining exact coordinates in the report.']:para(t,22,14,0)
page(19)
sub('12.3  Code extract')
para('The image quality check in backend/face_engine.py measures the variance of intensity edges in a grayscale crop. The two lines below show the calculation and the decision threshold.')
for t in ['laplacian_var = float(cv2.Laplacian(gray_roi, cv2.CV_64F).var())','is_live = bool(laplacian_var > 45.0)']:
 c.setFont('Courier',10.5);c.drawString(L,y,t);y-=22
y-=14
sub('12.4  Repeatable classroom trial')
para('Use anonymous labels and an empty daily roster. The expected counts below are cumulative. Complete the observation column only after checking the saved records.')
table('Table 12.1  Roster reconciliation worksheet','Arrival~Expected rows and observed result|First visit by A~A = 1, B = 0. Observed  ______________|First visit by B~A = 1, B = 1. Observed  ______________|Return visit by A~A = 1, B = 1. Observed  ______________|Unenrolled visitor~No additional row. Observed  __________')
para('Record any unexpected account separately. A correct total can conceal an error when a missed student and a wrong assignment cancel each other out.')
print('last',y)
c.save()
