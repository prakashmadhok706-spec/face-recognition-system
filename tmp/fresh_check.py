import tempfile,shutil,subprocess,os,sys
from pathlib import Path
with tempfile.TemporaryDirectory(dir=Path('tmp').resolve()) as tmp:
 root=Path(tmp)
 app=root/'CoopSyncAI/backend'
 shutil.copytree('CoopSyncAI/backend',app,ignore=shutil.ignore_patterns('*.db*','.env','*.log','certificates','__pycache__','*.pkl'))
 for f in ['train.py','requirements.txt']:
  shutil.copy(f,root/f)
 env=dict(os.environ,DATABASE_URL='sqlite:///'+(root/'qa.db').as_posix(),APP_ENV='development',DATA_DIR=str(root/'data'),STORAGE_ROOT=tmp,PYTHONUTF8='1')

 env.pop('DATABASE_URL')
 assert (app/'.no_demo_catalog').exists() and not (app/'coopsync.db').exists()
 code='''from main import app
from fastapi.testclient import TestClient
import secrets
from database import SessionLocal,User,Course,Job
c=TestClient(app)
with SessionLocal() as db:
 assert not any(db.query(t).count() for t in [User,Course,Job])
password=secrets.token_urlsafe(18)
r=c.post('/api/auth/register',json=dict(name='Test Admin',email='fresh@example.test',password=password,role='admin'))
print('register',r.status_code)
assert r.is_success
r=c.post('/api/auth/login',json=dict(email_or_id='fresh@example.test',password=password))
print('login',r.status_code)
h={'Authorization':'Bearer '+r.json()['access_token']}
for endpoint in ['analytics','attendance/logs','courses','jobs']:
 r=c.get('/api/'+endpoint,headers=h)
 print(endpoint,r.status_code)
 assert r.is_success
'''
 subprocess.run([sys.executable,'-c',code],env=env,cwd=app,check=True)
