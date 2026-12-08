#!/bin/bash
# 일회성 시험(병합 전 삭제): 임시 복사본에서 확인 대기 글 2개로 회차 처리 전체(본문·OCR·Gemini 검토·채점)를 돌려 봄
set -e
rm -rf /tmp/w && cp -r . /tmp/w && cd /tmp/w
python3 - <<'PY'
import json
p=[{"link":"https://bbs.ruliweb.com/market/board/1020/read/108863","title":"[지마켓] 라이젠5 7500X3D+RX9070 완본체(1,899,140원)","price":189.9,"why":"시험: 램 용량이 제목에 없음","src":"루리웹","date":"2026-11-09","at":"2026-11-09T12:00"},
   {"link":"https://bbs.ruliweb.com/market/board/1020/read/108973","title":"[11번가] i5-14400F + RTX 5060 Ti 조립PC","price":152.0,"why":"시험: VRAM 불명","src":"루리웹","date":"2026-11-12","at":"2026-11-12T12:00","score":70.5}]
json.dump(p,open('state/pending.json','w'),ensure_ascii=False)
json.dump({},open('state/slots.json','w'))
PY
PCDEAL_REPO=/tmp/w python3 check.py --notify --slot-now --slot 낮 2>&1 | grep -v -i "warn" | grep -v "^   " | head -40 > /tmp/out2.txt || true
{ echo "=== out"; cat /tmp/out2.txt; echo "=== reviewed tail"; python3 -c "import json;r=json.load(open('state/reviewed.json'));print(json.dumps(r[-2:],ensure_ascii=False)[:1500])";
  echo "=== pending"; cat state/pending.json | head -c 800; echo; echo "=== wait"; cat state/claude_wait.json | head -c 800; echo;
  echo "=== gemini_review"; for f in review/*/gemini_review.json; do echo $f; head -c 1200 $f; echo; done; } > /tmp/res2.txt
cat /tmp/res2.txt
