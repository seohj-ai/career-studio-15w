from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from operations import content, conn
def cli(db,*args,ok=True):
    p=subprocess.run([sys.executable,"operations.py","--db",str(db),*map(str,args)],capture_output=True,text=True)
    assert (p.returncode==0)==ok, p.stderr
    return p.stdout.strip()
with tempfile.TemporaryDirectory() as d:
    p=Path(d); db=p/'ops.sqlite3'
    cli(db,'init')
    assert len(content(db)['weeks'])==15
    live_local=cli(db,'add-notice','가상 로컬 공지','로컬 운영판에서만 확인합니다.')
    cli(db,'set-state',live_local,'live')
    draft=cli(db,'add-notice','가상 초안','표시되지 않습니다.','--audience','public')
    pub=cli(db,'add-notice','가상 공개 공지','공개 스냅샷에 표시됩니다.','--audience','public')
    cli(db,'set-state',pub,'live')
    cli(db,'set-lms','https://example.edu/canvas','--audience','local')
    cli(db,'set-lms','http://example.edu',ok=False)
    assert set(x['id'] for x in content(db)['notices'])=={int(live_local),int(pub)}
    assert content(db)['lms']=='https://example.edu/canvas'
    cli(db,'export-public',p/'ops.json')
    j=json.loads((p/'ops.json').read_text())
    assert [x['id'] for x in j['notices']]==[int(pub)]
    assert not j['lms'] and not any(x['id']==int(draft) for x in j['notices'])
    cli(db,'set-state',pub,'archived')
    assert not content(db,True)['notices']
    b=p/'backup.sqlite3'
    cli(db,'backup',b)
    cli(db,'backup',b,ok=False)
    with closing(conn(b)) as c:
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert c.execute('SELECT count(*) FROM audit').fetchone()[0]>=6
    assert len(content(b)['weeks'])==15
print('PASS SQLite: 15 weeks, draft/local/public isolation, LMS URL, audit, archive, non-overwriting backup')
