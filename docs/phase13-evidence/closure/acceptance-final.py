import os,subprocess,time,socket,json
from pathlib import Path
root=Path('/home/user/fixnear');scratch=Path('/tmp/fixnear-phase13-closure')
profiles=[('legacy45',['phase4-dashboard','phase5-technician'],{'FIXNEAR_E2E_REAL_DASHBOARD':'1','FIXNEAR_E2E_REAL_TECHNICIAN':'1'},[4,5]),('legacy27',['phase2-homepage','phase7-management','--grep','actual local BFF|@phase7'],{'FIXNEAR_E2E_REAL_CATALOG':'1','FIXNEAR_E2E_PHASE7':'1'},[7]),('matching',['phase8-real-matching','phase9-homepassport'],{'FIXNEAR_E2E_PHASE8':'1','FIXNEAR_E2E_PHASE9':'1'},[8,9]),('media',['phase9-acceptance'],{'FIXNEAR_E2E_PHASE9_CLOSURE':'1'},[9]),('lifecycle',['phase10-lifecycle'],{'FIXNEAR_E2E_PHASE10':'1'},[10]),('notifications',['phase11-notifications'],{'FIXNEAR_E2E_PHASE11':'1'},[11]),('acceptance',['phase12-technician-jobs'],{'FIXNEAR_E2E_PHASE12':'1'},[12])]
results=[]
profiles=[p for p in profiles if p[0]=='acceptance']
for profile,args,flags,phases in profiles:
 db=f'postgresql+psycopg://postgres@/fixnear_test_phase13_closure_acceptance_final?host=/tmp/fixnear-pg-phase13'
 token=str(scratch/f'tokens-{profile}.json');objects=str(scratch/f'objects-{profile}')
 env=os.environ|{'APP_ENV':'test','LOG_LEVEL':'WARNING','FIXNEAR_PHASE6_ISOLATED':'1','FIXNEAR_PHASE6_TOKEN_FILE':token,'DATABASE_URL':db,'FRONTEND_URL':'https://localhost:3443','PYTHONPATH':'backend'}
 if profile not in ['legacy45','legacy27']:env|={'STORAGE_PROVIDER':'local','STORAGE_LOCAL_DIRECTORY':objects,'STORAGE_SCANNER_MODE':'deterministic','STORAGE_DOWNLOAD_SECRET':'local-disposable-phase13-acceptance-only-secret'}
 log=open(scratch/f'logs/api-{profile}.txt','w');api=subprocess.Popen([str(root/'.venv/bin/python'),'-m','uvicorn','tests.support.phase8_server:app','--host','0.0.0.0','--port','8765','--log-level','warning'],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 try:
  for _ in range(150):
   if api.poll() is not None:raise RuntimeError(f'{profile} API exited')
   try:
    with socket.create_connection(('127.0.0.1',8765),timeout=.1):break
   except OSError:time.sleep(.2)
  e=os.environ|flags|{'NODE_EXTRA_CA_CERTS':str(scratch/'tls/ca.pem'),'LD_LIBRARY_PATH':'/tmp/fixnear-phase13/browser-libs/lib','PLAYWRIGHT_JSON_OUTPUT_FILE':str(scratch/f'{profile}.json')}
  for phase in phases:e|={f'FIXNEAR_PHASE{phase}_TOKEN_FILE':token,f'FIXNEAR_PHASE{phase}_DATABASE_URL':db,f'FIXNEAR_PHASE{phase}_OBJECT_DIRECTORY':objects}
  cmd=['npx','playwright','test','-c',str(scratch/('legacy.config.cjs' if profile=='legacy45' else 'acceptance.config.cjs')),*args,'--reporter=list,json','--output',str(scratch/f'results-{profile}')]
  with open(scratch/f'logs/browser-{profile}.txt','w') as out:code=subprocess.run(cmd,cwd=root/'frontend',env=e,stdout=out,stderr=subprocess.STDOUT,timeout=600).returncode
  results.append({'profile':profile,'exit_code':code,'command':cmd});print(profile,code,flush=True)
 finally:
  api.terminate()
  try:api.wait(timeout=15)
  except subprocess.TimeoutExpired:api.kill();api.wait()
  log.close()
 (scratch/'acceptance-final-result.json').write_text(json.dumps(results,indent=2))
