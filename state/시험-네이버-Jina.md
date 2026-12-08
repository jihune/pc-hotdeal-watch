# 수집 보강 1주 시험: 네이버 검색 · Jina Reader · Parallel · Exa

기간 2026-12-08 ~ 2026-12-15, 3시간마다(새벽 1~8시 쉼). 마지막 갱신 2026-12-08 14:32 KST.

## 네이버 API HUB (웹문서·카페·블로그)

아직 실행 안 됨(Secrets에 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET이 없으면 건너뜀).

## Jina Reader (막힌 사이트 목록·본문)

| 사이트 | 목록 성공/시도 | 본문 성공/시도 | 이미지 설명 붙은 본문 | 마지막 결과 |
|---|---|---|---|---|
| 아카 | 1/1 | 0/1 | 0 | 12-08 14:25 본문 HTTP 401 {"data":null,"code":401,"name":"AuthenticationRequiredError" |
| 펨코 | 0/2 | 0/0 | 0 | 12-08 14:32 목록 HTTP 200 CAPTCHA |
| 퀘존 | 0/2 | 0/0 | 0 | 12-08 14:32 목록 HTTP 200 Target URL returned error |
| 쿨엔 | 0/1 | 0/0 | 0 | 12-08 14:32 목록 HTTP 422 {"data":null,"cause":{"log":["  - navigating to \"https://co |
| 핫구사 | 0/0 | 0/0 | 0 | - |
| 지름알림 | 0/0 | 0/0 | 0 | - |

## 검색 MCP (Parallel Search · Exa, 키 없는 무료 등급)

- Parallel: 실행 1회, 검색 성공 1/1, 검색에서 찾은 커뮤니티 글 10개(수집에 없던 것 4개), 본문 읽기 성공 1/1(부품명 보임 1). 도구: send_feedback, web_fetch, web_search
  - 12-08 14:32 쿨엔 성공 26228자 {   "extract_id": "extract_52216f59a6dbe25ca88aecea37cbc629"
  - 수집에 없던 글: arca.live/187817881
  - 수집에 없던 글: arca.live/188549283
  - 수집에 없던 글: fmkorea.com/10538398358
  - 수집에 없던 글: fmkorea.com/10550212057
- Exa: 실행 1회, 검색 성공 1/1, 검색에서 찾은 커뮤니티 글 1개(수집에 없던 것 0개), 본문 읽기 성공 0/1(부품명 보임 0). 도구: web_fetch_exa, web_search_exa
  - 12-08 14:32 쿨엔 실패 87자 Error fetching URL(s): https://coolenjoy.net/bbs/jirum/35969
