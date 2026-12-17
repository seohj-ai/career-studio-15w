"""Local operations database for Career Studio. No student data."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DEFAULT = Path(os.getenv("XDG_DATA_HOME", str(Path.home()/".local/share")))/"career-studio-15w"/"operations.sqlite3"
PUBLIC_FIELDS = ("id","mode","title","desc","format","dept")
SCHEMA = """
CREATE TABLE IF NOT EXISTS curriculum(
 id INTEGER PRIMARY KEY CHECK(id BETWEEN 1 AND 15),
 mode TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL,
 format TEXT NOT NULL, department TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notices(
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 120),
 body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 2000),
 audience TEXT NOT NULL CHECK(audience IN ('local','public')) DEFAULT 'local',
 state TEXT NOT NULL CHECK(state IN ('draft','live','archived')) DEFAULT 'draft',
 updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings(
 key TEXT PRIMARY KEY CHECK(key IN ('lms_local','lms_public')),
 value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit(
 id INTEGER PRIMARY KEY, action TEXT NOT NULL, target TEXT NOT NULL, happened_at TEXT NOT NULL
);
PRAGMA user_version=1;
"""
def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
def conn(path, writable=False):
    path=Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError("운영 DB가 없습니다. 먼저 init을 실행하세요.")
    c=sqlite3.connect(path.as_uri()+("?mode=rw" if writable else "?mode=ro"),uri=True,timeout=4)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c
def init(path, seed=ROOT/"schedule-seed.json"):
    path=Path(path)
    rows=json.loads(Path(seed).read_text())
    if [r["id"] for r in rows]!=list(range(1,16)):
        raise ValueError("원본 15주 자료를 확인하세요.")
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.exists():
        with closing(conn(path)) as c:
            current=c.execute("PRAGMA user_version").fetchone()[0]
        if current!=1:
            raise ValueError("지원하지 않는 운영 DB 버전입니다.")
        return
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(path)) as c:
            c.executescript(SCHEMA)
            c.executemany("INSERT INTO curriculum VALUES(?,?,?,?,?,?)",[tuple(r[k] for k in PUBLIC_FIELDS) for r in rows])
            c.commit()
    except BaseException:
        path.unlink(missing_ok=True)
        raise
def audit(c,action,target):
    c.execute("INSERT INTO audit(action,target,happened_at) VALUES(?,?,?)",(action,str(target),now()))
def lms_url(v):
    if not v:
        return ""
    u=urlsplit(v)
    if len(v)>400 or u.scheme!="https" or not u.hostname or u.username or u.password or any(ch.isspace() for ch in v):
        raise ValueError("공식 HTTPS 주소만 사용할 수 있습니다.")
    return v
def content(path,public_only=False):
    with closing(conn(path)) as c:
        c.execute("BEGIN")
        rows=[dict(r) for r in c.execute("SELECT id,mode,title,description AS desc,format,department AS dept FROM curriculum ORDER BY id")]
        if [r["id"] for r in rows]!=list(range(1,16)):
            raise ValueError("15개 주차 데이터가 완전하지 않습니다.")
        notices=[dict(r) for r in c.execute("SELECT id,title,body,updated_at FROM notices WHERE state='live'"+(" AND audience='public'" if public_only else "")+" ORDER BY id DESC LIMIT 6")]
        s=dict(c.execute("SELECT key,value FROM settings").fetchall())
        return {"version":1,"weeks":rows,"notices":notices,"lms":lms_url(s.get("lms_public","") if public_only else s.get("lms_local") or s.get("lms_public",""))}
def backup(path,dest):
    dest=Path(dest)
    if dest.exists():
        raise FileExistsError("이미 있는 백업을 덮어쓰지 않습니다.")
    dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    tmp=dest.with_suffix(dest.suffix+".partial")
    fd=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    try:
        with closing(conn(path)) as a, closing(sqlite3.connect(tmp)) as b:
            a.backup(b)
            if b.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("백업 무결성 확인 실패")
        os.link(tmp,dest)
    finally:
        tmp.unlink(missing_ok=True)
def args_cli():
    p=argparse.ArgumentParser(description="커리어 스튜디오 운영 도구")
    p.add_argument("--db",type=Path,default=DEFAULT)
    s=p.add_subparsers(dest="cmd",required=True)
    s.add_parser("init"); s.add_parser("status"); s.add_parser("list")
    n=s.add_parser("add-notice");n.add_argument("title");n.add_argument("body");n.add_argument("--audience",choices=["local","public"],default="local")
    n=s.add_parser("set-state");n.add_argument("id",type=int);n.add_argument("state",choices=["draft","live","archived"])
    n=s.add_parser("set-lms");n.add_argument("url");n.add_argument("--audience",choices=["local","public"],default="local")
    n=s.add_parser("export-public");n.add_argument("path",type=Path)
    n=s.add_parser("backup");n.add_argument("path",type=Path)
    n=s.add_parser("daily-backup");n.add_argument("folder",type=Path)
    return p.parse_args()
def main():
    os.umask(0o077)
    a=args_cli()
    if a.cmd=="init":
        init(a.db); print("운영 DB 초기화 완료"); return
    if a.cmd=="backup":
        backup(a.db,a.path); print(a.path); return
    if a.cmd=="daily-backup":
        prefix=now()[:10]
        dest=a.folder/(f"career-{prefix}.sqlite3")
        if not dest.exists(): backup(a.db,dest)
        with closing(conn(dest)) as b:
            if b.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("보존할 백업 무결성 확인 실패")
        valid=sorted(p for p in a.folder.glob('career-*.sqlite3') if re.fullmatch(r'career-\d{4}-\d{2}-\d{2}\.sqlite3',p.name))
        for p in valid[:-14]: p.unlink()
        print(dest); return
    if a.cmd=="export-public":
        data=json.dumps(content(a.db,public_only=True),ensure_ascii=False,indent=2)+"\n"
        with a.path.open("x",encoding="utf-8") as f: f.write(data)
        print(a.path); return
    if a.cmd in ("status","list"):
        with closing(conn(a.db)) as c:
            if a.cmd=="status":
                print(json.dumps({"integrity":c.execute("PRAGMA integrity_check").fetchone()[0],"weeks":c.execute("SELECT count(*) FROM curriculum").fetchone()[0],"notices":c.execute("SELECT count(*) FROM notices").fetchone()[0]},ensure_ascii=False))
            else:
                print(json.dumps([dict(r) for r in c.execute("SELECT id,title,state,audience,updated_at FROM notices ORDER BY id DESC")],ensure_ascii=False,indent=2))
        return
    with closing(conn(a.db,True)) as c:
        with c:
            if a.cmd=="add-notice":
                title=a.title.strip();body=a.body.strip()
                if not 1<=len(title)<=120 or not 1<=len(body)<=2000:
                    raise ValueError("제목 1~120자, 본문 1~2,000자로 입력하세요.")
                q=c.execute("INSERT INTO notices(title,body,audience,updated_at) VALUES(?,?,?,?)",(title,body,a.audience,now()))
                audit(c,"notice_add",q.lastrowid);print(q.lastrowid)
            elif a.cmd=="set-state":
                q=c.execute("UPDATE notices SET state=?,updated_at=? WHERE id=?",(a.state,now(),a.id))
                if q.rowcount!=1: raise ValueError("공지 번호를 찾지 못했습니다.")
                audit(c,"notice_"+a.state,a.id)
            elif a.cmd=="set-lms":
                k="lms_"+a.audience
                c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(k,lms_url(a.url.strip())))
                audit(c,"set_lms",k)
if __name__=="__main__":
    try: main()
    except (OSError,ValueError,sqlite3.Error) as e:
        raise SystemExit(str(e))
