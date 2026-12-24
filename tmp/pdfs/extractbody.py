shots=[x.split('|') for x in '''Home|Portal entry and role selection|Select the staff or student route before entering credentials. The two cards lead to different sign-in forms. This distinction matters during a classroom demonstration because a trainer starts the shared camera while the student route serves an individual account.|The browser test opened both roles in separate contexts. A successful entry check requires the selected portal to appear with its own navigation. The public landing screen alone provides no evidence that access to a protected action is authorized.
StudentLogin|Student sign-in|The form accepts the institutional identifier or enrolled email and a password. The screenshot precedes entry of any credentials. Students without an account must contact the institution to complete registration.|After authentication the test waits for the student workspace. A useful negative test would try an inactive test account and confirm that no dashboard data appears. Store any test password outside the report and exclude the browser session from shared recordings.
AdminAnalytics|Institutional analytics|The dashboard gives staff a starting point for checking enrollment and attendance. Its summary values depend on the current database. An isolated installation with one demo student cannot supply a meaningful institutional trend.|The browser test exercised the CSV export and the shortcut to the warning view. A separate data audit would compare the exported rows with a query for the same date and department. A successful download establishes only that an export was produced.
ReviewedERP|Student registration and search|The screenshot shows the registration and search controls without displaying any individual record. Staff must confirm the selected account before starting enrollment. A face model trained with the wrong label can return a consistent match for the wrong person.|The automated scenario created a temporary student, inspected skills and graphs and removed the temporary record. A real enrollment requires permission to collect samples and an independent check that the resulting label maps to the intended account.
AdminFace AI|Camera unavailable and fallback controls|In this browser context the camera was unavailable. The page displayed the simulation state and options to reconnect. The continuous mode control requires a live stream. A demonstration using the built-in sample cannot establish performance of a physical camera.|A trainer should first check camera permission and close any other application using the device. After reconnecting, confirm that the preview changes with the scene. The next image shows the active state in a separate test context.
Loop|Continuous attendance with a synthetic feed|The running application shows Stop continuous attendance and zero newly marked records. Chrome supplied a synthetic video source with no enrolled participant. The control changed state after the test selected Start continuous attendance.|The test stopped the loop after capture. The generic scan instruction in the result panel is also visible. In continuous mode the operator should follow the loop state and wait for each result. This screenshot verifies the control state only.
AdminAttendance Roster|Daily roster and manual review|The roster shows the saved entries and provides staff controls for a manual record and an audit export. The captured state precedes the creation of test attendance. An empty view is meaningful only after checking the active date and filters.|The browser scenario added an entry, edited it, exported the audit data and removed the test record. For a supervised trial, compare the account, day and original method before correcting anything. Keep the correction separate from the automated match count.
StudentQR Check-In|Student QR check-in|The student view accepts a classroom code. During the controlled test a staff session generated a token and a student context submitted it. The screenshot documents the student interface without disclosing a working broadcast token.|The first supplied reading had 146 m uncertainty. A later reading at the test campus had 5 m uncertainty. The test checked the server response after the retry. These supplied values demonstrate software behavior without establishing a successful physical location fix.
AdminProgrammes|Programme scheduling|The schedule distinguishes open, closed and upcoming activities. Capacity and date information help staff decide whether nominations are possible. A full programme requires a different response from one for which registration has yet to open.|The test created a temporary programme, selected each status filter and opened the nomination workflow. A separate capacity test should try two nominations for a final place and confirm that the server cannot exceed the allowed number.
AnonCourses|Course catalogue and categories|The catalogue groups classes by subject and provides syllabus access. The test database replaces instructor details with a generic faculty label. This preserves the actual course layout without printing personal information.|The regression scenario created a course, searched and filtered the list and opened a syllabus. The student scenario also exercised enrollment and the study link. Opening a link does not establish that an external lecture played or that a learner completed the material.
StudentMy Certificates|Student certificate and verification|The test harness supplied a sample certificate so that the download and verification controls could be exercised. Its displayed grade and issue date belong to a demonstration record. The sample is not an academic award.|The browser downloaded a PDF and opened verification. For a real credential, compare the certificate number, course and current record status. A stored PDF may remain accessible after a status change, so the current verification result is important.
AdminEarly Warning AI|Early warning dashboard|Staff can recalculate predictions and review model information. The screen contains a model validation statistic even though the displayed monitoring count is zero. The statistic describes a development evaluation and cannot be interpreted as the fraction of real students correctly classified.|The browser exercised the model controls and intervention workflow. A trainer should examine the source attendance and assessment records before acting on a flag. A missing entry or an incomplete course record may explain a warning.
StudentMy Analytics & Graphs|Student progress dashboard|The personal dashboard places attendance, learning progress and certificate counts together. The demo student has a seeded certificate. The displayed indicators therefore need not follow the order in which an actual student would complete a course.|To investigate a disputed number, identify its time period and compare the underlying events for that account. The institution-wide dashboard can have a different denominator. A percentage for one account should never be substituted for a class rate.
StudentJob Board|Vacancy matching and application|The job board displays a sample vacancy and the proportion of required skills found in the current profile. A student can inspect the description before applying. The visible percentage measures overlap with listed terms and does not predict selection.|The test applied to a vacancy and then withdrew the application. The result to check is the application state for that student and job. A future test should reopen the page and inspect history to confirm that withdrawal survives a new session.
StudentAI Advisor|Student advisory interface|The advisor offers prompts about courses, employment and academic information. The browser test submitted three suggested questions. A rendered response confirms that the interaction completed. Its factual accuracy requires comparison with the underlying records.|When a response mentions course progress or attendance, return to the corresponding screen and check the date and scope. The advisor should help a student find the relevant record. Only the authorized workflow should change it.'''.splitlines()]
from pathlib import Path
import re, math
root=Path('tmp/pdfs')
old=(root/'build.py').read_text(encoding='utf-8-sig').replace('CoopSync_AI_Mini_Project.pdf','../../tmp/pdfs/reconstruct.pdf').replace('if y<48','if y<57').replace('if ch:y=H-152','y=H-152\n  if ch:y=H-152').replace("if title:\n", "if title:\n")
def use(a,b):
 exec(old[old.index(a):old.index(b,old.index(a)+1)],globals())
