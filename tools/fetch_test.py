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
# 판매 페이지 가격 읽기 시험(2026-11-30, 판매중 딜 가격 추적용): G마켓 상품 화면이 러너에서 열리는지, 가격이 어디에 있는지
time.sleep(random.uniform(6, 12))
for u in ['https://item.gmarket.co.kr/Item?goodscode=4716834945']:
    p = subprocess.run(['curl', '-sL', '--max-time', '25', '-A', UA, '-H', 'Accept-Language: ko-KR,ko;q=0.9', '-o', '/tmp/gm.html', '-w', '%{http_code} %{size_download}', u], capture_output=True, text=True)
    print('G마켓', p.stdout)
    s = open('/tmp/gm.html', encoding='utf-8', errors='replace').read() if os.path.exists('/tmp/gm.html') else ''
    print(' title:', (re.search(r'<title>(.*?)</title>', s, re.S) or [None, ''])[1].strip()[:80])
    for pat in [r'<meta[^>]+(?:price|og:)[^>]*>', r'"(?:price|sellPrice|discountPrice|itemPrice|salePrice|couponPrice)"\s*:\s*"?[\d,]+', r'class="price_real"[^<]*<[^>]*>[^<]*', r'price_innerwrap.{0,300}']:
        for m in re.findall(pat, s, re.S)[:4]: print(' ', re.sub(r'\s+', ' ', m)[:200])
