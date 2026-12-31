# v4 채점 전체 재검증 (2026-11-28)
# 입력: scored.json(원본 258행). 규칙은 v4 기준 문서 글자 그대로 적용.
# 출력: verified.json(고친 필드·점수), fixes.json(고친 내역)
import json, re, sys, datetime as dt, copy
SRC = sys.argv[1]; OUT = sys.argv[2]
R = json.load(open(SRC, encoding='utf-8'))
O = {r['id']: copy.deepcopy(r) for r in R}
G={'5060TI':58.9,'5060TI16':63.0,'9060XT':57.8,'9060XT8':53.6,'9070GRE':74.3,'9070':89.3,'9070XT':100,'5070':82.7,'5070TI':100.3,'5080':110.1,
   '4070':66.8,'4070SUPER':78.3,'4070TI':84,'4070TISUPER':89.3,'4080SUPER':101.8,'4080':100.9,'7700XT':62.4}
# CPU 지수: 7800X3D=100. Tom's Hardware CPU Hierarchy(2026-10-05, 1080p, RTX 5090) 값이 있는 것은 그 값을 환산(9850X3D 100% 기준 → ÷85.6%).
#   표에 있음: 9850X3D 116.8, 9800X3D 113.3, 7900X3D 90.1, 9600X 84.8, 7600X 78.6, 14400F 67.8(14400), 13600KF 82.8(13600K),
#             270K 90.5(270K Plus), 250K/250KF 85.6(250K Plus), 265K 82.1, 225F 73.0(225), 14700F 86(14700K 89.3에서 F·비K 보정)
#   표에 없음(추정 유지): 7500X3D, 7700X3D, 7500F, 7600, 9600, 9500F, 9700X, 5600X, 5600, 5700X3D, 7400F, 12400F, 13400F, 13500, 7745
C={'7800X3D':100,'9800X3D':113.3,'9850X3D':116.8,'7700X3D':95,'7900X3D':90.1,'7500X3D':90,'7500F':75,'9600X':84.8,'9600':82,'9500F':80,
   '7600':76,'7600X':78.6,'5600X':62,'5600':60,'14400F':67.8,'12400F':60,'13600KF':82.8,'270K':90.5,'265K':82.1,'250K':85.6,'250KF':85.6,'225F':73.0,'7745':88,
   '9700X':87,'13400F':65,'13500':68,'7400F':73,'14700F':86,'5700X3D':76}
INTEL = {'14400F','12400F','13600KF','270K','265K','250K','250KF','225F','13400F','13500','14700F'}
fixes = []
def fix(r, f, new, rule):
    old = r.get(f)
    if old == new: return
    fixes.append(dict(id=r['id'], field=f, old=old, new=new, rule=rule))
    r[f] = new

def segs(r): return [s.strip() for s in r['parts'].split(',')]
GPU_TOK = re.compile(r'50[6-9]0|40[6-8]0|9070|9060|7700 ?XT|GRE|RTX|RX ?\d')
NOT_GPU = re.compile(r'B650|B850|H610|A620|X870|B760|B860|UD850|4000E|7000E|7300|파워|W ')
BAD_GPU = re.compile(r'벤투스|VENTUS|쉐도우|섀도우|SHADOW|GAMINGPRO-S|게이밍프로-S|PHOENIX-S|피닉스-S|TWIN X2', re.I)
GIGA_GPU = re.compile(r'^(기가|GIGABYTE|기가바이트)\s|WINDFORCE|윈드포스|Gaming OC|게이밍 OC|AERO OC|EAGLE', re.I)
NOMODEL_PSU = {'174298869','P660622','175772090','F9875264056','175077550','F9800458646','F9812307685','175982350','93738003-5','93738003-6'}

for r in R:
    t = r['parts']
    if r['chk'] == '미확인':
        continue
    # 1) 완본체 제약(사양 공개) : 사양 이미지로 부품을 확인했으면 '사양만 공개' 1점 이상
    if r['chk'] == '확인' and r['spec'] == 0:
        fix(r, 'spec', 1, '사양 공개 1점(부품 확인했는데 0점)')
    # 2) 보드: 칩셋 기준 (B650E·B850·X870 7, B650 6, A620·B760 4, ASRock AM5 2, H610·H810 1)
    bseg = next((s for s in segs(r) if re.search(r'B650|B850|X870|X670|A620|B760|H610|H810', s) and not GPU_TOK.search(s.split('(')[0]) ), None)
    if bseg:
        b = bseg.split('(')[0] if re.match(r'.*(B650|B850|X870|A620|B760|H610|H810)', bseg.split('(')[0]) else bseg
        m = re.search(r'B650E|B850|X870E?|X670E|B650|A620|B760|H610|H810', b)
        if m:
            chip = m.group(0)
            want = {'B650E':7,'B850':7,'X870':7,'X870E':7,'X670E':7,'B650':6,'A620':4,'B760':4,'H610':1,'H810':1}[chip]
            if 'ASRock' in b and chip not in ('H610','H810','B760'): want = 2
            fix(r, 'board', want, f'보드 칩셋 {chip} 기준 점수')
    # 3) GPU 모델: 기가바이트 AS -1, 가이드 비추 모델 -2(품질 감점), 그 밖의 AS -1은 기준에 없음
    gsegs = [s for s in segs(r) if GPU_TOK.search(s) and not NOT_GPU.search(s)]
    gtxt = ' / '.join(gsegs)
    is_gig = any(GIGA_GPU.search(s) for s in gsegs)
    is_bad = any(BAD_GPU.search(x) for x in t.split('2번은')[0].split(',') if not re.search(r'DAVEN|케이스', x))
    if gsegs or is_bad:
        want_as = 2 if is_gig else 3
        if r['as_'] in (2, 3) and r['id'] not in ('177054175',):
            fix(r, 'as_', want_as, '기가바이트 GPU만 AS -1')
    if is_bad:
        fix(r, 'oth', O[r['id']]['oth'] - 2, '가이드 비추 GPU 모델(벤투스·섀도우·피닉스-S·게이밍프로-S) -2')
    # 4) SSD
    if 'E100' in t: fix(r, 'ssd', -3, 'QLC DRAM리스 -3 (E100 -4는 기준에 없음)')
    if 'AS2280P4X' in t or r['id'] == 'F10157171321': fix(r, 'ssd', -1, '기준 표에 Apacer AS2280P4X는 TLC DRAM리스 -1로 명시')
    if 'EXCERIA BASIC' in t: fix(r, 'ssd', -3, 'EXCERIA BASIC은 QLC DRAM리스 -3')
    if 'EXCERIA PLUS G3' in t: fix(r, 'ssd', -1, 'EXCERIA PLUS G3는 TLC DRAM리스 -1(2026-12-31 정정)')
    if 'AS2280Q4X' in t or 'AS2280Q4 1TB(DRAM리스' in t: fix(r, 'ssd', -3, 'AS2280Q4X는 QLC 혼용 DRAM리스 -3(2026-12-31 정정)')
    # 5) 파워
    if 'Zillion' in t: fix(r, 'psu', -3, '기준: 슈퍼플라워 Zillion -3')
    if r['id'] in NOMODEL_PSU: fix(r, 'psu', -5, '파워 제조사·모델 미표기 -5')
    if 'darkFlash 850W 골드' in t: fix(r, 'psu', -1, 'darkFlash 골드는 다른 행과 같게 -1')

