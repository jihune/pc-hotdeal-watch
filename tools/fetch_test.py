# 각 사이트 본문·이미지를 GitHub 러너에서 읽을 수 있는지 시험(설정을 바꿔 올렸을 때만 실행). 결과는 state/fetch_test.txt
import os, re, subprocess, tempfile, random, time, datetime as dt
src = open(os.path.join(os.path.dirname(__file__), '..', 'check.py'), encoding='utf-8').read()
UA = re.search(r"^UA = '(.*)'", src, re.M).group(1)
g = dict(os=os, subprocess=subprocess, random=random, time=time, UA=UA, HERE=tempfile.mkdtemp(), re=re, postno=lambda u: (re.findall(r'(\d{5,})', u) or [''])[-1])
g['OUT'] = g['HERE']
exec(re.search(r"SEL = \[.*?\n    return info\n", src, re.S).group(0).replace("os.path.join(HERE, 'review'", "os.path.join(OUT, 'review'"), g)
print('본문 읽기 시험', dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec='minutes'))
for u in ['https://arca.live/b/hotdeal/190508573', 'https://www.fmkorea.com/10598569460', 'https://quasarzone.com/bbs/qb_saleinfo/views/2004566',
          'https://coolenjoy.net/bbs/jirum/3591846', 'https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu&no=750481', 'https://bbs.ruliweb.com/market/board/1020/read/104861']:
    print(u.split('/')[2], g['collect'](dict(link=u, title='', price=0, why='시험'))['fetch'])
# 판매 페이지 가격 읽기 시험(2026-11-30): G마켓 상품 화면은 러너에서 HTTP 403이라 판매중 딜 가격 추적은 GitHub에서 못 해요(우회 안 함). 시험 코드는 뺌.
# 지름알림(2026-12-04 추가): 검색 목록과 상품 화면(본문 대신 읽기)이 러너에서 열리는지
r = subprocess.run(['curl', '-s', '-L', '-A', UA, '--max-time', '30', '-o', '/dev/null', '-w', '%{http_code}', 'https://jirum-alarm.com/search?keyword=%EC%99%84%EB%B3%B8%EC%B2%B4'], capture_output=True, text=True)
time.sleep(4)
r2 = subprocess.run(['curl', '-s', '-L', '-A', UA, '--max-time', '30', 'https://jirum-alarm.com/products/41870791'], capture_output=True, text=True)
print('jirum-alarm.com 검색 HTTP', r.stdout, '/ 상품 화면', '본문 있음' if 'productGuides' in r2.stdout else '본문 없음')
