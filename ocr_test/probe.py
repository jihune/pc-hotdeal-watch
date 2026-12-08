import json, subprocess, os
o = lambda *a: subprocess.run(a, capture_output=True, text=True)
out = []
r = o('python3', 'tools/index_watch.py', '.', '--force'); out.append('1차: ' + r.stdout + r.stderr[-500:])
st = json.load(open('state/index_watch.json', encoding='utf-8'))
g = st['snap']['gpu']; k = next(n for n, v in g.items() if v['code'] == '9070XT'); g[k]['fps1440'] -= 1.0
k2 = next(n for n, v in g.items() if v['code'] == '5070'); del g[k2]
json.dump(st, open('state/index_watch.json', 'w', encoding='utf-8'), ensure_ascii=False)
r = o('python3', 'tools/index_watch.py', '.', '--force'); out.append('2차(사본 일부 바꿔 시험): ' + r.stdout + r.stderr[-500:])
st = json.load(open('state/index_watch.json', encoding='utf-8'))
out.append(json.dumps(st['cand'], ensure_ascii=False)[:1500])
out.append('GPU 읽은 것: ' + ', '.join(f"{v['code']}={v['fps1440']}" for v in st['snap']['gpu'].values())[:1500])
out.append('CPU 읽은 것: ' + ', '.join(f"{v['code']}={v['score1080']}" for v in st['snap']['cpu'].values())[:1200])
r = o('python3', 'tools/make_page.py', '.'); out.append('page: ' + r.stdout[-200:] + r.stderr[-300:])
open('/tmp/res2.txt', 'w').write('\n'.join(out)); print('\n'.join(out))