old=old.replace('g=24,s=14','g=23,s=14').replace('alignment=4','alignment=0 if num==45 else 4')
old=old.replace('The cascade method in [1] uses a sequence of visual tests to locate candidate regions efficiently. Locating a face answers the question of where to look. Matching it to a student requires a second step.', 'The cascade study (2001) describes a sequence of visual tests for locating a face. Matching that region to a student requires a separate comparison.').replace('The local binary patterns method in [2] describes a face through texture patterns in small regions. Comparing regional histograms preserves information about where those patterns occur. The project uses this approach through OpenCV [3].','The face description study (2006) compares local texture histograms. The OpenCV face module uses these regional patterns to distinguish enrolled samples.')
old=old.replace('DR. A. P. J. ABDUL KALAM TECHNICAL UNIVERSITY','AKTU').replace("page('ii','CERTIFICATE')","page('ii','BONAFIDE CERTIFICATE')").replace("for t in ['Signature of supervisor','Designation','Department','Date']:sub(t+'    __________________________')",'''y-=23
line('________________________________','T',14,23)
line('SUPERVISOR','B',14,24)
for t in ['Academic designation','Department','Institute address','Date']:sub(t+'    __________________________')''').replace('Table 12.1  Roster','Table A12.1  Roster').replace("('QR','Quick response')","('PERT','Program Evaluation and Review Technique'),('QR','Quick response')").replace("('AI','Artificial intelligence'),","('AI','Artificial intelligence'),('AKTU','Affiliating technical university, Lucknow'),")
exec(old[:old.index("page('i')")])
old=old.replace("'Designation','Department','Date'","'Academic designation','Department','Institute address','Date'").replace("y-=42\nfor t in ['Signature","y-=10\nfor t in ['Signature")
use("page('i')","page('v',")
page('v','ABSTRACT')
para('An attendance camera may see a student several times. CoopSync AI checks a daily roster so that a return visit need not create a second record. A trainer starts the camera once and students approach individually.',32)
para('The software compares three frames with enrolled face samples. Two matches must agree and no match may conflict. A separate check-in uses a temporary QR code and the location reported by the device.',32)
para('One participant matched in nine well-lit scans. A dimmer attempt failed to detect a clear face. A three-account replay tested sequential processing. These observations cannot establish classroom accuracy. The laptop location was too imprecise for acceptance, although controlled readings demonstrated recovery. A broader field trial should compare each saved record with an independent attendance list.',32)
use('chap=[','nums=[')
nums=[1,4,6,9,12,19,24,43,45,46,47,48]
def chapter(i):page(nums[i-1],chap[i-1],i)
def body(n,title,*ps):
 page(n);sub(title)
 for p in ps:para(p)
