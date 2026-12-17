#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
db="${XDG_DATA_HOME:-$HOME/.local/share}/career-studio-15w/operations.sqlite3"
while true; do
 printf '\n커리어 스튜디오 운영 도구 (Linux PC 전용)\n'
 printf '1. 운영 상태\n2. 공지 목록\n3. 로컬 공지 초안 작성\n4. 로컬 공지 노출 또는 내리기\n5. 로컬 Canvas 주소 설정\n6. 백업 만들기\n7. DBeaver에서 DB 읽기 전용으로 열기\n0. 닫기\n'
 read -rp "선택: " ans || break
 case "$ans" in
  1) python3 operations.py status || true;;
  2) python3 operations.py list || true;;
  3) read -rp "제목: " title
     read -rp "내용: " body
     python3 operations.py add-notice --audience local "$title" "$body" || true;;
  4) read -rp "공지 번호: " id
     read -rp "노출 live / 내리기 archived: " state
     python3 - "$id" "$state" <<'PY'
import sys
from contextlib import closing
from operations import conn, DEFAULT, audit, now
try:
 i=int(sys.argv[1]); state=sys.argv[2]
 if state not in ('live','archived'): raise ValueError('live 또는 archived만 입력하세요.')
 with closing(conn(DEFAULT,True)) as c:
  with c:
   x=c.execute("UPDATE notices SET state=?,updated_at=? WHERE id=? AND audience='local'",(state,now(),i))
   if x.rowcount!=1: raise ValueError('로컬 공지만 변경할 수 있습니다.')
   audit(c,'notice_'+state,i)
 print('반영했습니다.')
except (ValueError,OSError) as e:
 print(e)
PY
     ;;
  5) read -rp "공식 HTTPS 주소 (비우면 해제): " url
     python3 operations.py set-lms --audience local "$url" || true;;
  6) python3 operations.py backup "$(dirname "$db")/backups/manual-$(date +%Y-%m-%d-%H%M%S).sqlite3" || true;;
  7) dbeaver -con "driver=sqlite|url=jdbc:sqlite:file:$db?mode=ro|name=커리어 스튜디오 운영 DB (읽기 전용)" || true;;
  0) break;;
  *) printf '메뉴 번호를 입력하세요.\n';;
 esac
done