def ssdcap(r): return '2TB' if re.search(r'2TB', r['parts'] + r['title']) and 'SN3000 1TB → 글쓴이가' not in r['parts'] else ('2TB' if '→ 글쓴이가 킹스톤 KC3000 2TB' in r['parts'] else '1TB')
def pi(r):
    c = C[r['cpu']]
    if r['ram'] == 'D4' and r['cpu'] in ('14400F','12400F','13600KF','13400F','13500','14700F'): c *= 0.85
    amd = r['cpu'] not in INTEL
    if amd and (r['ram'] == 'D5-4800' or (r['ram'].startswith('D5') and 'CL46' in r['parts'])):
        c *= 0.97 if 'X3D' in r['cpu'] else 0.90
    return 0.75 * G[r['gpu']] + 0.25 * c
D_ = dt.date.fromisoformat
def score_all(rows, budget='v4', key_ssd=False, base_wp=18210, base_mode='fixed'):
    for r in rows: r['pi_n'] = pi(r); r['wp_n'] = r['price'] * 1e4 / r['pi_n']
    key = (lambda r: (r['cpu'], r['gpu'], r['ram'][:2], ssdcap(r))) if key_ssd else (lambda r: (r['cpu'], r['gpu'], r['ram'][:2]))
    out = {}
    for r in rows:
        P = r['price']; PI = r['pi_n']; d0 = D_(r['date'])
        v = min(55, 55 * (PI / (P / 100)) / 48)
        same = [x for x in rows if key(x) == key(r) and x is not r and d0 - dt.timedelta(days=365) <= D_(x['date']) <= d0 and not x.get('live')]
        if same:
            low = min(x['price'] for x in same); pct = max(0, (P / low - 1) * 100); base = f"12개월 최저 {low:.1f}만 대비 {(P/low-1)*100:+.1f}%" if P > low else f"12개월 최저({low:.1f}만) 이하"
        else:
            bw = base_wp
            if base_mode == '12m':
                prev = [x['wp_n'] for x in rows if not x.get('live') and d0 - dt.timedelta(days=365) <= D_(x['date']) < d0]
                bw = min(prev) if prev else base_wp
            pct = max(0, (r['wp_n'] / bw - 1) * 100); base = f"같은 구성 기록 없음 → {r['wp_n']:,.0f}원/점, 기준 {bw:,.0f} 대비 {pct:+.0f}%"
        deal = max(0, 20 - 0.8 * pct)
        perf = max(0, min(5, (PI - 60) / 40 * 5))
        bas = r['board'] + r['as_'] + r['spec']
        vr = -3 if r['gpu'] in ('5060TI', '9060XT8') else 0
        q = r['psu'] + r['ssd'] + r['oth'] + vr
        if budget == 'v4':
            b = 0 if P <= 150 else -3 if P <= 200 else -10 if P <= 250 else -18 if P <= 300 else -25
            if deal >= 20: b /= 2
        elif budget == 'none':
            b = 0
        elif budget == 'linear':   # 제안: 150만 넘는 1만원마다 -0.1, 감면 없음
            b = -0.1 * max(0, P - 150)
        out[r['id']] = dict(v=v, deal=deal, perf=perf, bas=bas, q=q, bud=b, base=base, pi=PI, wp=r['wp_n'],
                            score=round(v + deal + perf + bas + q + b, 1))
    return out
if __name__ == '__main__':
    res = score_all(R)
    for r in R:
        s = res[r['id']]
        r.update(score_old=O[r['id']]['score'], pi=s['pi'], wp=s['wp'], v=s['v'], deal=s['deal'], perf=s['perf'], bas=s['bas'], q=s['q'], bud=s['bud'], base=s['base'], score=s['score'])
    json.dump(R, open(OUT + 'verified.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    json.dump(fixes, open(OUT + 'fixes.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(len(fixes), 'fixes')