def tab(t,r,w=146):table('Table '+t,r,w)
def ink(v):c.setFillColor(v);c.setStrokeColor(v)
navy='#173950';blue='#245b74';pale='#eaf2f5'
def txt(x,z,t,s=11,f='Helvetica',color=navy):
 ink(color);c.setFont(f,s);c.drawCentredString(L+x,y-z,t)
def box(x,z,w,h,t,dark=False):
 ink(blue if dark else pale);c.roundRect(L+x-w/2,y-z-h/2,w,h,4,fill=1,stroke=0)
 parts=t.split('/');size=min(11,(w-10)/max(fm.stringWidth(a,'Helvetica-Bold',1) for a in parts))
 for j,a in enumerate(parts):txt(x,z+4+(j-(len(parts)-1)/2)*14,a,size,'Helvetica-Bold','white' if dark else navy)
def arrow(x,z,a,b):
 ink(blue);c.setLineWidth(1);c.line(L+x,y-z,L+a,y-b)
 ang=math.atan2(b-z,a-x)
 for d in [-.5,.5]:c.line(L+a,y-b,L+a-6*math.cos(ang+d),y-b+6*math.sin(ang+d))
def cap(t,h):
 global y
 ink('black');y-=h+19;line('Figure '+t,'I',13,32)
def flow(t,rows):
 for j,r in enumerate(rows):
  u,v=r.split('~');z=26+j*50;box(115,z,228,40,u,j==0);arrow(229,z,253,z);box(341,z,169,40,v)
  if j:arrow(115,z-30,115,z-20)
 cap(t,z+20)
def rows3(t,rows):
 for i,r in enumerate(rows):
  z=i*57+25
  for j,b in enumerate(r.split('~')):
   box(63+j*151,z,124,44,b,j==0)
   if j:arrow(125+(j-1)*151,z,150+(j-1)*151,z)
 cap(t,z+22)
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

page('viii','LIST OF TABLES')
listing([('1.1   Hardware and software requirements',2),('1.2   Attendance outcomes',3),('2.1   Comparison of attendance methods',5),('3.1   Decisions during a three-frame scan',6),('3.2   Illustrative location decisions',8),('4.1   Use cases and acceptance criteria',10),('4.2   Exception handling',11),('5.1   Estimated task durations in days',18),('6.1   Attendance fields and data types',19),('6.2   Related database records',21),('6.3   Service requests',22),('7.1   Test conditions and observations',40),('7.2   Browser checks by workflow',41),('8.1   Recommended changes and checks',44),('A12.1   Roster reconciliation worksheet',49)],32)
page('ix','LIST OF FIGURES')
listing([('3.1   Portal architecture',7),('4.1   Roles and use cases',9),('5.1   Class responsibilities',12),('5.2   Attendance request sequence',13),('5.3   Recognition activity and rejection paths',14),('5.4   Data flow between modules',15),('5.5   Entity relationships and foreign keys',16),('5.6   Proposed Gantt chart',17),('5.7   Proposed PERT network',18)],39)
para('Figures 3.1 to 5.7 describe the design and the proposed verification schedule. The following page lists the browser screenshots separately so that a reviewer can locate each interface by task.')
page('x','LIST OF FIGURES (CONTINUED)')
listing([('7.'+str(i+1)+'   '+v[1],25+i) for i,v in enumerate(shots)],32)
page('xi','LIST OF SYMBOLS, ABBREVIATIONS')
use("for a,b in [('AI'","chapter(1)")
old=old.replace("table('Table 1.1", "sub(spec[176])"+chr(10)+"table('Table 1.1").replace('A laptop camera and a local database allow a small demonstration without specialist capture equipment. The practical constraints are front lighting, the quality of enrollment samples and the ability of a device to report a precise location. A trainer must remain available to resolve missed or disputed entries.', 'A laptop camera and local database support a small trial. Lighting, enrollment quality and location precision limit performance. Trainers must review disputed visits.')

pages={}
def page(n,*args):
 global num,y,items
 num=n;y=700;items=[];pages[n]=items
def chapter(i):
 page(nums[i-1]);items.append(['chapter',i])
