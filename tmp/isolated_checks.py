import tempfile,shutil,subprocess,os,sys
from pathlib import Path
with tempfile.TemporaryDirectory(dir=Path('tmp').resolve()) as tmp:
 root=Path(tmp)
 app=root/'CoopSyncAI/backend'
 shutil.copytree('CoopSyncAI/backend',app,ignore=shutil.ignore_patterns('*.db*','.env','*.log','certificates','__pycache__','*.pkl'))
 for f in ['train.py','requirements.txt']:
  shutil.copy(f,root/f)
 env=dict(os.environ,DATABASE_URL='sqlite:///'+(root/'qa.db').as_posix(),APP_ENV='development',DATA_DIR=str(root/'data'),STORAGE_ROOT=tmp,PYTHONUTF8='1')

 for sid in ['303','111','112']:
  dest=root/'dataset'/sid
  dest.mkdir(parents=True)
  for sample in sorted((Path('dataset')/sid).glob('*.jpg'))[:12]:shutil.copy(sample,dest)
 (root/'data').mkdir()
 shutil.copyfile('data/classifier.xml',root/'data/classifier.xml')
 seed='''from database import init_db,SessionLocal,User
init_db()
with SessionLocal() as db:
 for role,sid in [('admin','A099'),('student','5025088')]:
  db.add(User(name='QA '+role,student_id=sid,role=role,email=role+'@example.test',password_hash='!'))
 db.commit()
'''
 for name,cmd in [('analytics',['-m','pytest','-q','test_phase4_business_logic.py','--tb=short']),('seed',['-c',seed]),('enroll',['-m','pytest','-q','test_face_enrollment_retrain.py','--tb=short'])]:
  with open('tmp/current-'+name+'.log','w') as log:
   print(name,subprocess.call([sys.executable]+cmd,env=env,cwd=app,stdout=log,stderr=subprocess.STDOUT),flush=True)
