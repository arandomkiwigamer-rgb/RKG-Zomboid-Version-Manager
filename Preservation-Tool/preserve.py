import argparse, csv, hashlib, json, os, re, shutil, sqlite3, subprocess, time, urllib.parse, urllib.request, getpass
from pathlib import Path
APP=108600
VERSION='41.78.21'
API='https://api.steampowered.com/IPublishedFileService/QueryFiles/v1/'
def db_open(root):
 d=sqlite3.connect(root/'catalog.sqlite'); d.executescript('''PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, title TEXT, compatibility TEXT, metadata TEXT, status TEXT DEFAULT 'pending', attempts INTEGER DEFAULT 0, error TEXT, archive TEXT); CREATE TABLE IF NOT EXISTS state(k TEXT PRIMARY KEY,v TEXT);'''); return d

def classify(m):
 tags={str(t.get('tag','')).lower().strip() for t in m.get('tags',[])}
 return 'B41-tagged' if 'build 41' in tags else 'B42-tagged-unconfirmed' if 'build 42' in tags else 'unknown'
def add(d,m):
 i=str(m['publishedfileid']); assert re.fullmatch(r'\d+',i)
 d.execute('INSERT INTO items(id,title,compatibility,metadata) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title,compatibility=excluded.compatibility,metadata=excluded.metadata',(i,m.get('title',''),classify(m),json.dumps(m)))
 for child in m.get('children',[]):
  c=str(child.get('publishedfileid',''))
  if re.fullmatch(r'\d+',c): d.execute('INSERT OR IGNORE INTO items(id,title,compatibility,metadata) VALUES(?,?,?,?)',(c,'','dependency','{}'))
def discover(d,key,limit,delay):
 cursor=(d.execute("SELECT v FROM state WHERE k='cursor'").fetchone() or ('*',))[0]
 if cursor=='DONE': print('Discovery complete; use refresh to rescan.'); return
 for _ in range(limit):
  params=dict(key=key,query_type=1,page=1,cursor=cursor,numperpage=100,appid=APP,return_tags='true',return_children='true',return_details='true')
  for attempt in range(5):
   try:
    with urllib.request.urlopen(API+'?'+urllib.parse.urlencode(params),timeout=60) as f: result=json.load(f)['response']
    break
   except Exception as e:
    if attempt==4: raise RuntimeError('Steam API failed: '+type(e).__name__) from None
    time.sleep(max(delay,2**attempt))
  rows=result.get('publishedfiledetails',[]); nxt=result.get('next_cursor'); total=result.get('total')
  if not rows and total is None: raise RuntimeError('Unexpected API response')
  if rows and (not nxt or nxt==cursor): raise RuntimeError('Pagination did not advance; checkpoint retained')
  with d:
   for m in rows: add(d,m)
   cursor=nxt if rows else 'DONE'; d.execute("INSERT OR REPLACE INTO state VALUES('cursor',?)",(cursor,))
  print('Discovered:',d.execute('SELECT count(*) FROM items').fetchone()[0], 'reported total:',total,flush=True)
  if cursor=='DONE': break
  time.sleep(delay)
def manifest(folder):
 out=[]
 for p in sorted(folder.rglob('*')):
  if p.is_symlink(): raise ValueError('Unexpected symlink')
  if p.is_file():
   h=hashlib.sha256()
   with p.open('rb') as f:
    for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
   out.append({'path':p.relative_to(folder).as_posix(),'size':p.stat().st_size,'sha256':h.hexdigest()})
 if not out: raise ValueError('Empty content')
 return out
def snapshot(src,dest):
 expected=manifest(src); dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists():
  if manifest(dest/'files')!=expected: raise RuntimeError('Existing archive differs; no overwrite')
  return
 temp=dest.with_name(dest.name+'.partial')
 if temp.exists(): shutil.rmtree(temp)
 shutil.copytree(src,temp/'files'); actual=manifest(temp/'files')
 if actual!=expected: raise RuntimeError('Copy verification failed')
 (temp/'manifest.json').write_text(json.dumps(actual,indent=2),encoding='utf8'); temp.rename(dest)
def space(root,minimum,estimate=0):
 if shutil.disk_usage(root).free < minimum*1024**3+2*estimate: raise RuntimeError('Insufficient free disk space; stopped before next download')