def sub(t):items.append(['sub',t])
def para(t,*a,**kw):items.append(['p',t])
def table(t,r,w=146):items.append(['table',t,r])
def cap(t,h):items.append(['fig',t])
def line(t,*a):items.append(['line',t])
use("chapter(1)" ,"chapter(2)")
body(3,'1.7  Scope and measures of success','A scan, a visit and an attendance row measure different things. A student can remain in view for several scans during one visit. A second visit later that day can produce another correct recognition without adding a row. The daily roster is the record used for reconciliation.')
tab('1.2  Attendance outcomes','Observation~Interpretation|Correct new entry~The expected account gains one present row on the selected day.|Correct repeat~The original row remains and no extra row appears.|Missed visit~An independently observed visitor has no corresponding row.|Wrong assignment~A row appears for a different account, even if the total is correct.|Unverified visit~The evidence is insufficient to decide who approached the camera.')
para('For example, a roster containing A and C has the expected count of two when A and B attend. It still misses B and credits C incorrectly. Evaluation must compare identities as well as totals. The report uses anonymous letters for these examples.')
old=old.replace('in [1]','in the cascade study (2001)').replace('in [2]','in the face description study (2006)').replace('OpenCV [3]','the OpenCV face module').replace('model [4]','model').replace('observation [5]','observation')
use('chapter(2)','chapter(3)')
body(5,'2.4  Comparison of available methods','Each method provides a different kind of evidence. A trainer can observe a visitor directly. A camera compares appearance with samples. A QR request presents a token and a device reading. None of these observations alone resolves every attendance dispute.')
tab('2.1  Comparison of attendance methods','Method~Useful evidence and limitations|Manual register~A trainer can ask a question or resolve an exception. Reviewing each person takes staff time.|Single camera frame~One image supports a quick comparison, but a blink or motion blur can dominate the decision.|Three-frame comparison~Agreement filters isolated errors. Adjacent frames can share a shadow or camera angle.|QR with location~The server checks the session and device position. A coarse estimate can block a legitimate visit.')
sub('2.5  Evaluation gap')
para('An appropriate comparison would present the same recorded visits to both recognition methods. Keep enrollment images out of the evaluation set. Report results by participant and lighting condition, including unsuccessful attempts. A collection of accepted matches alone cannot reveal how often the system refuses a valid student.')
use('chapter(3)','chapter(4)')
body(7,'3.3  Portal architecture','React presents the controls and reads browser devices. FastAPI receives a request, checks its context and calls the relevant service. The server returns a status that the interface can show while the trainer continues scanning.')
rows3('3.1  Portal architecture',['Camera frames~Face service~Trained classifier','QR and position~Session checks~Campus settings','Accepted identity~Attendance service~Daily records','Roster request~Authorized query~Rows for review'])
para('The first two paths supply different evidence to the attendance service. They converge on the same account and date. The final path retrieves stored data independently of the message displayed after a scan.')
sub('3.4  Why the roster matters')
para('A browser may lose its connection after a successful write. A second submission without checking the roster could create uncertainty. The trainer should first reload the records for the correct day, locate the account and compare the method and time.')
body(8,'3.5  Location decisions','The browser can request up to six fresh readings over roughly fifteen seconds. Permission denial ends the attempt. When a device returns a position, the reported error estimates uncertainty around that position. The distance calculation measures separation from the configured campus point.')
tab('3.2  Illustrative location decisions','Error and distance~Outcome with the tested limits|5 m error, 20 m away~The reading meets both location checks. Token and identity checks still apply.|146 m error, 10 m away~The location estimate is too imprecise. Request a better reading.|15 m error, 85 m away~The estimate meets the accuracy limit, but the reported point lies outside the radius.|Permission denied~No reliable location is available for this check-in.')
sub('3.6  Interpreting a refusal')
para('These examples illustrate the decision rules. A trainer should distinguish an expired token from a permission error and from a position outside the radius. Refreshing the code addresses expiry. It cannot improve a device reading. A disputed refusal should be reviewed against independent attendance evidence.')
chapter(4)
use("sub('4.1","fig('4_1'")
sub(spec[182])
rows3('4.1  Roles and use cases',['Trainer~Enroll account~Prepare samples','Trainer~Start scanning~Review roster','Student~Submit QR code~Check status','Student~Join course~View progress'])
para('Enrollment supplies the account that recognition depends on. Both camera and QR submissions require an identity check and a review of the daily entry. Staff can investigate a disputed result without asking the next student to use the previous account.')
page(10)
sub(spec[183])
use("table('Table 4.1","chapter(5)")
body(11,'4.4  Failure handling and acceptance','A refusal should give the operator enough information to choose the next step. Continuing to scan is appropriate when the camera is waiting for someone. It is unhelpful when a trained label has no associated student account.')
tab('4.2  Exception handling','Condition~Operator action and expected evidence|No face in view~Wait for the next arrival. An empty frame must not create a row.|Two faces detected~Clear the camera area and invite one student forward.|Conflicting matches~Ask the visitor to hold still. Check enrollment if the error repeats.|Account missing~Confirm the account mapping and retrain if necessary.|Already present~Inspect the date, previous time and method before making any correction.|Save interrupted~Refresh the roster before retrying. Record the failure if no result can be confirmed.')
para('A trainer should stop the session immediately if a different student receives credit. Preserve the observed result for an authorized review. Never use repeated attempts to conceal a wrong assignment.')
chapter(5)
sub('5.1  Class design')
para('The diagram separates stored objects from the service that processes frames. Each row shows a responsibility and the information that links it to another component.')
rows3('5.1  Class responsibilities',['User/id and role~Account lookup~Attendance/user_id and date','FaceRecognitionEngine~recognize_burst()~Result/ID and score','Course/id and title~CourseEnrollment~Progress/enrollment_id','StudentRiskPrediction~PredictionFeedback~Review/prediction_id'])
para('User.id is the internal key. The public student identifier stored with attendance serves a different purpose. An entry can retain the displayed identifier and still point to the underlying user through user_id. Looking up a user by a display label would risk confusing accounts.')
body(13,'5.2  Sequence diagram','This sequence shows a successful first visit. The application returns early on an ambiguous scan or a prior daily record. The vertical lines distinguish the camera interface, request handler, face engine and database.')
xs=[44,157,270,383]
for x,t in zip(xs,['Browser','FastAPI','Face engine','Database']):
 box(x,18,87,32,t,True);ink(blue);c.setStrokeColor('#bbcbd1');c.line(L+x,y-34,L+x,y-365)
