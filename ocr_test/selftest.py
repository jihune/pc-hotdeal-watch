# 일회성 러너 시험(이 브랜치 전용, PR 전에 지움): 실제 RapidOCR·Gemini로 check.py의 OCR 판단 함수 시험
import re, json, sys, os, tempfile, shutil, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); VER = os.path.join(ROOT, 'data')
sys.path.insert(0, os.path.join(ROOT, 'tools')); import ocr_read as OCRM
s = open(os.path.join(ROOT, 'check.py'), encoding='utf-8').read()
sv = open(VER + '/chk/score_v5.py', encoding='utf-8').read().split('T, HALF, BASE0')[0]
sv = sv.replace("here = sys.argv[0].rsplit('/', 1)[0] if '/' in sys.argv[0] else '.'", f"here = {VER!r}")
ns = {}; exec(sv, ns)
g = {'re': re, 'json': json, 'os': os, 'C': ns['ns']['C'], 'G': ns['G6'], 'pi': ns['pi'], 'VER': VER, 'dt': dt, 'TODAY': dt.date.today(),
     'norm': lambda u: u, 'OCRM': OCRM}
def part(a, b): i = s.index(a); exec(s[i:s.index(b, i)], g)
part('MULTI = re.compile', '\n'); part('def parse(t):', 'def ncpu(t)')
part("R = json.load(open(os.path.join(VER, 'verified_m.json')", "for r in rows:\n    r['parts']"); part('OCR_UPD, ocr_done', 'queue, blocked = [], []')
img = os.path.join(ROOT, 'ocr_test', 'img')
for n in ('spec_grid', 'spec_long'):
    txt, note = OCRM.ocr([os.path.join(img, n + '.png')]); f = g['facts'](txt)
    print('OCR', n, note, '|', g['summ'](f))
print('GEMINI 직접:', OCRM.gemini([os.path.join(img, 'spec_long.png')], '한성 7800X3D 5060Ti 완본체'))
g['OUT'] = tempfile.mkdtemp()
for n, title, price in [('spec_long', '한성 7800X3D RTX5060Ti 16GB 32GB 완본체', 150.0),   # 제목 VRAM 16 vs 이미지 8 → Gemini
                        ('spec_grid', 'PC 완본체 특가', 190.0),                              # 제목에 사양 없음 → OCR로 채점, 낮으면 생략
                        ('spec_grid', '피씨포맨 14400F 9070GRE 32GB', 140.0)]:
    d = tempfile.mkdtemp(dir=g['OUT']); shutil.copy(os.path.join(img, n + '.png'), d + '/img00.png')
    txt, _ = OCRM.ocr([d + '/img00.png']); open(d + '/ocr.txt', 'w', encoding='utf-8').write(txt)
    q = {'dir': os.path.basename(d), 'title': title, 'price': price, 'why': '시험', 'link': 'L' + d, 'date': str(dt.date.today()), 'images': ['img00.png']}
    print('판단', title, price, '→ Claude 생략' if g['ocr_decide'](q) else '→ Claude 확인', '|', q.get('ocr'), '|', g['OCR_UPD'].get('L' + d, {}).get('why'),
          '| gemini.json' if os.path.exists(d + '/gemini.json') else '')
