# 채점 기준 v5 (2026-11-28, 사용자 승인: 추천안 F)
# v4 대비: (1) 예산 감점과 '딜 20점이면 절반' 규칙 삭제
#          (2) 가성비 계산에서 성능지수 80 초과분은 절반만 반영 (필요 이상 성능의 가치 체감)
#          (3) 같은 구성 기록이 1건뿐이면 그 비교 점수와 원/점 비교 점수의 평균
#          (4) 원/점 대체 기준 = 그 딜 날짜 직전 12개월 DB 최저 원/점(지금 18,810원/점), 없으면 18,210
# 가격오류로 주문 취소된 딜(cancel)은 비교 기준(같은 구성 최저·원/점 최저)에서 뺀다. 14번 누락 점검 후보(from14)는 merge14.py로 합친다.
# 표기 오류 의심(doubt: 옵션명과 사양이 다르거나 오기입 논란이 있는 딜)도 비교 기준에서 뺀다.
# 입력은 verify.py로 교정한 verified.json. 사용: python3 score_v5.py verified.json scored_v5.json
import json, sys, datetime as dt
here = sys.argv[0].rsplit('/', 1)[0] if '/' in sys.argv[0] else '.'
src = open(here + '/verify.py', encoding='utf-8').read().split("if __name__ == '__main__':")[0]
ns = {}; exec(src.replace("R = json.load(open(SRC, encoding='utf-8'))", "R = []").replace("SRC = sys.argv[1]; OUT = sys.argv[2]", ""), ns)
D_ = dt.date.fromisoformat
# v6 (2026-11-29, 사용자 승인: 결정 카드 '둘 다 적용')
#  (a) GPU 지수 다출처: Tom's 1440p와 TechPowerUp 상대성능(9070XT=100)의 평균. TPU 값이 없는 GRE는
#      Tom's 74.3, HUB/TechSpot 9070 대비 −16%, PCGH 9070 대비 −13%, PCGH 9060XT16 대비 +31% 네 값의 평균. TPU 값이 없는 나머지는 Tom's 그대로.
#  (b) 램 CL46 통일: AMD + DDR5인데 사양에 CL(40 이하)·6000·6400·EXPO·튜닝 램 표기가 없으면 JEDEC 일반 램(CL46)으로 보고 같은 보정(X3D ×0.97, 그 외 ×0.90).
import re
G6 = dict(ns['G']); TPU = {'5080':121,'5070TI':109,'4080SUPER':109,'4080':108,'4070TISUPER':93,'4070TI':85,'9070':90,'5070':84,'4070SUPER':79,'4070':68,'7700XT':60}
for k, t in TPU.items(): G6[k] = (ns['G'][k] + t) / 2
c9070 = G6['9070']; G6['9070GRE'] = (ns['G']['9070GRE'] + c9070 * .84 + c9070 * .87 + ns['G']['9060XT'] * 1.31) / 4
TUNED = re.compile(r'CL(2\d|3\d|40)|6000|6400|EXPO|튜닝|FURY|벤전스|Vengeance|Trident|Flare|XPG|LANCER|램몬스터 6', re.I)
INTEL_D4 = ('14400F','12400F','13600KF','13400F','13500','14700F')
def pi(r):
    c = ns['C'][r['cpu']]
    if r['ram'] == 'D4' and r['cpu'] in INTEL_D4: c *= 0.85
    if r['cpu'] not in ns['INTEL'] and (r['ram'] == 'D5-4800' or (r['ram'].startswith('D5') and ('CL46' in r['parts'] or not TUNED.search(r['parts'])))):
        c *= 0.97 if 'X3D' in r['cpu'] else 0.90
    return 0.75 * G6[r['gpu']] + 0.25 * c
T, HALF, BASE0 = 80, 0.5, 18210
R = json.load(open(sys.argv[1], encoding='utf-8'))
for r in R:
    r['pi'] = pi(r); r['wp'] = r['price'] * 1e4 / r['pi']
key = lambda r: (r['cpu'], r['gpu'], r['ram'][:2])
def wp_base(r):
    d0 = D_(r['date'])
    prev = [x['wp'] for x in R if not x.get('live') and not x.get('cancel') and not x.get('doubt') and d0 - dt.timedelta(days=365) <= D_(x['date']) < d0]
    return min(prev) if prev else BASE0
def score_row(r):
    r['pi'] = pi(r); r['wp'] = r['price'] * 1e4 / r['pi']
    P, PI, d0 = r['price'], r['pi'], D_(r['date'])
    PU = PI if PI <= T else T + HALF * (PI - T)
    v = min(55, 55 * (PU / (P / 100)) / 48)
    bw = wp_base(r); pw = max(0, (r['wp'] / bw - 1) * 100); dw = max(0, 20 - 0.8 * pw)
    same = [x for x in R if key(x) == key(r) and x is not r and d0 - dt.timedelta(days=365) <= D_(x['date']) <= d0 and not x.get('live') and not x.get('cancel') and not x.get('doubt')]
    if same:
        low = min(x['price'] for x in same); pct = max(0, (P / low - 1) * 100); ds = max(0, 20 - 0.8 * pct)
        base = f"12개월 최저 {low:.1f}만 대비 {(P/low-1)*100:+.1f}%" if P > low else f"12개월 최저({low:.1f}만) 이하"
        if len(same) == 1:
            deal = (ds + dw) / 2; base += f", 기록 1건이라 원/점({r['wp']:,.0f}원, 기준 {bw:,.0f} 대비 {pw:+.0f}%)과 평균"
        else:
            deal = ds
    else:
        deal = dw; base = f"같은 구성 기록 없음 → {r['wp']:,.0f}원/점, 12개월 최저 {bw:,.0f}원/점 대비 {pw:+.0f}%"
    perf = max(0, min(5, (PI - 60) / 40 * 5))
    bas = r['board'] + r['as_'] + r['spec']
    vr = -3 if r['gpu'] in ('5060TI', '9060XT8') else 0
    q = r['psu'] + r['ssd'] + r['oth'] + vr
    r.update(pu=PU, v=v, deal=deal, perf=perf, bas=bas, q=q, bud=0, base=base, score=round(v + deal + perf + bas + q, 1))
    return r['score']
# 이전 기준(v5) 점수도 같이 남김: 옛 지수로 한 번 채점해 v5에 저장한 뒤 v6 지수로 다시 채점
pi6 = pi; pi = ns['pi']
for r in R: r['pi'] = pi(r); r['wp'] = r['price'] * 1e4 / r['pi']
for r in R: r.setdefault('v4', r['score'])
prev = {id(r): score_row(r) for r in R}
pi = pi6
for r in R: r['pi'] = pi(r); r['wp'] = r['price'] * 1e4 / r['pi']
for r in R: score_row(r); r['v5'] = prev[id(r)]
R.sort(key=lambda r: -r['score'])
for i, r in enumerate(R, 1): r['rank'] = i
json.dump(R, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(R), sum(r['score'] >= 80 for r in R), sum(r['score'] >= 70 for r in R))