for j,(a,b,t) in enumerate([(0,1,'Send three frames'),(1,2,'Compare faces'),(2,1,'Agreed ID and score'),(1,3,'Resolve account and check date'),(3,1,'No previous entry'),(1,3,'Insert attendance and commit'),(3,1,'Stored row'),(1,0,'Return result')]):
 z=69+j*41;arrow(xs[a],z,xs[b],z);txt((xs[a]+xs[b])/2,z-7,t,10)
cap('5.2  Attendance request sequence',366)
para('After a successful response the browser can begin another cycle. If the response is lost, the operator should compare the saved entry with the expected account before repeating the request.')
body(14,'5.3  Recognition activity','Follow the central path when a check succeeds. The right column shows the alternative outcome. Sharpness and score apply to each image before agreement is evaluated across the burst.')
flow('5.3  Recognition activity and rejection paths',['Acquire three frames~All frames empty: wait','Check face count per image~Multiple faces: reject burst','Sharpness above 45?~No: exclude weak frame','Score at least 65 and valid label?~No: exclude failed match','Two or more accepted matches?~No: retry','One distinct accepted identity?~No: reject conflict','Account valid and new today?~Missing or repeat: no insert','Save and confirm attendance~Write failed: review roster'])
para('The implementation keeps the lowest score among agreeing successful frames. Two scores of 78 and 71 therefore return 71. A third successful match for another account invalidates the decision even if the first two scores are higher.')
body(15,'5.4  Data flow diagram','Each row follows information from its source through a process to a destination. The face classifier contains learned comparisons. The attendance database contains the events accepted by the application. A classifier label on its own does not prove that an attendance row exists.')
rows3('5.4  Data flow between modules',['Sample images~Train LBPH~Classifier file','Image burst~Compare patterns~Candidate identity','Token and position~Validate session~QR decision','Identity and date~Record attendance~Attendance rows','Progress records~Check completion~Certificate record','Skills and vacancy~Compare terms~Match score'])
para('Training and attendance use different data paths. Updating an account does not automatically repair an older set of samples. Staff must confirm the mapping after retraining. The learning and recruitment paths share account data but produce separate records.')
body(16,'5.5  Database relationships','Read each row from the parent key on the left to the dependent table on the right. The centre column gives the foreign key in the child table. A single user may have multiple attendance events across different dates.')
sub(spec[192])
rows3('5.5  Entity relationships and foreign keys',['users.id~user_id~attendances','users.id~student_id~course_enrollments','courses.id~course_id~course_enrollments','course_enrollments.id~enrollment_id~course_module_progress','users.id~user_id~certificates','jobs.id~job_id~job_applications','users.id~user_id~job_applications'])
para('Join enrollments to users through the integer student_id key. Attendance uses user_id for that relationship. Its student_id field is a string.')
body(17,'5.6  Gantt chart','This proposed twelve-day verification plan provides a reproducible schedule for a future iteration. It does not reconstruct historical work dates. The bars indicate active working days. Two workstreams can proceed once the demonstration environment is ready.')
tasks=['A  Prepare demo data','B  Check recognition','C  Check QR and location','D  Integrate workflows','E  Reconcile the roster','F  Prepare evidence']
for j in range(12):txt(173+j*21,18,str(j+1),10)
for i,(a,b) in enumerate([(1,2),(3,6),(3,5),(7,8),(9,10),(11,12)]):
 z=49+i*40;ink(navy);c.setFont('Helvetica',11);c.drawString(L,y-z,tasks[i]);ink(pale);c.rect(L+162,y-z-5,252,18,fill=1,stroke=0);ink(blue);c.rect(L+162+(a-1)*21,y-z-5,21*(b-a+1),18,fill=1,stroke=0)
