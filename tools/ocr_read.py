# 사양 이미지 글자 읽기(2026-12-08 사용자 승인: RapidOCR 넣기)
#  - ocr(paths): RapidOCR(PaddleOCR PP-OCRv5 한국어 모델의 ONNX판)로 이미지 글자를 읽어요. 키·가입 없음, 러너 안에서만 돌아요.
#    처음 쓸 때만 pip로 설치(약 10초)하고 모델을 받아요. 이미지 있는 확인 글이 없는 회차에는 아무것도 안 해요.
#  - gemini(paths, title): OCR로 읽은 사양이 제목·본문과 다를 때만, Secrets에 GEMINI_API_KEY가 있으면 Gemini 무료 등급으로 이미지를 다시 읽어요(사용자 제안 2026-12-08).
#    무료 등급 입력은 Google 제품 개선에 쓰일 수 있어요(공개 핫딜 글 이미지만 보냄). 키가 없으면 건너뛰고 Claude 확인으로 넘겨요.
#  시험 결과(2026-12-08, GitHub 러너): 사양표 2장 핵심 부품 30개 중 28개, 이미지 1장 약 4초. 대화자료-20261128/22-이미지OCR-무료API-조사-20261208.md
import base64, io, json, os, re, subprocess, sys, time, urllib.error, urllib.request

_ENG = [None, None]   # [엔진, 실패 사유]
BUDGET = {'ocr_s': 240.0, 'gemini_n': 25, 'gemini_s': 420.0}   # 한 번 실행에 OCR 4분, Gemini 25번·7분까지(1차 검토 포함)
_T0 = [None]

def _engine():
    if _ENG[0] or _ENG[1]: return _ENG[0]
    try:
        try:
            import rapidocr  # noqa: F401
        except ImportError:
            r = subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', 'rapidocr==3.10.1', 'onnxruntime', 'pillow', 'numpy'],
                               capture_output=True, text=True, timeout=240)
            if r.returncode: raise RuntimeError('설치 실패 ' + r.stderr[-200:])
        from rapidocr import RapidOCR, LangRec, OCRVersion, ModelType
        _ENG[0] = RapidOCR(params={'Rec.lang_type': LangRec.KOREAN, 'Rec.ocr_version': OCRVersion.PPOCRV5,
                                   'Rec.model_type': ModelType.MOBILE, 'Global.log_level': 'error'})
    except Exception as e:
        _ENG[1] = str(e)[:200]
    return _ENG[0]

def _tiles(im, h=1600, ov=120, most=6):   # 긴 상세 이미지(예: 965x8000)는 1600px씩 겹쳐 잘라 읽어요(최대 6조각)
    W, H = im.size
    if H <= 2000: return [im]
    out, y = [], 0
    while y < H and len(out) < most:
        out.append(im.crop((0, y, W, min(H, y + h))))
        if y + h >= H: break
        y += h - ov
    return out

def ocr(paths):
    """이미지 파일들의 글자를 읽어 (글자, 메모)를 돌려줘요. 실패해도 예외 없이 빈 글자와 사유를 돌려줘요."""
    if _T0[0] is None: _T0[0] = time.time()
    eng = _engine()
    if not eng: return '', 'OCR 못 씀: ' + (_ENG[1] or '')
    import numpy as np
    from PIL import Image
    out, n = [], 0
    for p in paths:
        if time.time() - _T0[0] > BUDGET['ocr_s']: out.append('[OCR 시간 한도로 남은 이미지 생략]'); break
        try:
            im = Image.open(p); im.seek(0); im = im.convert('RGB')
            if min(im.size) < 200: continue   # 아이콘·작은 배너
            if im.width > 1600: im = im.resize((1600, int(im.height * 1600 / im.width)))
            for t in _tiles(im):
                r = eng(np.array(t)[:, :, ::-1])
                out += list(r.txts or [])
            n += 1
        except Exception as e:
            out.append(f'[{os.path.basename(p)} 읽기 실패: {str(e)[:60]}]')
    return '\n'.join(out), f'이미지 {n}장 OCR'

PROMPT = ('이 이미지들은 한국 쇼핑몰의 완본체 PC 판매 글 사양표예요. 글 제목: "{title}"\n'
          '이미지에 보이는 사양만 JSON 하나로 답해요(추측 금지, 안 보이면 null). 구성이 여러 개면 configs 배열에 구성마다 하나씩.\n'
          '{{"configs":[{{"cpu":"예: 14400F, 7800X3D","gpu":"예: RTX 5060 Ti","vram_gb":8,"ram_total_gb":32,"ram_type":"DDR5","ram_clock":6000,"ram_cl":30,'
          '"board":"제조사 모델","ssd":"제조사 모델 용량","psu":"제조사 모델 W 등급","case":"모델"}}]}}')

