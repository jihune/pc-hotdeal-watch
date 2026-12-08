# pc-hotdeal-watch

완본체 PC 핫딜 목록(핫구사·지름알림·뽐뿌·루리웹 RSS·핫딜시트 RSS)을 매시간 읽어, 새 글을 대략 채점하고 알림을 보내는 개인용 수집기예요.

- `check.py`: 목록 받기 → 새 글 비교 → 제목으로 구성 읽기 → 대략 점수 → 알림
- `data/`: 채점 기준과 과거 딜 기록(비교용)
- `state/`: 이미 본 글(`seen.json`), 목록별 수집 범위(`cursor.json`), 실행 기록(`record.md`, `last_run.txt`)
- 제목만으로 판단이 안 되는 글은 본문·이미지를 모아 암호화해서 `review` 브랜치에 두고 Claude가 확인해요.

알림 주소 등 설정은 저장소 Secrets의 `PCDEAL_CONFIG`, `ROUTINE_TOKEN`에만 있어요.