cap('5.6  Proposed Gantt chart',266)
para('Allocate the first two days to creating disposable accounts and an independent attendance list. Check recognition and QR separately before integration. Reserve the final four days for reconciling records, documenting failures and preparing anonymous evidence.')
para('A live location failure should be recorded as an unresolved outcome. The schedule does not justify changing a threshold to obtain a pass.')
body(18,'5.7  PERT network','The proposed plan uses optimistic, most likely and pessimistic durations. Expected time equals the sum of the optimistic estimate, four times the most likely estimate and the pessimistic estimate, divided by six.')
tab('5.1  Estimated task durations in days','Task~Optimistic / likely / pessimistic and mean|A   Setup~1 / 2 / 3 gives 2 days|B   Recognition~2 / 4 / 6 gives 4 days|C   QR location~1 / 3 / 5 gives 3 days|D   Integration~1 / 2 / 3 gives 2 days|E   Review~1 / 2 / 3 gives 2 days|F   Evidence~1 / 2 / 3 gives 2 days')
for a,b,u,v in [(58,60,102,20),(58,60,102,100),(158,20,194,60),(158,100,194,60),(250,60,282,60),(338,60,370,60)]:arrow(a,b,u,v)
for i,(x,z) in enumerate([(30,60),(130,20),(130,100),(222,60),(310,60),(398,60)]):box(x,z,56,32,'ABCDEF'[i]+'  '+str([2,4,3,2,2,2][i])+' d',i!=2)
cap('5.7  Proposed PERT network',120)
para('A, B, D, E and F form the critical path of twelve working days. Task C has one day of slack. Integration waits for both B and C, so a two-day delay to C would move completion to day thirteen.')
use('chapter(6)','page(11)')
page(20)
use("sub('6.2","chapter(7)")
body(21,'6.5  Learning and placement records','The enrollment table records a relationship between a learner and a course. A course can be visible to many accounts while each learner has an independent completion status. This distinction matters when a certificate is requested.')
tab('6.2  Related database records','Record~Fields used by the workflow|User~id is an integer. student_id is an external string. role determines the account type.|Course~title and trainer_name are strings. modules_count is an integer.|CourseEnrollment~student_id and course_id are integers. progress_percentage is a float. enrollment_status is a string.|Certificate~user_id identifies the recipient. course_id is an optional integer reference.|JobApplication~job_id and user_id link the application. match_score is an integer. status_history_json stores text.')
para('A completed course requires the learner’s enrollment to be marked Completed with 100 percent progress before certificate generation. The existence of a sample certificate in the test database should never be taken as proof that the learner completed a real course.')
body(22,'6.6  Service boundaries','The client connects to FastAPI through a configured base address. For an isolated test the built interface and the API share one temporary server. The normal development setup uses separate frontend and backend ports.')
tab('6.3  Service requests','Operation~Request and expected response|Health check~GET /api/health checks whether the backend responds.|Webcam recognition~POST /api/attendance/face-recognize submits the captured images and returns a recognition decision.|QR verification~POST /api/attendance/qr/verify submits the token and the device reading for validation.|Roster refresh~GET /api/attendance/logs retrieves the stored records for review.')
sub('6.7  Handling a failed response')
para('When a service returns an error, the client should preserve the operator’s ability to retry and explain the failure. A previous course screen tried to filter a value that was not an array. A useful regression check opens Courses, changes a filter and confirms that a syllabus remains accessible.')
body(23,'6.8  Prediction and feedback','The risk workflow uses information such as attendance, assessment scores, course completion and skills. The project compares logistic regression and a random forest. The recorded development experiment used 400 synthetic examples, a stratified 75/25 split and five-fold evaluation. Those examples do not establish accuracy for a real intake.')
para('A prediction and a student are separate records. When staff give feedback, the request must identify the prediction being reviewed. An earlier implementation supplied the user identifier in its place. A missing prediction could then produce an error even though the interface suggested success.')
sub('6.9  Matching skills to vacancies')
para('The employment module normalizes required skill terms, checks for occurrences in a profile and converts the matched fraction to a rounded percentage. For three required terms with two matches the display is approximately 67 percent.')
para('A partial word can occur inside an unrelated term. A student may also describe a skill using a synonym that the comparison misses. Reviewers should inspect the actual profile and job requirements before using a score to guide an application.')
chapter(7)
sub('7.1  Capture method')
para('The screenshots show the project running in Chrome. The test harness built the frontend and started a temporary FastAPI instance with a disposable SQLite database. Generic accounts represent the staff and student roles. The course view uses a generic faculty label. The Student ERP view omits individual records.')
para('Each image records a particular moment. The browser checks performed actions between captures, including adding and removing temporary data. A count on one screen may therefore differ from a later view. The seeded certificate is a test fixture.')
para('The continuous attendance example uses a browser test video source. It illustrates the active controls without showing a person. The QR and location test uses supplied coordinates. Live webcam and laptop observations are reported separately in Table 7.1.')
sub('Reading the screens')
para('The text below each figure identifies a specific task and the result to inspect. Product labels inside a screenshot describe the interface. They do not establish resistance to impersonation or the accuracy of a prediction.')
for j,(file,title,a,b) in enumerate(shots):
 page(25+j)
 if not j:sub('7.2  Portal screens')
 sub(title)
 path=root/'screens'/(file+'.png')
 w,h=Image.open(path).size
 c.drawImage(str(path),L,y-A*h/w,A,A*h/w)
 cap('7.'+str(j+1)+'  '+title,A*h/w)
 para(a,23);para(b,23)