# 시도 순서: Secrets GEMINI_MODELS(쉼표 구분)가 있으면 그것, 없으면 아래 순서. 한 번 한도 오류(429 등)가 난 모델은 그 실행 동안 건너뛰어요.
DEFAULT_MODELS = ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-flash-lite-latest', 'gemini-3.6-flash', 'gemini-flash-latest',
                  'gemini-3.8-flash', 'gemini-2.5-flash-lite', 'gemini-2.5-flash', 'gemma-4-31b-it', 'gemma-4-26b-a4b-it']
MODELS = lambda: [m.strip() for m in os.environ.get('GEMINI_MODELS', '').split(',') if m.strip()] or DEFAULT_MODELS
_DEAD = set()
_G0 = [None]

def _pil():
    """Pillow를 불러와요. 없으면 설치(OCR을 안 쓴 회차엔 아직 안 깔려 있어서 2026-12-11 저녁 회차가 여기서 멈췄음)."""
    try:
        from PIL import Image
    except ImportError:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', 'pillow'], capture_output=True, text=True, timeout=120)
        from PIL import Image
    return Image

def img_parts(paths, most=4, width=1200, total_mb=12):
    """이미지 파일들을 Gemini inline_data 조각으로(가로 1200px JPEG, 합계 12MB까지). 이미지가 없거나 Pillow를 못 쓰면 빈 목록."""
    if not paths: return []
    try: Image = _pil()
    except Exception: return []
    out, size = [], 0
    for p in paths:
        if len(out) >= most: break
        try:
            im = Image.open(p); im.seek(0); im = im.convert('RGB')
            if min(im.size) < 200: continue
            if im.width > width: im = im.resize((width, int(im.height * width / im.width)))
            buf = io.BytesIO(); im.save(buf, 'JPEG', quality=85); b = buf.getvalue()
            if size + len(b) > total_mb * 1e6: break
            size += len(b); out.append({'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(b).decode()}})
        except Exception:
            continue
    return out

def call(parts, tag='Gemini'):
    """Gemini에 parts(글자·이미지 조각)를 보내 JSON(dict)을 받아요. 모델별 한도 오류(429 등)면 다음 모델. 실패하면 (None, 사유)."""
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key: return None, 'Gemini 키 없음'
    if BUDGET['gemini_n'] <= 0: return None, 'Gemini 회차 한도'
    BUDGET['gemini_n'] -= 1
    if _G0[0] is None: _G0[0] = time.time()
    last = []
    for model in MODELS():
        if model in _DEAD: continue
        if time.time() - _G0[0] > BUDGET['gemini_s']: last.append('시간 한도'); break
        cfg = {'temperature': 0} if model.startswith('gemma') else {'responseMimeType': 'application/json', 'temperature': 0}   # Gemma는 JSON 모드가 없을 수 있음
        body = json.dumps({'contents': [{'parts': parts}], 'generationConfig': cfg}).encode()
        req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent', data=body,
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.load(r)
            txt = ''.join(x.get('text', '') for x in d['candidates'][0]['content']['parts'])
            m = re.search(r'\{.*\}', txt, re.S)
            return json.loads(m.group(0) if m else txt), f'{tag}({model})'
        except urllib.error.HTTPError as e:
            # 키를 다른 프로젝트와 같이 써서 한도가 찼을 수 있어요(사용자 안내 2026-12-08). 한도는 모델마다 따로라 오류(429 한도·404 없는 모델 등)가 나면 다음 모델로.
            last.append(f'{model} {e.code}'); _DEAD.add(model); continue
        except Exception as e:
            last.append(f'{model} {str(e)[:40]}'); _DEAD.add(model); continue
    return None, 'Gemini 실패(' + ', '.join(last[-4:]) + ')'

def gemini(paths, title):
    """OCR이 제목과 다를 때 이미지(최대 4장)만 Gemini로 다시 읽어요. (dict 또는 None, 메모)"""
    ims = img_parts(paths)
    if not ims: return None, 'Gemini에 보낼 이미지 없음'
    g, note = call([{'text': PROMPT.format(title=title.replace('"', "'"))}] + ims)
    return g, (note + '로 다시 읽음' if g is not None else note)