def steam(root,exe,login,commands):
 if not re.fullmatch(r'[A-Za-z0-9_]+',login): raise ValueError('Invalid Steam login')
 # Password and Steam Guard entered in SteamCMD itself, never stored by this utility.
 args=[str(exe),'+@ShutdownOnFailedCommand','1','+@NoPromptForPassword','0',*commands[:commands.index('+login')],'+login',login,*commands[commands.index('+login')+1:],'+quit']
 print('SteamCMD may request password / Steam Guard. Review its output.',flush=True)
 with (root/'steamcmd.log').open('a',encoding='utf8') as log:
  r=subprocess.Popen(args,cwd=exe.parent,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
  success=False
  try:
   for line in r.stdout:
    print(line,end='',flush=True); log.write(line); log.flush()
    if '+workshop_download_item' in commands:
     i=commands[commands.index('+workshop_download_item')+2]
     if re.search(r'Success\. Downloaded item '+i+r'\b',line,re.I): success=True
    elif '+app_update' in commands:
     i=commands[commands.index('+app_update')+1]
     if re.search(r'Success! App [\'"]?'+i+r'[\'"]? fully installed',line,re.I): success=True
  except BaseException:
   r.terminate(); r.wait(); raise
  r.wait()
  if r.returncode or not success: raise RuntimeError('SteamCMD success not confirmed; inspect steamcmd.log')
def download(d,root,exe,login,limit,delay,minimum):
 rows=d.execute("SELECT id,metadata FROM items WHERE status!='saved' ORDER BY CASE compatibility WHEN 'B41-tagged' THEN 0 WHEN 'dependency' THEN 1 ELSE 2 END,attempts,id LIMIT ?",(limit,)).fetchall()
 for i,raw in rows:
  m=json.loads(raw); space(root,minimum,int(m.get('file_size') or 0)); src=exe.parent/'steamapps'/'workshop'/'content'/str(APP)/i
  with d: d.execute("UPDATE items SET status='running',attempts=attempts+1 WHERE id=?",(i,))
  try:
   steam(root,exe,login,['+login','+workshop_download_item',str(APP),i,'validate'])
   # SteamCMD may report errors with exit zero; require nonempty content. Existing cache is not proof of freshness.
   if not src.is_dir(): raise RuntimeError('Workshop content directory not found')
   files=manifest(src); fingerprint=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()[:24]; dest=root/'mods'/i/fingerprint
   space(root,minimum,sum(p['size'] for p in files)//2); snapshot(src,dest)
   with d: d.execute("UPDATE items SET status='saved',error=NULL,archive=? WHERE id=?",(str(dest.relative_to(root)),i))
   print('Preserved',i,flush=True)
  except Exception as e:
   with d: d.execute("UPDATE items SET status='failed',error=? WHERE id=?",(str(e),i))
   print('Failed',i,e,flush=True)
  time.sleep(delay)
def main():
 p=argparse.ArgumentParser(); p.add_argument('--root',required=True,type=Path); p.add_argument('--login',default='anonymous'); p.add_argument('--delay',type=float,default=3); p.add_argument('--min-free-gib',type=int,default=20); p.add_argument('--limit',type=int,default=10); p.add_argument('--approve-download',action='store_true'); p.add_argument('--branch',choices=['legacy41','legacy41backup'],default='legacy41backup'); p.add_argument('action',choices=['discover','refresh','status','export','seed','download','client','server','verify','import']); p.add_argument('value',nargs='?'); a=p.parse_args(); root=a.root.resolve(); protected=Path(r'C:\Users\Admin\RKG_Zomboid').resolve()
 if root==protected or protected in root.parents or root in protected.parents: p.error('Choose independent archive directory')
 if a.limit<1 or a.delay<1 or a.min_free_gib<1: p.error('Invalid limits')
 root.mkdir(parents=True,exist_ok=True); d=db_open(root); exe=root/'steamcmd'/'steamcmd.exe'
 if a.action=='discover': discover(d,os.environ.get('STEAM_WEB_API_KEY') or getpass.getpass('Steam Web API key: '),a.limit,a.delay)
 elif a.action=='refresh':
  with d: d.execute("DELETE FROM state WHERE k='cursor'")
 elif a.action=='seed':
  with d:
   for i in Path(a.value).read_text().split(): add(d,{'publishedfileid':i})
 elif a.action=='status':
  print(d.execute('SELECT status,count(*) FROM items GROUP BY status').fetchall()); print('Free GiB:',round(shutil.disk_usage(root).free/1024**3,2))
 elif a.action=='export':
  c=d.execute('SELECT * FROM items'); path=root/'catalog.csv'
  with path.open('w',newline='',encoding='utf-8-sig') as f:
   w=csv.writer(f); w.writerow([x[0] for x in c.description]); w.writerows(c)
  print(path)
 elif a.action=='verify':
  bad=0
  for m in root.glob('**/manifest.json'):
   if not (m.parent/'files').is_dir(): continue
   if manifest(m.parent/'files')!=json.loads(m.read_text()): print('Mismatch',m); bad+=1
  if bad: raise SystemExit(1)
  print('Verification complete')
 elif a.action=='import':
  src=Path(a.value).resolve(); assert re.fullmatch(r'\d+',src.name); dest=root/'mods'/src.name/('local-'+hashlib.sha256(json.dumps(manifest(src)).encode()).hexdigest()[:24]); snapshot(src,dest)
  with d: add(d,{'publishedfileid':src.name}); d.execute("UPDATE items SET status='saved',archive=? WHERE id=?",(str(dest.relative_to(root)),src.name))
 else:
  if not a.approve_download: p.error('Download requires --approve-download; limit applies to mods only')
  if not exe.is_file(): p.error('Install separate SteamCMD in '+str(exe.parent))
  space(root,a.min_free_gib)
  if a.action=='download': download(d,root,exe,a.login,a.limit,a.delay,a.min_free_gib)
  else:
   app=APP if a.action=='client' else 380870; stage=root/'staging'/a.action; stage.mkdir(parents=True,exist_ok=True)
   cmd=['+force_install_dir',str(stage),'+login','+app_update',str(app),'-beta',a.branch]
   if a.branch=='legacy41backup': cmd+=['-betapassword','UseAtOwnRisk']
   steam(root,exe,a.login,cmd+['validate']); snapshot(stage,root/'games'/a.action/(a.branch+'-unverified')); print('Archived candidate; manually confirm game version before use.')
if __name__=='__main__': main()