page(40)
use("sub('7.3","chapter(8)")
body(41,'7.5  Browser verification','The screenshot run completed 57 action checks with zero reported failures. The project test script opened eleven staff views and ten student views. The table groups individual actions by purpose. The rows are examples from the run, not independent participant trials.')
tab('7.2  Browser checks by workflow','Workflow~Actions completed in the isolated run|Attendance~Manual mark, edit, audit export, removal and roster refresh.|Face controls~Simulation, training request and enrollment options. A separate capture checked the active continuous controls.|QR and location~Refresh, view switching and student verification with controlled location readings.|Curriculum~Course creation, filtering, enrollment, syllabus and study link.|Certificates and jobs~Sample PDF download, verification, application and withdrawal.|Support~Model selection, intervention workflow and suggested advisor prompts.')
para('The script reported no failures for these scenarios. It did not exercise every possible input, device, role or simultaneous request. A separate physical trial is still required for claims about camera performance or location accuracy.')
body(42,'7.6  Field acceptance protocol','Use a test roster with an independent observer. Ask each consenting participant to approach once, then invite a subset to return. Record the expected account and the order of visits separately from the system. Include an unenrolled volunteer and a two-person approach to test refusal behavior.')
sub('7.6.1  Camera trial')
para('Repeat the sequence under even light, backlighting and moderate movement. Record whether the system detected a face, accepted an identity and inserted a row. A rejected frame, a failed account lookup and a duplicate decision require different remedies.')
sub('7.6.2  Location trial')
para('Use a reachable deployment with location permission on the test device. Record the reported accuracy and the distance category at an approved point inside the boundary. Repeat outside the radius and with permission denied. Avoid retaining exact participant coordinates in the report.')
sub('7.6.3  Acceptance decision')
para('Stop if a wrong account receives attendance. Compare the independent list and saved rows after each condition. Report unresolved cases separately. This protocol is a proposed field test and has no invented pass results.')
use('chapter(8)','chapter(9)')
body(44,'8.3  Improvement priorities','The most important changes are those that prevent credit being assigned to the wrong account and preserve a reliable record when a request is repeated. Evaluate each change with a specific test before rollout.')
tab('8.1  Recommended changes and checks','Proposed change~Evidence required before acceptance|Database uniqueness~Submit the same account and date concurrently. Confirm one committed row and one clear repeat response.|Enrollment review~Compare trained labels against active accounts and flag missing mappings before opening a session.|Camera quality guidance~Test several lighting conditions. Count wrong assignments and refusals separately.|Location guidance~Show permission errors, poor accuracy and an outside position as distinct conditions.|Feedback verification~Use a prediction identifier that differs from the user identifier and confirm the intended record changes.')
para('A switch from daily to class-based attendance would change the meaning of a repeat. Decide the attendance period with teaching staff before introducing a uniqueness constraint and migrating historical entries.')
chapter(9)
sub('9.1  Research and project sources')
for item in ['CoopSync AI. Application source and database schema. Project files backend/database.py, backend/face_engine.py and the frontend attendance views. Primary source for the implementation and diagrams.',
'CoopSync AI. Browser test harness and continuous attendance checks. Project files browser_check.py and check_continuous.py. The portal screenshots were captured from the local test instance.',
'CoopSync AI. Project interview and evaluation notes. Questions 17, 24 to 26 and 37 document earlier webcam, location and frontend observations.',
'Face Description with Local Binary Patterns: Application to Face Recognition (2006). IEEE Transactions on Pattern Analysis and Machine Intelligence, 28(12), 2037-2041. DOI 10.1109/TPAMI.2006.244.',
'OpenCV. Face Recognition with OpenCV. Local binary patterns and histogram comparison. docs.opencv.org/4.x/da/d60/tutorial_face_main.html.',
'Rapid Object Detection Using a Boosted Cascade of Simple Features (2001). IEEE Conference on Computer Vision and Pattern Recognition, Vol. 1, 511-518. DOI 10.1109/CVPR.2001.990517.']:
 para(item,17,14,0)
use('chapter(10)','page(19)')
page(49)
use("sub('12.3","print('last'")
body(50,'12.5  Test commands','The following commands assume the repository root is the working directory on Windows. Use an environment with the project dependencies, Chrome and the browser testing package installed. The normal launcher uses the configured application database.')
sub('12.5.1  Browser scenarios')
line(r'.venv\Scripts\python.exe CoopSyncAI\browser_check.py','Courier',11,33)
para('The test creates a temporary working directory, builds the frontend, starts a local server and supplies test accounts. Review the final action count and each failure message. Repeating the command in a different environment may expose missing dependencies or browser permission issues.')
sub('12.5.2  Frontend tests')
line(r'cd CoopSyncAI\frontend','Courier',11,21)
line('npm.cmd test','Courier',11,31)
para('Run the frontend suite from the directory containing its package manifest. Record the number of tests, skipped cases and failures. A passing component test does not establish successful hardware access.')
sub('12.5.3  Continuous mode')
para('The separate check_continuous.py script accepts enrolled sample identifiers for a replay. Its webcam option requires an authorized participant. Label the two modes separately in the test record.')
body(51,'12.6  Submission checklist','This anonymous edition contains the project report, test evidence, source references and a reproducible evaluation plan. The cover and certification fields are intentionally unsigned. The university is identified by its acronym on the cover. The bibliography uses publication titles in place of personal author names.')
sub('12.6.1  Academic verification')
para('Confirm the applicable semester, submission date and required binding with the department. Obtain the supervisor’s approval before treating the certificate as signed. Attach the institution’s similarity report to Chapter 10 if required. Add publication evidence only if a genuine record is available.')
sub('12.6.2  Evidence review')
para('Keep the browser test log with the report. If further live trials are conducted, attach an anonymous reconciliation sheet and identify the devices, lighting conditions and number of participants. Distinguish supplied positions from real location readings.')
sub('12.6.3  Final print review')
para('Print at actual size on A4 paper. Check the left binding margin and the readability of screenshot labels. Use the digital PDF to enlarge interface details. Confirm that all supplementary material is free of personal identifiers before sharing this edition.')
print('last',y)
json.dump([pages,shots],open(root/'reflow.json','w'))
