# index.html, README.md, subjects/*.md 생성 스크립트 (tools 폴더에서 python3 gen.py)
# PRETENDARD_WOFF2=<PretendardVariable.woff2 경로>를 주면 글꼴을 넣은 미리보기용 matrix.html도 만든다.
import sys, html, json, os, base64, subprocess, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import PROCESSES, KNOWLEDGE, CELLS, PATHS, TOPIC_TEMPLATES, TOPIC_LENS, TOPIC_RELATED, CELL_DETAIL
from subjects import SUBJECTS as _S1
from subjects_common2 import SUBJECTS_COMMON2
from subjects_general import SUBJECTS_GENERAL
from subjects_career import SUBJECTS_CAREER
from subjects_convergence import SUBJECTS_CONVERGENCE
from subjects_etc import SUBJECTS_ETC
from subjects_more import SUBJECTS_MORE
from subjects_arts import SUBJECTS_ARTS
from subjects_arts2 import SUBJECTS_ARTS2
from subjects_life2 import SUBJECTS_LIFE2
from subjects_gyoyang import SUBJECTS_GYOYANG
from subjects_lang import SUBJECTS_LANG
from fusion import FUSION_TYPES
from sources import SOURCES, LEVELS, REVIEWED, SCAFFOLD, source_text
from assess import ASSESS
from fill import FILL
from guide import GUIDE_INTRO, GUIDE_STEPS, GUIDE_EXAMPLES, GUIDE_NOTES
from pyeonje import GRADES, COLS, GROUP_COL, AREA_CLASS, placed, rows as plan_rows
# 고1 공통은 1학기 과목 바로 뒤에 같은 교과의 2학기 과목을 두고, 과학탐구실험은 끝에 둔다
_PAIR = {s.get('pair', s['id']): s for s in SUBJECTS_COMMON2}
_S1 = [x for s in _S1 for x in (s, _PAIR.pop(s['id'], None)) if x] + list(_PAIR.values())
for _s in _S1: _s.setdefault('group', '고1 공통')
# 국수영사과 밖 교과는 체육·예술 → 생활·교양 순서로 둔다
_ORDER = ['체육', '음악', '미술', '연극', '기술·가정', '정보', '한문', '교양', '제2외국어']
_ETC = sorted(SUBJECTS_ETC + SUBJECTS_ARTS + SUBJECTS_ARTS2 + SUBJECTS_LIFE2 + SUBJECTS_GYOYANG + SUBJECTS_LANG, key=lambda x: _ORDER.index(x['area']))
# 나중에 넣은 과목: 고1 공통은 같은 교과 과목 뒤에, 나머지는 같은 과목군 끝에 둔다
def _insert_after_area(lst, extra):
    for x in extra:
        i = max((j for j, y in enumerate(lst) if y.get('area') == x['area']), default=len(lst) - 1)
        lst.insert(i + 1, x)
    return lst
_MORE = {g: [x for x in SUBJECTS_MORE if x['group'] == g] for g in ('고1 공통', '일반선택', '진로선택', '융합선택')}
_S1 = _insert_after_area(_S1, _MORE['고1 공통'])
SUBJECTS = _S1 + _insert_after_area(list(SUBJECTS_GENERAL), _MORE['일반선택']) + _insert_after_area(list(SUBJECTS_CAREER), _MORE['진로선택']) + _insert_after_area(list(SUBJECTS_CONVERGENCE), _MORE['융합선택']) + _ETC
# 과목군(고1 공통 → 일반 → 진로 → 융합) 순서를 지키되 같은 과목군 안의 순서는 그대로 둔다
SUBJECTS.sort(key=lambda x: ['고1 공통', '일반선택', '진로선택', '융합선택'].index(x['group']))
assert len({s['id'] for s in SUBJECTS}) == len(SUBJECTS), '과목 id가 겹칩니다'
GROUPS = list(dict.fromkeys(s['group'] for s in SUBJECTS))
SUBJ_BY_ID = {s['id']: s for s in SUBJECTS}
# 평가도구를 근거로 더한 활동(tools/assess.py)을 과목 칸 활동 뒤에 붙인다. 활동의 성취기준은 그 칸에 놓인 것이어야 한다
for _sid, _cells in list(ASSESS.items()) + list(FILL.items()):
    _s = SUBJ_BY_ID[_sid]
    for _k, _acts in _cells.items():
        _here = {c for c, _, cs in _s['standards'] if _k in cs}
        for _a in _acts:
            _cs = {x.strip() for x in _a[1].split(',')}
            assert _cs <= _here, f'평가도구 활동의 성취기준이 이 칸에 없음: {_sid} {_k} {_a[0]} {_cs - _here}'
        _s['cells'].setdefault(_k, []).extend(_acts)
REVIEWED = REVIEWED | set(ASSESS)
# 과목 성취기준이 놓인 칸: 이 칸에만 과목 활동과 예시를 보인다(목표가 없는 칸을 활동으로 억지로 채우지 않는다)
_PLACED = placed()
for _s in SUBJECTS:
    assert _PLACED.get(_s['name']) == GROUP_COL[_s['group']], f'편제표 열 불일치: {_s["name"]} {_s["group"]} {_PLACED.get(_s["name"])}'
# 국어·수학·영어·사회·과학 편제표 과목 중 매트릭스에 아직 없는 과목(출처 안내에 자동으로 적는다)
_NAMES = {_s['name'] for _s in SUBJECTS}
MISSING = [nm for _, name, cols in plan_rows() if name in AREA_CLASS for col in cols for nm, _ in col if nm not in _NAMES]
MISSING_TXT = ('원문을 구하지 못했거나 대체 이수 과목인 ' + '·'.join(MISSING) + f'({len(MISSING)}과목)은 아직 넣지 않았습니다.') if MISSING else ''
# 과목 칸의 활동은 그 칸에 놓인 성취기준을 하나 이상 근거로 삼아야 한다(화면은 근거가 맞는 활동만 보인다)
for _s in SUBJECTS:
    _by = {}
    for _c, _, _cells in _s['standards']:
        for _k in _cells: _by.setdefault(_k, set()).add(_c)
    for _k, _codes in _by.items():
        _refs = [set(r.strip() for r in a[1].split(',') if r.strip()) for a in _s['cells'].get(_k, [])]
        assert any(r & _codes for r in _refs), f'칸 활동 근거 없음: {_s["id"]} {_k}'
# 성취기준이 놓인 칸마다 그 성취기준을 근거로 한 활동이 있는지 본다.
# 빈 짝(성취기준, 칸)은 tools/gaps.tsv에 적고, 평가도구로 검토를 마친 과목(REVIEWED)은 빈 짝이 있으면 멈춘다.
GAPS = []
for _s in SUBJECTS:
    for _c, _, _cells in _s['standards']:
        for _k in _cells:
            _refs = [set(r.strip() for r in a[1].split(',') if r.strip()) for a in _s['cells'].get(_k, [])]
            if not any(_c in r for r in _refs): GAPS.append((_s['id'], _s['name'], f"{_s['prefix']}{_s.get('sep', '-')}{_c}", _k))
    for _k, _acts in _s['cells'].items():
        for _a in _acts:
            if len(_a) > 2: source_text(_a[2])
# 2단계부터는 모든 과목에서 빈 짝을 허용하지 않는다
assert not GAPS, f'성취기준이 놓였는데 그 성취기준의 활동이 없는 칸: {GAPS[:10]}'
def valid_cells(s): return {k for _, _, cells in s['standards'] for k in cells}
# 융합 탐구 예시의 칸은 그 성취기준이 실제로 배치된 칸이어야 한다
for _t in FUSION_TYPES:
    for _e in _t['examples']:
        for _sid, _c, _k in _e['subjects']:
            _st = next((x for x in SUBJ_BY_ID[_sid]['standards'] if x[0] == _c), None)
            assert _st and _k in _st[2], f'융합 예시 칸 오류: {_e["title"]} {_sid} {_c} {_k}'
# 탐구 첫걸음 예시의 칸은 그 과목 성취기준이 배치된 칸이어야 한다
for _ex in GUIDE_EXAMPLES:
    _gv = {k for _, _, cells in SUBJ_BY_ID[_ex['subject']]['standards'] for k in cells}
    for _k, _ in _ex['steps']: assert _k in _gv, f'탐구 첫걸음 예시 칸 오류: {_ex["title"]} {_k}'
# 과목별 칸 예시: tools/detail/<과목 id>.txt (@칸, T 제목, Q 탐구 질문, S 단계 ;; 단계, O 산출물, R 세특 예시)
def load_detail(sid):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'detail', sid + '.txt')
    if not os.path.exists(path): return None
    d, k = {}, None
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if not line: continue
        if line.startswith('@'): k = line[1:]; d[k] = {}; continue
        tag, _, rest = line.partition(' ')
        d[k][tag.lower()] = [x.strip() for x in rest.split(';;')] if tag == 'S' else rest
    # 24칸을 모두 쓰거나(초기 과목), 성취기준이 놓인 칸만 쓴다(빈칸은 화면에 나오지 않으므로). 범위는 아래 점검에서 확인
    assert len(d) == len(set(d)) and all(set(v) == {'t', 'q', 's', 'o', 'r'} for v in d.values()), sid + ' 예시 파일 형식 오류'
    return d
def code(s, c): return f"{s['prefix']}{s.get('sep', '-')}{c}"
def adapt_path(steps, placed):
    """탐구 경로의 칸 가운데 과목 성취기준이 없는 칸을 가까운 칸으로 바꾼다.
    인지 과정 열은 원래 칸과 한 칸 이내이면서 앞 단계보다 뒤로 가지 않고, 지식 행 차이는 작을수록 좋다.
    같은 칸은 두 번 쓰지 않으며, 맞는 칸이 없으면 그 단계를 뺀다. 반환: [[칸, 원래 칸(바꾸지 않았으면 '')], ...]"""
    R, P = 'ABCD', '123456'
    col = lambda c: P.index(c[1])
    out, used = [], {c for c in steps if c in placed}
    for i, st in enumerate(steps):
        prev = col(out[-1][0]) if out else -1
        if st in placed and col(st) >= prev: out.append([st, '']); continue
        nxt = min([col(c) for c in steps[i + 1:] if c in placed] or [5])
        cand = [c for c in placed if c not in used and prev <= col(c) <= nxt and abs(col(c) - col(st)) <= 1
                and abs(R.index(c[0]) - R.index(st[0])) <= 2]
        if not cand: continue
        c = min(cand, key=lambda c: (2 * abs(col(c) - col(st)) + abs(R.index(c[0]) - R.index(st[0])), c))
        used.add(c); out.append([c, st])
    return out
E = html.escape

def minimap():
    # 작은 화면(640px 이하) 전용: 24칸을 기호만 적은 지도로 보여 주고, 누른 칸만 아래에 카드로 펼친다(큰 화면에서는 CSS로 숨김)
    o = ['<div class="mm" id="mm" role="group" aria-label="24칸 지도"><span></span>']
    o += [f'<b>{ko}</b>' for _, ko, *_ in PROCESSES]
    for kc, ko, *_ in KNOWLEDGE:
        o.append(f'<b class="r">{ko.replace(" 지식", "")}</b>')
        o += [f'<button type="button" class="p{pc}" data-c="{kc}{pc}" aria-pressed="false">{kc}{pc}</button>' for pc, *_ in PROCESSES]
    o.append('</div><div class="mm-bar"><b id="mm-title"></b><span><button type="button" id="mm-prev">‹ 이전</button><button type="button" id="mm-next">다음 ›</button></span></div>')
    return ''.join(o)
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')

CSS = """
<title>블룸 교과탐구활동 매트릭스</title>
<meta name="description" content="블룸의 개정 교육목표 분류(지식 4차원 × 인지 과정 6단계) 24칸에 2022 개정 교육과정 155과목 성취기준을 배치하고, 과목별 탐구활동과 세특 기재 예시를 추천합니다.">
<!-- 카카오톡·SNS 링크 미리보기(og.png 원본은 tools/og.html) -->
<meta property="og:type" content="website">
<meta property="og:site_name" content="봉일천고 진로진학 자료실">
<meta property="og:title" content="블룸의 개정 교육목표 분류로 보는 교과탐구활동 추천 매트릭스">
<meta property="og:description" content="155과목 성취기준을 24칸에 배치하고 과목별 탐구활동·세특 기재 예시, 과목 융합 탐구, 2022 개정 일반고 편제표를 함께 제공합니다.">
<meta property="og:url" content="https://2023swhs3rd-a11y.github.io/matrix/">
<meta property="og:image" content="https://2023swhs3rd-a11y.github.io/matrix/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="블룸의 개정 교육목표 분류로 보는 교과탐구활동 추천 매트릭스">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><path d='M4 13c9-4 19-3 26 2v38c-7-5-17-6-26-2z' fill='%232b67a8'/><path d='M60 13c-9-4-19-3-26 2v38c7-5 17-6 26-2z' fill='%235b8fd0'/><circle cx='41' cy='36' r='12' fill='%23fff' stroke='%231d2733' stroke-width='5'/><path d='M50 45l9 9' stroke='%231d2733' stroke-width='7' stroke-linecap='round'/></svg>">
<meta name="claude:viewport-fit-sides" content="cover">
%%FONT%%
<style>
/* 레이아웃: 머리말 → 탐구 설계 예시(탐구 경로 · 과목 융합 탐구 탭) → 과목 탭 → 4×6 매트릭스(가로 스크롤) → 과목 성취기준 목록 → 활용 안내 */
:root{
  --bg:#f6f7f9; --surface:#ffffff; --fg:#1d2430; --muted:#5b6575; --line:#d9dee6;
  --accent-ink:#ffffff;
  --c-base:#3f5a78; --c-kor:#b0413a; --c-math:#2b67a8; --c-eng:#7046a8; --c-soc:#9a5b00; --c-sci:#1f7a52; --c-his:#845537; --c-eth:#5b6a1e; --c-art:#a3416f; --c-life:#2f7480; --c-lang:#4a55a2;
  --hl:#f2c14e;
  --display:"Pretendard Variable", Pretendard, -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
  --body:"Pretendard Variable", Pretendard, -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
  --bg:#12161c; --surface:#1a2029; --fg:#e4e8ee; --muted:#9aa4b2; --line:#2c3542; --accent-ink:#0f1620;
  --c-base:#9fb6d0; --c-kor:#ef9a8f; --c-math:#8ab8ec; --c-eng:#bfa3e6; --c-soc:#e9b067; --c-sci:#7fd0a7; --c-his:#d1a587; --c-eth:#c4d27f; --c-art:#eba0c4; --c-life:#86cbd5; --c-lang:#a3abeb; --hl:#d9a93a; color-scheme:dark}}
:root[data-theme="dark"]{
  --bg:#12161c; --surface:#1a2029; --fg:#e4e8ee; --muted:#9aa4b2; --line:#2c3542; --accent-ink:#0f1620;
  --c-base:#9fb6d0; --c-kor:#ef9a8f; --c-math:#8ab8ec; --c-eng:#bfa3e6; --c-soc:#e9b067; --c-sci:#7fd0a7; --c-his:#d1a587; --c-eth:#c4d27f; --c-art:#eba0c4; --c-life:#86cbd5; --c-lang:#a3abeb; --hl:#d9a93a; color-scheme:dark}
/* 교과(국어·수학·영어·사회·과학·역사)마다 강조색 하나; 표의 칸 농도와 번호 배경은 그 색에서 섞어 만든다 */
body,.tab{--accent:var(--c-base)}
.a-kor{--accent:var(--c-kor)} .a-math{--accent:var(--c-math)} .a-eng{--accent:var(--c-eng)}
.a-soc{--accent:var(--c-soc)} .a-sci{--accent:var(--c-sci)} .a-his{--accent:var(--c-his)} .a-eth{--accent:var(--c-eth)} .a-art{--accent:var(--c-art)} .a-life{--accent:var(--c-life)} .a-lang{--accent:var(--c-lang)}
body{--chip:color-mix(in srgb,var(--accent) 14%,var(--surface));
  --l1:color-mix(in srgb,var(--accent) 5%,var(--surface)); --l2:color-mix(in srgb,var(--accent) 9%,var(--surface)); --l3:color-mix(in srgb,var(--accent) 13%,var(--surface));
  --l4:color-mix(in srgb,var(--accent) 17%,var(--surface)); --l5:color-mix(in srgb,var(--accent) 22%,var(--surface)); --l6:color-mix(in srgb,var(--accent) 27%,var(--surface))}
body{background:var(--bg);color:var(--fg);font-family:var(--body);font-size:15px;line-height:1.6;word-break:keep-all;overflow-wrap:break-word}
.wrap{max-width:1280px;margin:0 auto;padding-block:40px 64px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:grid;gap:36px}
.wrap>*{min-width:0}
header{display:grid;gap:10px}
header .lead{max-width:110ch}
.eyebrow{font-size:12px;letter-spacing:.08em;color:var(--accent);font-weight:600}
h1{font-family:var(--display);font-weight:800;letter-spacing:-.02em;font-size:clamp(26px,4vw,38px);line-height:1.25;margin:0;text-wrap:balance}
h2{font-family:var(--display);font-weight:700;letter-spacing:-.01em;font-size:22px;margin:0 0 4px;text-wrap:balance}
p{margin:0}
.lead{color:var(--muted)}
.picker{display:grid;gap:14px}
.topic{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.topic label{font-size:12px;font-weight:600;color:var(--muted);letter-spacing:.04em;margin-right:4px}
.topic input,.topic select,.topic button{font:inherit;font-size:14px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--fg);padding:7px 10px}
.topic input{flex:1 1 260px;min-width:0}
.topic button{background:var(--fg);color:var(--bg);border-color:var(--fg);font-weight:600;cursor:pointer}
.topic input:focus-visible,.topic select:focus-visible,.topic button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.mx .tpl{color:var(--muted);font-size:11px;font-weight:600;margin-right:4px}
.rel{margin-top:6px;font-size:12px;color:var(--muted)}
.rel b{font-weight:600;margin-right:4px}
.rel a{color:inherit}
.st td .subj{display:inline-block;font-size:12px;font-weight:600;margin-right:6px}
.areas{display:flex;flex-wrap:wrap;gap:4px;align-items:center}
.areas .sep{width:1px;height:20px;background:var(--line);margin:0 6px}
.area-tab{--accent:var(--c-base);font:inherit;font-size:15px;font-weight:700;color:var(--muted);background:none;border:1px solid transparent;border-radius:10px;padding:7px 14px;cursor:pointer}
.area-tab::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--accent);margin-right:7px;vertical-align:2px}
.area-tab small{font-weight:500;font-size:12px;margin-left:5px;opacity:.75}
.area-tab:hover{color:var(--fg)}
.area-tab[aria-selected="true"]{color:var(--fg);background:color-mix(in srgb,var(--accent) 14%,var(--surface));border-color:color-mix(in srgb,var(--accent) 45%,var(--line))}
.area-tab:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.panel{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px 28px;padding:16px 18px;border:1px solid color-mix(in srgb,var(--accent) 30%,var(--line));border-top:3px solid color-mix(in srgb,var(--accent) 60%,var(--line));border-radius:12px;background:color-mix(in srgb,var(--accent) 4%,var(--surface))}
.panel[hidden]{display:none}
.col h3{margin:0 0 8px;font-size:12px;font-weight:600;color:var(--muted);letter-spacing:.04em}
.col h3 span{font-weight:400;margin-left:6px}
.col div{display:flex;flex-wrap:wrap;gap:6px}
.tab{font:inherit;font-size:14px;font-weight:600;border:1px solid color-mix(in srgb,var(--accent) 25%,var(--line));background:var(--surface);color:var(--fg);border-radius:999px;padding:5px 12px;cursor:pointer}
.tab:hover{background:color-mix(in srgb,var(--accent) 7%,var(--surface))}
.tab::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--accent);margin-right:6px;vertical-align:1px}

h1 a{color:inherit;text-decoration:none}
/* 제목: 넓은 화면은 한 줄, 좁아지면 두 덩어리 사이에서만 줄을 바꾼다 */
h1 a span{display:inline-block}
h1 a:hover{text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:6px}
h1 a:focus-visible{outline:2px solid var(--accent);outline-offset:4px;border-radius:4px}
.tab small{font-weight:400;color:var(--muted);margin-left:4px}
.tab[aria-pressed="true"]{background:color-mix(in srgb,var(--accent) 18%,var(--surface));border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}
.tab:focus-visible,.std-cell:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.subject-note{font-size:13px;color:var(--muted);margin-top:10px}
.scroller{overflow-x:auto;border:1px solid var(--line);border-radius:6px;background:var(--surface)}
table.mx{border-collapse:collapse;width:100%;min-width:1080px;table-layout:fixed}
.mx th,.mx td{border:1px solid var(--line);vertical-align:top;text-align:left;padding:12px}
.mx thead th{background:var(--surface);font-weight:600}
.mx thead th .ko{display:block;font-family:var(--display);font-size:18px;font-weight:700}
.en{font-size:11px;letter-spacing:.06em;color:var(--muted);text-transform:uppercase}
.mx thead th .def{display:block;font-weight:400;font-size:12px;color:var(--muted);margin-top:4px;line-height:1.45}
.mx thead th .vb{display:block;font-weight:500;font-size:12px;color:var(--accent);margin-top:6px}
.mx thead th .lvl{display:inline-block;font-weight:600;font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:1px 8px;margin-top:8px;background:var(--surface)}
.corner{width:150px;font-size:12px;color:var(--muted);font-weight:500}
.dim{background:var(--surface)}
.dim .ko{display:block;font-family:var(--display);font-size:17px;font-weight:700}
.dim .def{display:block;font-size:12px;color:var(--muted);margin-top:4px;line-height:1.45}
.mx td{font-size:13.5px}
.mx td.p1{background:var(--l1)} .mx td.p2{background:var(--l2)} .mx td.p3{background:var(--l3)}
.mx td.p4{background:var(--l4)} .mx td.p5{background:var(--l5)} .mx td.p6{background:var(--l6)}
.code{font-size:11px;font-weight:700;color:var(--accent);font-variant-numeric:tabular-nums;letter-spacing:.04em}
.mx ul{margin:4px 0 8px;padding-left:16px;display:grid;gap:4px}
.ref{display:inline-block;font-size:11px;font-variant-numeric:tabular-nums;color:var(--accent);background:var(--chip);border-radius:4px;padding:0 5px;margin-left:4px;white-space:nowrap}
.ref[data-code]{cursor:help}
.ref:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.stds .ref{margin:0 4px 0 0}
.stds .ref.main{font-weight:700;box-shadow:inset 0 0 0 1px var(--accent)}
.tip{position:fixed;z-index:20;max-width:min(360px,calc(100vw - 32px));background:var(--fg);color:var(--bg);font-size:13px;line-height:1.5;padding:8px 10px;border-radius:6px;box-shadow:0 4px 16px rgba(0,0,0,.18);pointer-events:none}
.tip b{display:block;font-size:11px;letter-spacing:.03em;opacity:.75;margin-bottom:2px}
.out,.stds{font-size:12px;color:var(--muted);border-top:1px dashed var(--line);padding-top:6px;margin-top:6px}
.out b,.stds b{font-weight:600;color:var(--fg)}
.mx td.on{outline:3px solid var(--hl);outline-offset:-3px}
.axis{font-size:12px;color:var(--muted);margin-top:8px}
table.st{border-collapse:collapse;width:100%;min-width:640px;background:var(--surface)}
.st th,.st td{border-bottom:1px solid var(--line);padding:10px 12px;text-align:left;vertical-align:top;font-size:14px}
.st th{font-size:12px;color:var(--muted);font-weight:600}
.st td.c{white-space:nowrap;font-variant-numeric:tabular-nums;font-weight:600;color:var(--accent);font-size:13px}
.st td.k{white-space:nowrap}
.std-cell{font:inherit;font-size:12px;font-weight:600;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:4px;padding:1px 7px;margin:0 4px 4px 0;cursor:pointer}
.std-cell.main{border-color:var(--accent)}
.std-cell span{font-weight:400;color:var(--muted);margin-left:3px}
.paths{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}
.path{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:16px;display:grid;gap:8px;text-align:left;font:inherit;color:inherit;cursor:pointer}
.path:hover,.path[aria-pressed="true"]{border-color:var(--accent)}
.path[aria-pressed="true"]{background:color-mix(in srgb,var(--accent) 6%,var(--surface))}
.path:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.path h3{margin:0;font-size:16px}
.steps{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-variant-numeric:tabular-nums;font-size:13px;font-weight:600;color:var(--accent)}
.steps span.s{border:1px solid var(--line);border-radius:4px;padding:1px 6px;background:var(--bg)}
.steps span.s.alt{border-style:dashed;border-color:var(--accent)}
.path .alt-note{font-size:12.5px;color:var(--muted);margin:0}
.path .alt-note[hidden]{display:none}
.path p{font-size:13.5px;color:var(--muted)}
.guide{display:grid;gap:10px}
.guide li{max-width:120ch}
.guide ol{margin:0;padding-left:20px;display:grid;gap:6px}
footer a{color:var(--fg);text-underline-offset:2px}
footer .links b{color:var(--fg);margin-right:4px}
footer{font-size:12px;color:var(--muted);display:grid;gap:6px}
footer p{max-width:140ch}
.part{font-size:12px;color:var(--muted);margin-top:6px}
.part b{display:inline-block;font-size:11px;font-weight:700;color:var(--accent-ink);background:var(--accent);border-radius:4px;padding:0 5px;margin-right:4px}
.mx tbody td{cursor:pointer}
.mx tbody td:hover{box-shadow:inset 0 0 0 2px color-mix(in srgb,var(--accent) 40%,transparent)}
.more{display:block;margin-top:8px;font:inherit;font-size:12px;font-weight:600;color:var(--accent);background:none;border:1px solid color-mix(in srgb,var(--accent) 45%,var(--line));border-radius:6px;padding:3px 8px;cursor:pointer}
.more:hover{background:var(--chip)}
.src{display:inline-block;font-size:10.5px;color:var(--muted,#666);border:1px solid currentColor;border-radius:4px;padding:0 4px;margin-left:4px;white-space:nowrap;vertical-align:1px}
.src-full{font-size:12px;color:var(--muted,#666);margin-top:2px}
.info{display:grid;grid-template-columns:auto 1fr;gap:8px 12px;margin-top:14px;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--bg);font-size:13px;line-height:1.6}
.info dt{font-size:11.5px;font-weight:700;color:var(--accent);background:var(--chip);border-radius:999px;padding:2px 9px;height:fit-content;white-space:nowrap}
.info dd{margin:0}
.more:focus-visible,.dlg-x:focus-visible,.copy:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.dlg{width:min(760px,calc(100vw - 32px));max-height:calc(100vh - 48px);padding:0;border:1px solid var(--line);border-radius:14px;background:var(--surface);color:var(--fg);box-shadow:0 18px 48px rgba(0,0,0,.25)}
.dlg::backdrop{background:rgba(15,20,28,.45)}
.dlg-head{position:sticky;top:0;display:flex;justify-content:space-between;gap:12px;align-items:flex-start;padding:18px 20px 12px;background:var(--surface);border-bottom:1px solid var(--line)}
.dlg-head h2{margin:2px 0 0;font-size:19px}
.dlg-head p{margin:4px 0 0;font-size:13px;color:var(--muted)}
.dlg-x{flex:none;font:inherit;font-size:22px;line-height:1;width:36px;height:36px;border-radius:8px;border:1px solid var(--line);background:none;color:var(--fg);cursor:pointer}
.dlg-body{padding:6px 20px 20px}
.dlg-body h3{font-size:15px;margin:18px 0 8px}
.dlg-body h3 small{font-weight:500;color:var(--muted);margin-left:6px;font-size:12px}
.callout{border:1px solid color-mix(in srgb,var(--accent) 28%,var(--line));background:color-mix(in srgb,var(--accent) 6%,var(--surface));border-radius:12px;padding:14px 16px;font-size:13.5px;line-height:1.65;margin-top:16px}
.callout>b:first-child{display:flex;align-items:center;gap:8px;margin-bottom:4px;color:var(--fg)}
.callout>b:first-child::before{content:"";flex:none;width:8px;height:8px;border-radius:50%;background:var(--accent)}
.callout ul{margin:10px 0 0;padding:0;list-style:none;display:grid;gap:6px}
.callout li{background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:6px 10px}
.ex{border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-top:10px;background:var(--surface)}
.ex h4{margin:0;font-size:14.5px}
.ex .q{margin:4px 0 6px;font-size:13.5px;color:var(--accent);font-weight:600}
.ex ol{margin:0;padding-left:18px;font-size:13.5px;display:grid;gap:2px}
.ex .o{margin:6px 0 0;font-size:12.5px;color:var(--muted)}
.rec{display:flex;gap:10px;align-items:flex-start;border:1px solid var(--line);background:var(--bg);border-radius:12px;padding:12px 14px;margin-top:8px;font-size:13.5px;line-height:1.65}
.rec p{margin:0;flex:1}
.rec .by{display:block;font-size:11.5px;color:var(--muted);margin-bottom:2px}
.copy{flex:none;font:inherit;font-size:12px;color:var(--muted);background:none;border:1px solid var(--line);border-radius:6px;padding:2px 8px;cursor:pointer}
.dlg-guide{font-size:12.5px;color:var(--muted);margin:0 0 4px}
.dlg-guide b{color:var(--fg);font-weight:600}
.other{margin-top:14px;border-top:1px solid var(--line);padding-top:10px}
.other summary{cursor:pointer;font-size:13.5px;font-weight:600;color:var(--accent)}
.dlg-note{font-size:12px;color:var(--muted);margin-top:14px}
/* 성취기준이 없는 칸: 과목 활동을 비워 두고 이유만 짧게 보인다 */
.mx td.na,.mx tbody td.na:hover{background:var(--surface);cursor:default;box-shadow:none}
/* 탐구 설계 예시: 탭(탐구 경로 · 과목 융합 탐구) */
.explore{display:grid;gap:12px;position:relative}
.ex-fold{position:absolute;top:6px;right:0;font:inherit;font-size:13px;font-weight:600;color:var(--muted);background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:4px 12px;cursor:pointer}
.ex-fold:hover{color:var(--fg)}
.ex-fold::after{content:" ▴"}
.explore.folded .ex-fold::after{content:" ▾"}
.explore.folded [role=tabpanel]{display:none}
.explore.folded .ex-tabs button[aria-selected="true"]{color:var(--muted);border-bottom-color:transparent;background:none}
.explore>*,.explore [role=tabpanel]{min-width:0}
.ex-tabs{display:flex;flex-wrap:wrap;gap:4px;border-bottom:1px solid var(--line)}
.ex-tabs button{font:inherit;font-size:15px;font-weight:700;color:var(--muted);background:none;border:0;border-bottom:3px solid transparent;padding:8px 14px;margin-bottom:-1px;cursor:pointer;white-space:nowrap}
.ex-tabs button:hover{color:var(--fg)}
.ex-tabs button[aria-selected="true"]{color:var(--c-base);border-bottom-color:var(--c-base);background:color-mix(in srgb,var(--c-base) 6%,transparent);border-radius:6px 6px 0 0}
.ex-tabs button:focus-visible{outline:2px solid var(--fg);outline-offset:-2px}
.fu-ref{font-size:12.5px;color:var(--muted);border-top:1px dashed var(--line);padding-top:6px;margin:8px 0 0}
.fu-ref b{color:var(--fg);font-weight:600;margin-right:4px}
.fu-intro{display:grid;gap:6px;max-width:120ch;font-size:14.5px}
.fu-how{font-size:13px;color:var(--muted)}
.fu-types{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
.fu-types button{font:inherit;font-size:14px;font-weight:600;border:1px solid var(--line);background:var(--surface);color:var(--fg);border-radius:999px;padding:5px 14px;cursor:pointer}
.fu-types button[aria-pressed="true"]{background:color-mix(in srgb,var(--c-base) 16%,var(--surface));color:var(--fg);border-color:var(--c-base)}
.fu-types button:focus-visible,.fu-show:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.fu-type{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px 24px;align-items:start;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.fu-type h3{margin:0;font-size:17px}
.fu-type .where{font-size:12.5px;color:var(--muted);margin:2px 0 8px}
.fu-tip{background:var(--bg);border-radius:8px;padding:8px 10px;margin-top:8px;font-size:13px}
.mini{display:grid;grid-template-columns:auto repeat(6,22px);gap:2px;font-size:10px;color:var(--muted);font-variant-numeric:tabular-nums;align-items:center;justify-items:center}
.mini i{width:22px;height:18px;border-radius:3px;background:var(--bg);border:1px solid var(--line);font-style:normal}
.mini i.on{background:var(--c-base);border-color:var(--c-base)}
.mini i.s0{background:var(--ca);border-color:var(--ca)} .mini i.s1{background:var(--cb);border-color:var(--cb)} .mini i.s01{background:linear-gradient(135deg,var(--ca) 50%,var(--cb) 50%);border-color:var(--fg)}
.fu-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:14px;margin-top:14px}
.fu-ex{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:16px 18px;display:grid;gap:10px;align-content:start}
.fu-ex h4{margin:0;font-size:16px}
.fu-ex .q{font-size:13.5px;font-weight:600;color:var(--fg);border-left:3px solid var(--fg);padding-left:8px}
.fu-sub{display:grid;gap:6px}
.fu-top{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:start}
.fu-sub div{display:grid;grid-template-columns:auto 1fr;gap:2px 10px;font-size:13px;align-items:baseline}
.fu-sub .nm{font-weight:700;color:var(--accent)}
.fu-sub .nm::before{content:"";display:inline-block;width:8px;height:8px;border-radius:2px;background:var(--accent);margin-right:6px;vertical-align:1px}
.fu-sub .st{color:var(--muted);grid-column:2}
.fu-sub .cl{font-size:12px;font-weight:600;font-variant-numeric:tabular-nums}
.fu-ex h5{margin:0;font-size:12.5px;color:var(--muted);font-weight:600}
.fu-ex ol,.fu-ex ul{margin:2px 0 0;padding-left:18px;font-size:13.5px;display:grid;gap:3px}
.fu-ex .o{font-size:12.5px;color:var(--muted)}
.fu-show{justify-self:start;font:inherit;font-size:12.5px;font-weight:600;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:6px;padding:4px 10px;cursor:pointer}
.fu-show[aria-pressed="true"]{border-color:var(--fg)}
/* 탐구 첫걸음: 다섯 단계 카드 → 따라 해 보는 예시 → 유의점 */
.gd-intro{display:grid;gap:6px;max-width:120ch;font-size:14.5px;margin-bottom:16px}
.gd-steps{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.gd-step{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:14px;display:grid;gap:8px;align-content:start;font-size:13.5px;min-width:0}
.gd-step p{margin:0}
.gd-step ul{margin:0;padding-left:18px;display:grid;gap:4px;color:var(--muted)}
.gd-head{display:flex;gap:8px;align-items:center}
.gd-head h3{margin:0;font-size:16px}
.gd-n{flex:none;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-weight:700;font-size:13px;background:color-mix(in srgb,var(--accent) 14%,var(--surface));color:var(--fg);border:1px solid color-mix(in srgb,var(--accent) 45%,var(--line))}
.gd-check{font-size:13px;border-top:1px dashed var(--line);padding-top:6px}
.gd-check b{margin-right:4px}
.gd-show{justify-self:start;align-self:end;font:inherit;font-size:12.5px;font-weight:600;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:6px;padding:4px 10px;cursor:pointer}
.gd-show[aria-pressed="true"]{border-color:var(--fg)}
.gd-show:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.gd-ex{margin-top:16px;background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:16px;display:grid;gap:10px;font-size:14px}
.gd-ex h3{margin:0;font-size:16px}
.gd-sub{margin:0;color:var(--muted);font-size:13.5px}
.gd-picks{display:flex;flex-wrap:wrap;gap:6px}
.gd-pick{font:inherit;font-size:13.5px;font-weight:600;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:999px;padding:4px 14px;cursor:pointer}
.gd-pick[aria-pressed="true"]{background:color-mix(in srgb,var(--accent) 14%,var(--surface));border-color:color-mix(in srgb,var(--accent) 55%,var(--line))}
.gd-pick:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.gd-exitem{display:grid;gap:10px}
.gd-exitem[hidden]{display:none}
.gd-exitem h4{margin:0;font-size:15.5px}
.gd-exitem h4 small{font-size:13px;font-weight:500;margin-left:6px}
.gd-ex ol{margin:0;padding-left:20px;display:grid;gap:6px}
.gd-cell{font-size:12px;color:var(--muted);margin:0 4px;white-space:nowrap}
.gd-notes{margin-top:16px;font-size:13.5px;max-width:120ch}
.gd-notes h3{font-size:15px;margin:0 0 6px}
.gd-notes ul{margin:0;padding-left:18px;display:grid;gap:4px}
@media (max-width:640px){.fu-type{grid-template-columns:1fr}}
/* 편제표: 교과 행 × 공통·일반·진로·융합 열, 과목마다 등급 산출 표시 */
.pj-intro{display:grid;gap:6px;max-width:120ch;font-size:14.5px}
.pj-legend{display:flex;flex-wrap:wrap;gap:8px 16px;font-size:13px;margin:12px 0}
.pj-legend span{display:inline-flex;gap:6px;align-items:center}
.pj{width:100%;min-width:860px;border-collapse:collapse;background:var(--surface);font-size:13.5px}
.pj th,.pj td{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
.pj thead th{background:var(--bg);font-size:13px}
.pj thead th:nth-child(2),.pj td.c0{background:color-mix(in srgb,var(--c-base) 7%,var(--surface))}
.pj tbody th{white-space:nowrap;border-left:4px solid var(--accent);background:color-mix(in srgb,var(--accent) 12%,var(--surface))}
.pj tbody th small{display:block;font-weight:500;color:var(--muted);font-size:11.5px}
.pj tbody tr:hover td{background:color-mix(in srgb,var(--accent) 5%,var(--surface))}
.pj ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:4px 6px}
.pj li{display:inline-flex;align-items:center;gap:5px;border:1px solid color-mix(in srgb,var(--accent) 22%,var(--line));border-radius:6px;padding:2px 6px;background:var(--surface)}
.pj li a{color:var(--fg);text-decoration-color:color-mix(in srgb,var(--accent) 70%,transparent);text-underline-offset:3px}
.pj td.none{color:var(--muted);font-size:12px}
/* 등급 표시: 기본인 5등급은 옅게, 등급이 없는 과목은 색으로 드러낸다 */
.gb{font-size:10.5px;font-weight:700;border-radius:4px;padding:0 5px;line-height:1.6;white-space:nowrap;border:1px solid transparent}
.gb.g5{background:var(--bg);color:var(--muted);border-color:var(--line)}
.gb.ae{background:color-mix(in srgb,#2b67a8 14%,var(--surface));color:color-mix(in srgb,#2b67a8 75%,var(--fg));border-color:color-mix(in srgb,#2b67a8 35%,transparent)}
.gb.abc{background:color-mix(in srgb,#c07a12 14%,var(--surface));color:color-mix(in srgb,#c07a12 70%,var(--fg));border-color:color-mix(in srgb,#c07a12 35%,transparent)}
.gb.p{background:color-mix(in srgb,#2f8a5b 14%,var(--surface));color:color-mix(in srgb,#2f8a5b 70%,var(--fg));border-color:color-mix(in srgb,#2f8a5b 35%,transparent)}
.pj-note{font-size:12.5px;color:var(--muted);margin-top:10px;display:grid;gap:4px;max-width:140ch}

.swipe{display:none;font-size:12px;color:var(--muted);margin-bottom:6px}
.mm,.mm-bar{display:none}
/* 모바일: 탭 이름 줄임, 매트릭스 첫 열 고정·축소, 편제표는 교과별 카드로 */
@media (max-width:640px){
  .wrap{padding-block:24px 48px;gap:28px}
  .ex-tabs .wide{display:none}
  .ex-tabs button{padding:8px 10px;font-size:14.5px}
  .ex-fold{position:static;justify-self:end;order:-1}
  .info{grid-template-columns:1fr;gap:4px}
  .info dd{margin-bottom:6px}
  .info dt{justify-self:start}
  .swipe{display:block}
  table.mx{min-width:1240px}
  .mx th.corner{width:92px;font-size:11px;padding:10px 8px}
  .mx th,.mx td{padding:10px}
  .mx .corner,.mx th.dim{position:sticky;left:0;z-index:2;box-shadow:1px 0 0 var(--line)}
  .mx thead .corner{background:var(--surface)}
  .mx th.dim{padding:10px 8px}
  .mx th.dim .def{display:none}
  .mx th.dim .ko{font-size:15px}
  /* 작은 화면: 넓은 표 대신 24칸 지도(.mm) + 고른 칸 하나(td.sel)만 카드로 */
  .mm{display:grid;grid-template-columns:50px repeat(6,minmax(0,1fr));gap:4px;margin-bottom:12px;text-align:center}
  .mm b{font-size:11.5px;font-weight:600;color:var(--muted);align-self:center}
  .mm b.r{text-align:left}
  .mm button{min-height:44px;padding:0;border:1px solid var(--line);border-radius:8px;font:inherit;font-size:12.5px;font-weight:700;color:var(--fg);cursor:pointer}
  .mm button.p1{background:var(--l1)} .mm button.p2{background:var(--l2)} .mm button.p3{background:var(--l3)}
  .mm button.p4{background:var(--l4)} .mm button.p5{background:var(--l5)} .mm button.p6{background:var(--l6)}
  .mm button.na{background:var(--surface);color:var(--muted);opacity:.45;cursor:default}
  .mm button.on{box-shadow:inset 0 0 0 3px var(--hl)}
  .mm button[aria-pressed="true"]{outline:3px solid var(--accent);outline-offset:1px}
  .mm-bar{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px}
  .mm-bar b{font-family:var(--display);font-size:16px}
  .mm-bar span{display:flex;gap:6px;flex:none}
  .mm-bar button{min-height:40px;padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--fg);font:inherit;font-size:13px;cursor:pointer}
  table#mx{min-width:0;display:block}
  #mx thead,#mx th.dim{display:none}
  #mx tbody,#mx tr{display:block}
  #mx tbody td{display:none;border:0;padding:14px;font-size:15px;line-height:1.6}
  #mx tbody td.sel{display:block}
  .pj-wrap{border:0;background:none;overflow:visible}
  .pj{min-width:0;background:none}
  .pj thead{display:none}
  .pj,.pj tbody,.pj tr,.pj th,.pj td{display:block}
  .pj tr{border:1px solid var(--line);border-radius:10px;overflow:hidden;margin-bottom:12px;background:var(--surface)}
  .pj th,.pj td{border:0;border-top:1px solid var(--line)}
  .pj tbody th{border-top:0;border-left:4px solid var(--accent);display:flex;gap:8px;align-items:baseline}
  .pj tbody th small{display:inline}
  .pj td::before{content:attr(data-col);display:block;font-size:11.5px;font-weight:700;color:var(--muted);margin-bottom:4px}
  .pj td.none{display:none}
  .fu-top{grid-template-columns:1fr}
  .fu-top .mini,.fu-type .mini{justify-self:start}
  .fu-sub div{grid-template-columns:1fr}
  .fu-sub .st{grid-column:1}
}
</style>
"""

def cell_name(c):
    k = next(x for x in KNOWLEDGE if x[0] == c[0]); p = next(x for x in PROCESSES if x[0] == c[1])
    return f"{k[1].replace(' 지식', '')}·{p[1]}"

def payload():
    common = {k + p: {"acts": [[a, []] for a in acts], "out": out} for k, row in CELLS.items() for p, (acts, out) in row.items()}
    subs = []
    for s in SUBJECTS:
        full = lambda c, s=s: code(s, c)
        subs.append({
            "id": s["id"], "name": s["name"], "area": s["area"], "group": s["group"],
            "standards": [[full(c), t, cells] for c, t, cells in s["standards"]],
            "cells": {k: {"acts": [[x[0], [full(c) for c in x[1].split(',') if c]] + ([source_text(x[2])] if len(x) > 2 else []) for x in acts]} for k, acts in s["cells"].items()},
        })
        _pl = {c for _, _, cs in s["standards"] for c in cs}
        subs[-1]["paths"] = [adapt_path(steps, _pl) for _, steps, _ in PATHS]
        ex = load_detail(s["id"])
        if ex: subs[-1]["ex"] = ex
    fusion = [dict(t, examples=[dict(e, subjects=[{"id": sid, "name": SUBJ_BY_ID[sid]["name"], "area": SUBJ_BY_ID[sid]["area"], "code": code(SUBJ_BY_ID[sid], c),
               "text": next(x[1] for x in SUBJ_BY_ID[sid]["standards"] if x[0] == c), "cell": k} for sid, c, k in e["subjects"]]) for e in t["examples"]]) for t in FUSION_TYPES]
    return {"fusion": fusion, "processes": PROCESSES, "knowledge": KNOWLEDGE, "common": common, "subjects": subs, "topic": TOPIC_TEMPLATES, "lens": TOPIC_LENS, "related": TOPIC_RELATED, "detail": CELL_DETAIL, "levels": LEVELS, "scaffold": SCAFFOLD,
            "names": {k[0] + p[0]: cell_name(k[0] + p[0]) for k in KNOWLEDGE for p in PROCESSES}}

def cell_extra(k):
    # 기억·이해·적용 칸은 수업 참여 활동을 함께 보이고, 모든 칸에 상세 보기 단추
    part = CELL_DETAIL[k]["part"]
    h = f'<div class="part"><b>수업 참여</b> {E(part[0])}</div>' if part else ''
    return h + f'<button type="button" class="more" data-cell="{k}" aria-haspopup="dialog">탐구 예시 · 기재 예시</button>'

def explore():
    # 상단 탭: 탐구 경로 예시 · 과목 융합 탐구
    o = ['<section class="explore" aria-label="탐구 첫걸음, 탐구 설계 예시와 편제표">',
         '<div class="ex-tabs" role="tablist" aria-label="탐구 설계 예시와 편제표"><button type="button" role="tab" id="xt-guide" aria-controls="xp-guide" aria-selected="true">탐구 첫걸음</button><button type="button" role="tab" id="xt-path" aria-controls="xp-path" aria-selected="false" tabindex="-1">탐구 경로 예시</button><button type="button" role="tab" id="xt-fusion" aria-controls="xp-fusion" aria-selected="false" tabindex="-1">과목 융합 탐구</button><button type="button" role="tab" id="xt-plan" aria-controls="xp-plan" aria-selected="false" tabindex="-1"><span class="wide">2022 개정 </span>일반고 편제표</button></div>'
         '<button type="button" class="ex-fold" id="ex-fold" aria-expanded="true" aria-controls="xp-guide xp-path xp-fusion xp-plan">접기</button>',
         '<div role="tabpanel" id="xp-path" aria-labelledby="xt-path" hidden><p class="lead" style="margin-bottom:16px">한 학기 탐구를 몇 칸의 순서로 묶은 예시입니다. 경로를 누르면 아래 표에 해당 칸이 표시됩니다. 과목을 고르면 그 과목 성취기준이 없는 칸은 가까운 칸으로 바꿔 보여 주며, 바뀐 칸은 점선으로 표시합니다.</p><div class="paths">']
    for i, (name, steps, desc) in enumerate(PATHS):
        st = '<span aria-hidden="true">→</span>'.join(f'<span class="s">{s} {E(cell_name(s))}</span>' for s in steps)
        o.append(f'<button type="button" class="path" id="path-{i}" aria-pressed="false" data-cells="{" ".join(steps)}"><h3>{E(name)}</h3><div class="steps" data-orig="{" ".join(steps)}">{st}</div><p>{E(desc)}</p><p class="alt-note" hidden></p></button>')
    o.append('</div></div>')
    o += guide()
    o.append('<div role="tabpanel" id="xp-fusion" aria-labelledby="xt-fusion" hidden>'
             '<div class="fu-intro"><p><b>융합 탐구</b>는 두 과목의 성취기준을 하나의 탐구 질문으로 묶는 탐구입니다. 두 과목의 성취기준이 매트릭스의 <b>어느 칸에서 만나는지</b> 보면 탐구의 성격이 보입니다. 두 과목이 조사한 사실과 자료(A행)를 한데 겹치면 자료를 결합하는 탐구가, 같은 개념 행(B행)에서 만나면 개념끼리 잇는 탐구가, 한 과목이 절차(C행)를 맡으면 방법을 빌려 쓰는 탐구가, 평가·창안 열에서 만나면 판단하거나 만들어 내는 탐구가 됩니다.</p>'
             '<p class="fu-how">유형을 고르면 특징과 예시가 나옵니다. 예시의 <b>표에서 보기</b>를 누르면 아래 매트릭스에 두 과목의 칸이 표시됩니다.</p></div>'
             '<div class="fu-types" role="group" aria-label="융합 탐구 유형" id="fu-types"></div><div id="fu-body"></div></div>')
    o += pyeonje()
    o.append('</section>')
    return o

def guide():
    # 탐구 첫걸음 탭: 다섯 단계 카드와 따라 해 보는 예시
    o = ['<div role="tabpanel" id="xp-guide" aria-labelledby="xt-guide">',
         '<div class="gd-intro">' + ''.join(f'<p>{t}</p>' for t in GUIDE_INTRO) + '</div>', '<ol class="gd-steps">']
    for i, st in enumerate(GUIDE_STEPS, 1):
        cells = ' '.join(st['cells'])
        o.append(f'<li class="gd-step"><div class="gd-head"><span class="gd-n" aria-hidden="true">{i}</span><h3>{E(st["title"])}</h3></div>'
                 f'<p>{E(st["do"])}</p><ul>' + ''.join(f'<li>{t}</li>' for t in st['tools']) + '</ul>'
                 f'<p class="gd-check"><b>확인</b> {E(st["check"])}</p>'
                 f'<button type="button" class="gd-show" aria-pressed="false" data-cells="{cells}">표에서 보기 · {" ".join(st["cells"])}</button></li>')
    o.append('</ol>')
    o.append('<section class="gd-ex"><h3 id="gd-ex-h">따라 해 보는 예시</h3><p class="gd-sub">고1 공통과목 하나를 골라 다섯 단계를 따라가 보세요.</p>'
             '<div class="gd-picks" role="group" aria-labelledby="gd-ex-h">'
             + ''.join(f'<button type="button" class="gd-pick" data-ex="{i}" aria-pressed="{"true" if i == 0 else "false"}">{E(ex["label"])}</button>' for i, ex in enumerate(GUIDE_EXAMPLES)) + '</div>')
    for i, ex in enumerate(GUIDE_EXAMPLES):
        ex_s = SUBJ_BY_ID[ex['subject']]
        cells = ' '.join(k for k, _ in ex['steps'])
        o.append(f'<article class="gd-exitem" data-ex="{i}"{"" if i == 0 else " hidden"}><h4>{E(ex["title"])} <small><a href="#{ex_s["id"]}">{E(ex_s["name"])}</a></small></h4><ol>')
        for (k, t), st in zip(ex['steps'], GUIDE_STEPS):
            o.append(f'<li><b>{E(st["title"])}</b> <span class="gd-cell">{k} {E(cell_name(k))}</span> {E(t)}</li>')
        o.append(f'</ol><button type="button" class="gd-show" aria-pressed="false" data-cells="{cells}">표에서 보기 · {cells}</button></article>')
    o.append('</section>')
    o.append('<div class="gd-notes"><h3>기록과 유의점</h3><ul>' + ''.join(f'<li>{t}</li>' for t in GUIDE_NOTES) + '</ul></div></div>')
    return o

def pyeonje():
    # 편제표 탭: 매트릭스에 있는 과목은 이름을 누르면 그 과목 화면으로 간다
    by_name = {s["name"]: s["id"] for s in SUBJECTS}
    legend = ''.join(f'<span><b class="gb {k}">{E(a)}</b>{E(b)}</span>' for k, (a, b) in GRADES.items())
    o = ['<div role="tabpanel" id="xp-plan" aria-labelledby="xt-plan" hidden>',
         '<div class="pj-intro"><p>2022 개정 교육과정 일반고 보통교과의 과목 편제입니다. 고1은 공통과목을, 고2·3은 일반선택·진로선택·융합선택 과목을 학교 편성에 따라 골라 듣습니다. 과목마다 <b>내신 등급을 내는지</b> 함께 표시했습니다(2025학년도 고1부터, 2028학년도 대입 적용).</p>'
         '<p class="fu-how">밑줄 친 과목 이름을 누르면 그 과목의 성취기준을 배치한 매트릭스로 갑니다. 밑줄이 없는 과목은 이 매트릭스에 아직 넣지 않은 과목입니다.</p></div>',
         f'<div class="pj-legend" aria-label="등급 표시">{legend}</div>',
         '<div class="scroller pj-wrap"><table class="pj"><thead><tr><th scope="col">교과(군)</th>' + ''.join(f'<th scope="col">{c}</th>' for c in COLS) + '</tr></thead><tbody>']
    for grp, name, cols in plan_rows():
        ac = AREA_CLASS.get(name, '')
        o.append(f'<tr class="{ac}"><th scope="row">{E(name)}<small>{E(grp)}</small></th>')
        for i, col in enumerate(cols):
            if not col:
                o.append(f'<td class="none c{i}" data-col="{COLS[i]}">' + ('공통과목 없음' if i == 0 else '') + '</td>')
                continue
            lis = []
            for nm, g in col:
                t = f'<a href="#{by_name[nm]}">{E(nm)}</a>' if nm in by_name else E(nm)
                lis.append(f'<li>{t}<b class="gb {g}" title="{E(GRADES[g][1])}">{E(GRADES[g][0])}</b></li>')
            o.append(f'<td class="c{i}" data-col="{COLS[i]}"><ul>{"".join(lis)}</ul></td>')
        o.append('</tr>')
    o.append('</tbody></table></div>')
    o.append('<div class="pj-note"><p><b>등급 산출 기준</b> 공통·일반선택·진로선택 과목과 융합선택 과목은 5등급 상대평가(1등급 10%, 2등급 24%, 3등급 32%, 4등급 24%, 5등급 10%)와 성취도(A~E)를 함께 적습니다. 다만 사회·과학 교과의 융합선택 9과목은 성취도(A~E)만 적습니다. 체육·예술 교과와 과학탐구실험1·2는 성취도(A·B·C)만, 교양 교과는 이수 여부(P)만 적습니다.</p>'
             '<p>기본수학1·2, 기본영어1·2는 공통수학·공통영어 대신 이수할 수 있는 과목입니다. 제2외국어의 ○○어에는 독일어·프랑스어 등 일반선택 언어 이름이 들어갑니다. 전문교과와 학교 지정 과목은 넣지 않았습니다.</p>'
             '<p>출처: 교육부 고시 제2022-33호 2022 개정 교육과정 총론(고등학교 교과 편제), 교육부 「2028 대학입시제도 개편 확정안」(2023-12-27). 과목 이름과 평가 방식은 학교 교육과정 편성표와 국가교육과정정보센터(NCIC) 원문으로 다시 확인하세요.</p></div></div>')
    return o

def body():
    o = ['<div class="wrap">', '<header>',
         '<span class="eyebrow">BLOOM’S REVISED TAXONOMY × 2022 개정 교육과정</span>',
         '<h1><a href="./" id="home" title="처음 화면으로"><span>블룸의 개정 교육목표 분류로 보는</span> <span>교과탐구활동 추천 매트릭스</span></a></h1>',
         '<p class="lead">지식 차원 4가지와 인지 과정 6가지를 교차한 24칸에 탐구활동을 추천합니다. 과목을 고르면 2022 개정 교육과정 성취기준을 칸에 배치하고, 그 성취기준에 맞춘 과목별 활동을 보여 줍니다.</p>',
         '</header>', *explore(),
         '<section aria-label="과목 선택" class="picker"><div class="areas" role="tablist" aria-label="교과" id="areas"></div><div class="panel" id="panel" hidden></div><form class="topic" id="topic-form" role="search" aria-label="주제로 활동 찾기"><label for="topic-q">주제로 찾기</label><input id="topic-q" type="search" placeholder="탐구 주제 (예: 미세플라스틱, 인공지능 윤리)" autocomplete="off"><select id="topic-f" aria-label="분야(교과)"><option value="">전체 교과</option><option>국어</option><option>수학</option><option>영어</option><option>사회</option><option>과학</option></select><button type="submit">활동 추천</button></form><p class="subject-note" id="subject-note"></p></section>',
         '<section><p class="swipe">아래 지도에서 칸을 누르면 그 칸의 활동이 나옵니다.</p>' + minimap() + '<div class="scroller"><table class="mx" id="mx">', '<thead><tr><th class="corner" scope="col">지식 차원 ↓ / 인지 과정 →</th>']
    for code, ko, en, d, v in PROCESSES:
        o.append(f'<th scope="col"><span class="en">{code}. {en}</span><span class="ko">{ko}</span><span class="def">{E(d)}</span><span class="vb">{E(v)}</span><span class="lvl" title="경기 성취평가 표준화 평가도구의 성취수준 진술 동사: {E(LEVELS[code][1])}">성취수준 {LEVELS[code][0]}</span></th>')
    o.append('</tr></thead><tbody>')
    for kc, ko, en, d in KNOWLEDGE:
        o.append(f'<tr><th scope="row" class="dim"><span class="en">{kc}. {en}</span><span class="ko">{ko}</span><span class="def">{E(d)}</span></th>')
        for pc, *_ in PROCESSES:
            acts, out = CELLS[kc][pc]
            lis = ''.join(f'<li>{E(a)}</li>' for a in acts)
            o.append(f'<td class="p{pc}" id="c-{kc}{pc}"><span class="code">{kc}{pc}</span><ul>{lis}</ul><div class="out"><b>산출물</b> {E(out)}</div>{cell_extra(kc + pc)}</td>')
        o.append('</tr>')
    o.append('</tbody></table></div>')
    o.append('<p class="axis">오른쪽으로 갈수록 고차원 사고, 아래로 갈수록 추상적인 지식입니다. 칸 색이 진할수록 인지 부담이 큰 활동입니다. 활동 옆 번호는 관련 성취기준이며, 마우스를 올리면 원문이 나옵니다. 칸을 누르면 구체적인 주제탐구 예시와 학교생활기록부 기재 예시를 볼 수 있습니다. 기억·이해·적용 칸에는 수업 참여 활동을 함께 적었습니다. 과목을 고르면 그 과목 성취기준이 놓인 칸에만 활동을 보이고, 교육목표가 없는 칸은 비워 둡니다. 열 머리의 성취수준은 경기도교육청 성취평가 표준화 평가도구에서 그 인지 과정의 동사가 주로 쓰인 수준(A~E)입니다. 같은 성취기준이라도 왼쪽 칸은 하위 수준, 오른쪽 칸은 상위 수준 학생의 도착점으로 쓸 수 있습니다.</p></section>')
    o.append('<dialog class="dlg" id="cell-dlg" aria-labelledby="dlg-title"><div class="dlg-head"><div><span class="code" id="dlg-code"></span><h2 id="dlg-title"></h2><p id="dlg-sub"></p></div><button type="button" class="dlg-x" id="dlg-x" aria-label="닫기">×</button></div><div class="dlg-body" id="dlg-body"></div></dialog>')
    o.append('<section id="std-section" hidden><h2 id="std-title">성취기준 배치</h2><p class="lead" style="margin-bottom:12px">성취기준의 동사(인지 과정)와 목적어(지식 차원)를 기준으로 칸을 정했습니다. 테두리가 진한 칸이 주된 칸입니다. 칸 번호를 누르면 표에서 위치를 보여 줍니다.</p><div class="scroller"><table class="st"><thead><tr><th scope="col">코드</th><th scope="col">성취기준</th><th scope="col">칸</th></tr></thead><tbody id="std-body"></tbody></table></div></section>')
    o.append('''<section class="guide"><h2>활용 안내</h2><ol>
<li><b>성취기준 찾기:</b> 과목을 고르고 아래 성취기준 목록에서 수업할 성취기준의 칸을 확인합니다. 예: “이차함수의 최대, 최소를 탐구하고, 이를 실생활과 연결하여…” → 개념적 지식 × 적용(B3).</li>
<li><b>활동 고르기:</b> 그 칸의 과목별 활동을 고르거나, 전 과목 공통 활동을 과목 내용에 맞게 바꿉니다.</li>
<li><b>단계 배치:</b> 주된 칸의 왼쪽이나 위쪽 칸에서 시작해 2~4칸을 이어 탐구 경로를 만듭니다. 성취기준이 없는 칸의 활동은 기초 다지기나 성찰 활동으로 덧붙이면 됩니다.</li>
<li><b>평가 정렬:</b> 주된 칸의 활동 결과물을 수행평가 대상으로 삼으면 성취기준, 활동, 평가가 같은 칸에 맞춰집니다. 열 머리의 성취수준(E~A)을 채점기준표의 수준 구분에 겹쳐 보고, 칸을 누르면 나오는 수준별 지원으로 어려워하는 학생과 빨리 해낸 학생의 과제를 나눕니다.</li>
<li><b>기초 단계도 기록하기:</b> 기억·이해·적용 칸의 활동은 질문하기, 자기 말로 설명하기, 정확히 기록하기, 모둠 역할 수행처럼 수업 참여 과정으로 학교생활기록부에 남길 수 있습니다. 칸을 누르면 수업 참여 활동과 기재 예시가 나옵니다.</li>
<li><b>기록의 흐름:</b> 탐구 기록은 배운 개념 → 스스로 세운 질문 → 방법 → 결과와 한계 → 다음 질문 순서로 남기면 과정이 드러납니다. 다른 과목에서 배운 개념을 끌어와 쓴 경우에는 그 과목과 개념 이름을 함께 적습니다. 서울대학교 학생부종합전형 안내서는 학업역량을 “스스로 생각하고, 스스로 찾아서 깊이 있게 공부하는 노력”으로 설명합니다.</li>
<li><b>수업 안에서 시작하기:</b> 2024학년도 대입부터 수상경력, 개인 봉사활동 실적, 독서활동 상황, 자율동아리는 대입에 반영되지 않고, 정규 교육과정 밖의 소논문은 학교생활기록부에 적을 수 없습니다(교육부 「대입제도 공정성 강화 방안」, 2019). 서울대 아로리 ‘나도 입학사정관’의 2024~2026학년도 사례도 수업 안 탐구와 세부능력 및 특기사항이 중심입니다. 이 매트릭스의 예시도 모두 수업 안에서 할 수 있는 규모로 썼습니다.</li>
</ol></section>''')
    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M')
    total = sum(len(x['standards']) for x in SUBJECTS)
    o.append(f'<footer><p id="version">업데이트 {stamp} (KST) · 과목 {len(SUBJECTS)}개 · 성취기준 {total}개</p><p>작성: 봉일천고등학교 진로진학부장 전중수 <a href="mailto:jungsooj@korea.kr">jungsooj@korea.kr</a></p><p>성취기준: 교육부 고시 제2022-33호 2022 개정 교육과정(국가교육위원회 고시 제2026-1호 일부개정 반영), 고등학교 1학년 공통과목, 2·3학년 일반선택·진로선택·융합선택 과목. 성취기준 문장은 「2022 개정 초·중등학교 교육과정 [별책 4] 고등학교 교육과정」 전문(MD·JSON 두 형식)과 모두 대조했습니다(2026-11-06). 사용 전 국가교육과정정보센터(NCIC) 원문과 다시 확인하세요. {MISSING_TXT}</p><p>분류 틀: Anderson, L. W., &amp; Krathwohl, D. R. (Eds.). (2001). <i>A Taxonomy for Learning, Teaching, and Assessing.</i> Longman. 성취기준의 칸 배치는 교사 판단을 돕기 위한 예시입니다.</p><p class="links"><b>원문 자료</b> <a href="https://ncic.re.kr/" target="_blank" rel="noopener">국가교육과정정보센터(NCIC)</a>: 2022 개정 교육과정 원문(교육부 고시 제2022-33호)과 교과별 교육과정 해설서 · <a href="https://www.kice.re.kr/" target="_blank" rel="noopener">한국교육과정평가원(KICE)</a>: 교육과정·평가 연구 자료 · <a href="https://www.moe.go.kr/" target="_blank" rel="noopener">교육부</a>: 교육과정 고시와 정책 자료 · <a href="https://star.moe.go.kr/" target="_blank" rel="noopener">교육부 학생평가 지원포털</a>: 성취수준과 평가 기준 · <a href="https://snuarori.snu.ac.kr/admissions/officer" target="_blank" rel="noopener">서울대학교 아로리 ‘나도 입학사정관’</a>: 2014~2026학년도 학교생활기록부 평가 사례 · <a href="https://admission.snu.ac.kr/" target="_blank" rel="noopener">서울대학교 입학본부</a>: 학생부종합전형 안내서(2021~2027학년도) · <a href="https://www.goe.go.kr/" target="_blank" rel="noopener">경기도교육청</a>: 「2026학년도 경기 성취평가 표준화 평가도구」 20과목(문항, 수행평가 과제, 채점기준표, 성취수준)</p></footer>')
    o.append('</div>')
    o.append('<script>var DATA=' + json.dumps(payload(), ensure_ascii=False) + ';</script>')
    o.append(JS)
    return '\n'.join(o)

JS = r'''<script>
(function(){
  var esc=function(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};
  var short=function(c){return c.replace(/^\d+\D+(\d-)?/,'')};
  var TEXT={}; DATA.subjects.forEach(function(s){s.standards.forEach(function(x){TEXT[x[0]]=x[1]})});
  var chip=function(c,cls){return '<span class="ref'+cls+'" tabindex="0" data-code="'+esc(c)+'" aria-label="'+esc(c+' '+(TEXT[c]||''))+'">'+esc(short(c))+'</span>'};
  var tip=document.createElement('div');tip.className='tip';tip.hidden=true;tip.setAttribute('role','tooltip');document.body.appendChild(tip);
  function showTip(el){var c=el.dataset.code;tip.innerHTML='<b>['+esc(c)+']</b>'+esc(TEXT[c]||'');tip.hidden=false;
    var r=el.getBoundingClientRect(),w=tip.offsetWidth,h=tip.offsetHeight;
    var x=Math.min(Math.max(16,r.left+r.width/2-w/2),window.innerWidth-w-16),y=r.top-h-8;if(y<8)y=r.bottom+8;
    tip.style.left=x+'px';tip.style.top=y+'px';}
  function hideTip(){tip.hidden=true}
  document.addEventListener('mouseover',function(e){var el=e.target.closest('.ref[data-code]');if(el)showTip(el)});
  document.addEventListener('mouseout',function(e){if(e.target.closest('.ref[data-code]'))hideTip()});
  document.addEventListener('focusin',function(e){var el=e.target.closest('.ref[data-code]');if(el)showTip(el)});
  document.addEventListener('focusout',hideTip);window.addEventListener('scroll',hideTip,true);
  var note=document.getElementById('subject-note');
  var views=[{id:'common',name:'전 과목 공통',area:''}].concat(DATA.subjects);
  var AREA={'국어':'kor','수학':'math','영어':'eng','사회':'soc','과학':'sci','역사':'his','도덕':'eth','체육':'art','음악':'art','미술':'art','연극':'art','기술·가정':'life','정보':'life','한문':'life','교양':'life','제2외국어':'lang'};
  // 과목 고르기: 교과를 먼저 고르면 그 교과의 과목이 유형(고1 공통·일반선택·진로선택…) 열로 펼쳐진다
  var ROW={'국어':'국어','수학':'수학','영어':'영어','사회':'사회','역사':'사회','도덕':'사회','과학':'과학','체육':'체육·예술','음악':'체육·예술','미술':'체육·예술','연극':'체육·예술','기술·가정':'생활·교양','정보':'생활·교양','한문':'생활·교양','교양':'생활·교양','제2외국어':'제2외국어'};
  var ROWS=['국어','수학','영어','사회','과학','체육·예술','생활·교양','제2외국어'], RCLS={'국어':'kor','수학':'math','영어':'eng','사회':'soc','과학':'sci','체육·예술':'art','생활·교양':'life','제2외국어':'lang'};
  var GRADE={'고1 공통':'1학년','일반선택':'2·3학년','진로선택':'2·3학년','융합선택':'2·3학년'};
  var GROUPS=[];views.forEach(function(v){if(v.group&&GROUPS.indexOf(v.group)<0)GROUPS.push(v.group)});
  var btn={}, atab={}, cur=null, areas=document.getElementById('areas'), panel=document.getElementById('panel');
  views.forEach(function(v){
    var b=document.createElement('button');b.type='button';b.className='tab';b.id='tab-'+v.id;if(AREA[v.area])b.classList.add('a-'+AREA[v.area]);
    b.innerHTML=esc(v.name)+(v.standards?'<small>'+v.standards.length+'</small>':'');
    b.addEventListener('click',function(){location.hash=v.id});btn[v.id]=b;
  });
  function areaTab(key,label,count,cls,onclick){
    var b=document.createElement('button');b.type='button';b.className='area-tab';if(cls)b.style.setProperty('--accent','var(--c-'+cls+')');b.setAttribute('role','tab');
    b.innerHTML=esc(label)+(count?'<small>'+count+'</small>':'');b.addEventListener('click',onclick);atab[key]=b;areas.appendChild(b);
  }
  // 교과만 열어 둔 상태에서도 누르면 처음 화면으로 돌아간다(해시가 같으면 hashchange가 없으므로 직접 그린다)
  areaTab('common','전 과목 공통',0,'',function(){if(location.hash&&location.hash!=='#common')location.hash='common';else render();});
  var sep=document.createElement('span');sep.className='sep';sep.setAttribute('aria-hidden','true');areas.appendChild(sep);
  ROWS.forEach(function(r){
    var n=views.filter(function(v){return v.area&&ROW[v.area]===r}).length;
    areaTab(r,r,n,RCLS[r],function(){cur=r;buildPanel();});
  });
  function buildPanel(){
    Object.keys(atab).forEach(function(k){atab[k].setAttribute('aria-selected',(cur?k===cur:k==='common')?'true':'false')});
    panel.hidden=!cur; panel.innerHTML=''; if(!cur)return;
    panel.style.setProperty('--accent','var(--c-'+(RCLS[cur]||'base')+')');
    GROUPS.forEach(function(g){
      var list=views.filter(function(v){return v.group===g&&ROW[v.area]===cur}); if(!list.length)return;
      var col=document.createElement('div');col.className='col';
      col.innerHTML='<h3>'+esc(g)+'<span>'+esc(GRADE[g]||'')+'</span></h3>';
      var box=document.createElement('div');box.setAttribute('role','group');box.setAttribute('aria-label',cur+' '+g);
      list.forEach(function(v){box.appendChild(btn[v.id])});col.appendChild(box);panel.appendChild(col);
    });
  }
  function clearMarks(){document.querySelectorAll('.mx td.on').forEach(function(t){t.classList.remove('on')});
    document.querySelectorAll('.path,.fu-show,.gd-show').forEach(function(x){x.setAttribute('aria-pressed','false')});}
  function mark(cells){clearMarks();cells.forEach(function(c){var t=document.getElementById('c-'+c);if(t)t.classList.add('on')});
    var f=document.getElementById('c-'+cells[0]);if(f)f.scrollIntoView({behavior:'smooth',block:'center',inline:'center'});}
  // 주제로 찾기: 칸마다 활동 틀에 주제어를 넣고, 성취기준·과목 활동에서 주제어를 찾아 함께 보여 준다
  var SUBJ={};DATA.subjects.forEach(function(s){SUBJ[s.id]=s});
  var tq=document.getElementById('topic-q'), tf=document.getElementById('topic-f');
  document.getElementById('topic-form').addEventListener('submit',function(e){e.preventDefault();
    var q=tq.value.trim();if(!q){tq.focus();return;}
    location.hash='q='+encodeURIComponent(q)+(tf.value?'&f='+encodeURIComponent(tf.value):'');});
  function tokens(q){return q.split(/[\s,·/]+/).filter(function(x){return x.length>=2})}
  // 연관어: 주제어와 같거나 서로 포함하는 사전 항목의 관련 개념. 흔한 낱말일수록 가중치를 낮춘다
  var LAREAS=['국어','수학','영어','사회','과학'], DF={};
  function df(w){if(DF[w]==null){var n=0;DATA.subjects.forEach(function(s){s.standards.forEach(function(x){if(x[1].indexOf(w)>=0)n++})});DF[w]=n}return DF[w]}
  function related(ts){var out=[];ts.forEach(function(t){
    var ks=DATA.related[t]?[t]:Object.keys(DATA.related).filter(function(k){return t.length>=2&&k.length>=2&&(k.indexOf(t)>=0||t.indexOf(k)>=0)});
    ks.forEach(function(k){DATA.related[k].forEach(function(w){if(ts.indexOf(w)<0&&out.indexOf(w)<0)out.push(w)})})});return out}
  function score(text,ts,rel){var n=0;ts.forEach(function(t){if(text.indexOf(t)>=0)n+=3});
    (rel||[]).forEach(function(w){if(text.indexOf(w)>=0){var d=df(w);n+=d<=10?1:d<=40?0.6:0.3}});return n}
  function fullChip(c){return '<span class="ref" tabindex="0" data-code="'+esc(c)+'" aria-label="'+esc(c+' '+(TEXT[c]||''))+'">'+esc(c)+'</span>'}
  function renderTopic(h){
    var p=new URLSearchParams(h), q=(p.get('q')||'').trim(), f=p.get('f')||'';
    tq.value=q;tf.value=f;cur=null;curView=null;buildPanel();
    if(exSec&&!exOpen)setFold(true);
    Object.keys(atab).forEach(function(k){atab[k].setAttribute('aria-selected','false')});
    views.forEach(function(x){btn[x.id].setAttribute('aria-pressed','false')});
    clearMarks();document.body.className=RCLS[f]?'a-'+RCLS[f]:'';
    var ts=tokens(q);if(!ts.length&&q)ts=[q];var rel=related(ts);
    var subs=DATA.subjects.filter(function(s){return !f||ROW[s.area]===f});
    var stds=[],acts=[];
    subs.forEach(function(s){
      s.standards.forEach(function(x){var n=score(x[1],ts,rel);if(n>=0.6)stds.push({s:s,x:x,n:n,d:score(x[1],ts)>0})});
      Object.keys(s.cells).forEach(function(k){s.cells[k].acts.forEach(function(a){var n=score(a[0],ts,rel);if(n>=1)acts.push({s:s,k:k,a:a[0],n:n})})});
    });
    stds.sort(function(a,b){return b.n-a.n});acts.sort(function(a,b){return b.n-a.n});
    var byCell={},actCell={},aw={};
    stds.slice(0,40).forEach(function(r){var a=ROW[r.s.area];aw[a]=(aw[a]||0)+r.n});
    var order=LAREAS.slice().sort(function(a,b){return (aw[b]||0)-(aw[a]||0)});
    stds.forEach(function(r){var c=r.x[2][0];(byCell[c]=byCell[c]||[]).push(r)});
    acts.forEach(function(r){(actCell[r.k]=actCell[r.k]||[]).push(r)});
    Object.keys(DATA.names).forEach(function(k){
      var td=document.getElementById('c-'+k);td.classList.remove('na');
      var i=Object.keys(DATA.names).indexOf(k), L=f?[[f,DATA.lens[f][k]],['',DATA.topic[k][i%2]]]:[[order[0],DATA.lens[order[0]][k]],[order[1+i%4],DATA.lens[order[1+i%4]][k]]];
      var h='<span class="code">'+k+'</span><ul>'+L.map(function(x){return '<li><span class="tpl">'+(x[0]||'추천')+'</span>'+esc(x[1].split('{t}').join(q))+'</li>'}).join('')+'</ul>';
      if(actCell[k])h+='<div class="rel"><b>과목 활동</b>'+actCell[k].slice(0,2).map(function(r){return esc(r.a)+' (<a href="#'+r.s.id+'">'+esc(r.s.name)+'</a>)'}).join(' · ')+'</div>';
      if(byCell[k])h+='<div class="stds"><b>성취기준</b> '+byCell[k].slice(0,3).map(function(r){return fullChip(r.x[0])}).join('')+'</div>';
      td.innerHTML=h+extra(k);
    });
    var sec=document.getElementById('std-section');
    var nd=stds.filter(function(r){return r.d}).length;
    note.textContent='‘'+q+'’'+(f?' ('+f+')':'')+'에 맞춰 칸마다 '+(f?f+' 관점의':'교과별 관점의')+' 활동을 추천했습니다. '+(rel.length?'연관어 '+rel.slice(0,8).join('·')+(rel.length>8?' 등':'')+'도 함께 찾았습니다. ':'')+(stds.length?'관련 성취기준 '+stds.length+'개'+(nd?'(주제어 직접 포함 '+nd+'개)':'(주제어가 직접 들어간 것은 없어 연관어로 찾음)')+'와 과목 활동 '+acts.length+'개를 관련도 순으로 표시했습니다. 성취기준은 주된 칸에 놓았습니다.':'관련 성취기준은 찾지 못했습니다. 더 짧거나 다른 낱말로 찾아보세요.');
    if(stds.length){
      sec.hidden=false;document.getElementById('std-title').textContent='‘'+q+'’ 관련 성취기준';
      document.getElementById('std-body').innerHTML=stds.slice(0,40).map(function(r){var s=r.x;
        return '<tr><td class="c">['+esc(s[0])+']</td><td><a class="subj" href="#'+r.s.id+'">'+esc(r.s.name)+'</a>'+esc(s[1])+'</td><td class="k">'+s[2].map(function(c,i){
          return '<button type="button" class="std-cell'+(i===0?' main':'')+'" data-cells="'+c+'">'+c+'<span>'+esc(DATA.names[c])+'</span></button>'}).join('')+'</td></tr>'}).join('');
    } else sec.hidden=true;
  }
  // 칸 상세: 수업 참여 · 주제탐구 예시 · 학교생활기록부 기재 예시
  var curView=null, dlg=document.getElementById('cell-dlg');
  function extra(k){var p=DATA.detail[k].part;
    return (p.length?'<div class="part"><b>수업 참여</b> '+esc(p[0])+'</div>':'')+'<button type="button" class="more" data-cell="'+k+'" aria-haspopup="dialog">탐구 예시 · 기재 예시</button>'}
  function openDetail(k){
    var d=DATA.detail[k], kn=DATA.knowledge.filter(function(x){return x[0]===k[0]})[0], pr=DATA.processes.filter(function(x){return x[0]===k[1]})[0];
    document.getElementById('dlg-code').textContent=k;
    document.getElementById('dlg-title').textContent=DATA.names[k];
    document.getElementById('dlg-sub').textContent=kn[1]+'('+kn[3]+') × '+pr[1]+'('+pr[4]+')';
    var h='';
    var lv=DATA.levels[k[1]], sc=DATA.scaffold[k[1]];if(lv||sc) h+='<dl class="info">';if(lv) h+='<dt>성취수준 '+lv[0]+'</dt><dd>이 칸의 수행은 성취수준 '+lv[0]+' 진술의 동사('+esc(lv[1])+')와 닮았습니다. 같은 성취기준이라도 낮은 칸은 하위 수준, 높은 칸은 상위 수준 학생의 도착점으로 쓸 수 있습니다.</dd>';
    if(sc) h+='<dt>수준별 지원</dt><dd>어려워하는 학생에게는 '+esc(sc[0])+'. 빨리 해낸 학생에게는 '+esc(sc[1])+'.</dd>';if(lv||sc) h+='</dl>';
    if(d.part.length) h+='<div class="callout"><b>기초 단계도 중요한 수업 참여입니다.</b> '+pr[1]+' 단계의 활동은 결과물보다 참여 과정(질문하기, 자기 말로 설명하기, 정확히 기록하기, 모둠 역할 수행)이 학생의 배움을 보여 줍니다. 수업 중 이렇게 참여하게 해 보세요.<ul>'+d.part.map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ul></div>';
    var sv=curView&&curView.standards?curView:null, acts=sv&&sv.cells[k]?sv.cells[k].acts:[];
    if(sv){var own=sv.standards.filter(function(x){return x[2].indexOf(k)>=0});
      if(!own.length){var cs=[];sv.standards.forEach(function(x){x[2].forEach(function(c){if(cs.indexOf(c)<0)cs.push(c)})});cs.sort();
        document.getElementById('dlg-body').innerHTML='<div class="callout"><b>'+esc(sv.name)+'에서는 이 칸을 비워 두었습니다.</b> 이 과목의 성취기준 가운데 '+esc(DATA.names[k])+'에 해당하는 목표가 없어서, 활동을 억지로 만들어 넣지 않았습니다. 교육목표가 없는 칸의 활동은 평가 근거로 삼기 어렵고 학생에게도 과목과 동떨어진 과제가 되기 쉽습니다.</div><h3>'+esc(sv.name)+' 성취기준이 놓인 칸</h3><p>'+cs.map(function(c){return '<b>'+c+'</b> '+esc(DATA.names[c])}).join(' · ')+'</p><p class="dlg-note">전 과목 공통 화면에서는 이 칸의 일반 활동을 볼 수 있습니다. 다른 과목과 함께하는 탐구라면 위쪽 ‘과목 융합 탐구’ 탭도 참고하세요.</p>';
        hideTip();if(dlg.showModal){if(!dlg.open)dlg.showModal();}else dlg.setAttribute('open','');return;}
      var oc=own.map(function(x){return x[0]}),fa=acts.filter(function(a){return a[1].some(function(c){return oc.indexOf(c)>=0})});if(fa.length)acts=fa;}
    if(acts.length) h+='<h3>'+esc(sv.name)+' 활동<small>이 칸에 맞춘 과목 활동</small></h3><ul>'+acts.map(function(a){return '<li>'+esc(a[0])+a[1].map(function(c){return chip(c,'')}).join('')+(a[2]?'<div class="src-full">근거: '+esc(a[2])+'</div>':'')+'</li>'}).join('')+'</ul>';
    function exCard(e){return '<div class="ex"><h4>'+esc(e.t)+'</h4><p class="q">'+esc(e.q)+'</p><ol>'+e.s.map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ol><p class="o">산출물: '+esc(e.o)+'</p></div>'}
    function recBox(r){return '<div class="rec"><p><span class="by">'+esc(r.by)+'</span>'+esc(r.t)+'</p><button type="button" class="copy" data-t="'+esc(r.t)+'">복사</button></div>'}
    var se=sv&&sv.ex?sv.ex[k]:null;
    var common=d.rec.map(function(t,i){return {by:'사례 가정: '+d.ex[i].t+' 탐구를 수행한 학생',t:t}});
    common.push({by:'다른 교과 사례: '+d.extra.by,t:d.extra.t});
    if(se){
      // 과목별 예시가 있으면 그 과목의 탐구와 세특을 앞에 두고, 공통 예시는 접어 둔다
      h+='<h3>'+esc(sv.name)+' 주제탐구 예시<small>탐구 질문 → 과정 → 산출물</small></h3>'+exCard(se);
      h+='<h3>'+esc(sv.name)+' 세특 기재 예시<small>과목별 세부능력 및 특기사항</small></h3><p class="dlg-guide">위 탐구를 실제로 수행한 학생을 가정해 썼습니다. <b>그 과목의 개념과 탐구 방법 → 학생의 구체적 행동과 발견 → 이후의 변화</b>가 드러나는지 살펴보고, 학생이 실제로 한 활동으로 바꿔 쓰세요.</p>'+recBox({by:sv.name+' · 사례 가정',t:se.r});
      h+='<details class="other"><summary>다른 교과의 예시도 보기</summary>'+d.ex.map(exCard).join('')+common.map(recBox).join('')+'</details>';
    }else{
      h+='<h3>주제탐구 활동 예시<small>탐구 질문 → 과정 → 산출물</small></h3>'+d.ex.map(exCard).join('');
      var off=(k.charCodeAt(0)+k.charCodeAt(1))%3, kind=['스스로 끝까지 해내는','모둠과 함께 해내는','단원을 거치며 성장한'];
      var recs=acts.slice(0,2).map(function(a,i){var j=(off+i)%3;return {by:sv.name+' · '+a[0]+' ('+kind[j]+' 학생 가정)',t:d.tpl[j].split('{a}').join(a[0])}});
      recs=recs.concat(common);
      h+='<h3>학교생활기록부 기재 예시<small>과목별 세부능력 및 특기사항</small></h3><p class="dlg-guide">예시마다 다른 학생을 가정했습니다. 스스로 끝까지 해내는 학생, 모둠과 함께 해내는 학생, 단원을 거치며 성장한 학생, 다른 교과에서 같은 단계를 보여 준 학생의 사례를 비교해 보고, <b>구체적 행동과 결과 → 교사가 관찰한 역량 → 성장과 후속 활동</b>이 드러나도록 고쳐 쓰세요.</p>'+recs.map(recBox).join('');
    }
    h+='<p class="dlg-note">사례와 수치는 가정한 것입니다. 학생이 실제로 한 활동과 교사가 관찰한 모습으로 바꿔 쓰고, 기재 금지·유의 사항은 해당 학년도 「학교생활기록부 기재요령」을 따르세요.</p>';
    document.getElementById('dlg-body').innerHTML=h;hideTip();
    if(dlg.showModal){if(!dlg.open)dlg.showModal();}else dlg.setAttribute('open','');
    document.getElementById('dlg-body').scrollTop=0;dlg.scrollTop=0;
  }
  function closeDetail(){if(dlg.close)dlg.close();else dlg.removeAttribute('open')}
  document.getElementById('dlg-x').addEventListener('click',closeDetail);
  dlg.addEventListener('click',function(e){
    if(e.target===dlg){closeDetail();return;}
    var c=e.target.closest('.copy');if(c){var t=c.dataset.t;
      try{navigator.clipboard.writeText(t).then(function(){c.textContent='복사됨'},function(){c.textContent='복사 실패'})}catch(err){c.textContent='복사 실패'}}
  });
  // 탐구 경로: 과목을 고르면 그 과목 성취기준이 있는 칸으로 바꾼 경로를 보인다
  function updatePaths(v){document.querySelectorAll('.path').forEach(function(b,i){
    var box=b.querySelector('.steps'), note=b.querySelector('.alt-note');
    var steps=v.paths?v.paths[i]:box.dataset.orig.split(' ').map(function(c){return [c,'']});
    box.innerHTML=steps.map(function(x){return '<span class="s'+(x[1]?' alt':'')+'"'+(x[1]?' title="'+x[1]+' 대신"':'')+'>'+x[0]+' '+esc(DATA.names[x[0]])+'</span>'}).join('<span aria-hidden="true">→</span>');
    b.dataset.cells=steps.map(function(x){return x[0]}).join(' ');
    var alt=steps.filter(function(x){return x[1]}), orig=box.dataset.orig.split(' '), kept=steps.map(function(x){return x[1]||x[0]});
    var gone=orig.filter(function(c){return kept.indexOf(c)<0}), t=[];
    if(alt.length)t.push(alt.map(function(x){return x[1]+'→'+x[0]}).join(', ')+' 바꿈');
    if(gone.length)t.push(gone.join('·')+'는 가까운 칸이 없어 뺌');
    note.hidden=!t.length;note.textContent=t.length?v.name+'에 성취기준이 없는 칸 조정: '+t.join(', '):'';});}
  function render(){
    var hh=(location.hash||'').slice(1);if(hh.indexOf('q=')===0){renderTopic(hh);return;}
    var id=(location.hash||'').slice(1); var v=views.filter(function(x){return x.id===id})[0]||views[0];curView=v;
    cur=v.area?ROW[v.area]:null;buildPanel();
    views.forEach(function(x){btn[x.id].setAttribute('aria-pressed',x===v?'true':'false')});
    clearMarks();updatePaths(v);
    if(exSec)setFold(!!v.standards&&!exOpen);
    document.body.className=AREA[v.area]?'a-'+AREA[v.area]:'';
    var byCell={}, nAct=0, nSrc=0;
    if(v.standards){v.standards.forEach(function(s){s[2].forEach(function(c,i){(byCell[c]=byCell[c]||[]).push({code:s[0],main:i===0})})});}
    Object.keys(DATA.names).forEach(function(k){
      var td=document.getElementById('c-'+k), cell=v.standards?v.cells[k]:DATA.common[k];
      td.classList.remove('na');
      if(v.standards&&!byCell[k]){td.classList.add('na');td.innerHTML='';return;}
      var acts=cell.acts;
      if(v.standards){var own=byCell[k].map(function(x){return x.code});var f=acts.filter(function(a){return a[1].some(function(c){return own.indexOf(c)>=0})});acts=f;nAct+=f.length;nSrc+=f.filter(function(a){return a[2]}).length;}
      var h='<span class="code">'+k+'</span><ul>'+acts.map(function(a){
        return '<li>'+esc(a[0])+a[1].map(function(c){return chip(c,'')}).join('')+(a[2]?'<span class="src" title="'+esc(a[2])+'">평가도구</span>':'')+'</li>'}).join('')+'</ul>';
      if(!v.standards) h+='<div class="out"><b>산출물</b> '+esc(cell.out)+'</div>';
      else if(byCell[k]) h+='<div class="stds"><b>성취기준</b> '+byCell[k].map(function(x){return chip(x.code,x.main?' main':'')}).join('')+'</div>';
      td.innerHTML=h+extra(k);
    });
    var sec=document.getElementById('std-section');
    if(v.standards){
      sec.hidden=false;
      note.textContent=v.name+' 성취기준 '+v.standards.length+'개를 '+Object.keys(byCell).length+'칸에 배치하고, 성취기준이 놓인 칸에만 과목 활동을 제시했습니다(빈 칸은 이 과목의 교육목표에 해당하지 않는 칸). 활동 옆 번호는 성취기준 코드의 뒷자리이고, 마우스를 올리거나 누르면 성취기준 원문이 나옵니다(예: '+short(v.standards[0][0])+' → '+v.standards[0][0]+').'+(nSrc?' 활동 '+nAct+'개 중 '+nSrc+'개는 경기도교육청 「2026학년도 경기 성취평가 표준화 평가도구」의 과제·문항에서 가져와 평가도구 표시를 붙였습니다. 표시에 마우스를 올리거나 칸을 누르면 근거가 나옵니다.':'');
      document.getElementById('std-title').textContent=v.name+' 성취기준 배치';
      document.getElementById('std-body').innerHTML=v.standards.map(function(s){
        return '<tr><td class="c">['+esc(s[0])+']</td><td>'+esc(s[1])+'</td><td class="k">'+s[2].map(function(c,i){
          return '<button type="button" class="std-cell'+(i===0?' main':'')+'" data-cells="'+c+'">'+c+'<span>'+esc(DATA.names[c])+'</span></button>'}).join('')+'</td></tr>'}).join('');
    } else { sec.hidden=true; note.textContent='과목 공통으로 쓸 수 있는 기본 활동과 산출물입니다. 과목을 고르면 성취기준에 맞춘 활동으로 바뀝니다.'; }
  }
  document.addEventListener('click',function(e){
    var r=e.target.closest('.ref[data-code]');if(r){showTip(r);return;}
    var m=e.target.closest('.more');if(m){openDetail(m.dataset.cell);return;}
    var td=e.target.closest('.mx tbody td');if(td&&!td.classList.contains('na')&&!e.target.closest('a,button')&&!(window.getSelection&&String(window.getSelection()).length)){openDetail(td.id.slice(2));return;}
    var b=e.target.closest('.std-cell');if(b){mark([b.dataset.cells]);return;}
    var p=e.target.closest('.path');if(p){var on=p.getAttribute('aria-pressed')!=='true';clearMarks();
      if(on){mark(p.dataset.cells.split(' '));p.setAttribute('aria-pressed','true');}}
  });
  // 제목: 과목·표시를 지우고 처음 화면(전 과목 공통)으로
  document.getElementById('home').addEventListener('click',function(e){e.preventDefault();hideTip();
    if(location.hash)history.pushState(null,'',location.pathname+location.search);render();
    window.scrollTo({top:0,behavior:'smooth'});});
  // 탐구 설계 예시 탭
  var xtabs=[document.getElementById('xt-guide'),document.getElementById('xt-path'),document.getElementById('xt-fusion'),document.getElementById('xt-plan')];
  var exSec=document.querySelector('.explore'), exFold=document.getElementById('ex-fold'), exOpen=false;
  function setFold(f){exSec.classList.toggle('folded',f);exFold.setAttribute('aria-expanded',f?'false':'true');exFold.textContent=f?'펼치기':'접기';}
  exFold.addEventListener('click',function(){var f=!exSec.classList.contains('folded');exOpen=!f;setFold(f);});
  function selTab(t){exOpen=true;setFold(false);xtabs.forEach(function(b){var on=b===t;b.setAttribute('aria-selected',on?'true':'false');b.tabIndex=on?0:-1;document.getElementById(b.getAttribute('aria-controls')).hidden=!on});clearMarks();}
  // 편제표의 과목 이름: 해시로 과목을 바꾼 뒤 과목 탭 위치로 내려간다
  document.querySelectorAll('.pj a').forEach(function(x){x.addEventListener('click',function(){setTimeout(function(){document.getElementById('areas').scrollIntoView({behavior:'smooth',block:'start'})},0)})});
  xtabs.forEach(function(b,i){b.addEventListener('click',function(){selTab(b)});
    b.addEventListener('keydown',function(e){if(e.key==='ArrowRight'||e.key==='ArrowLeft'){var n=xtabs[(i+(e.key==='ArrowRight'?1:xtabs.length-1))%xtabs.length];n.focus();selTab(n);}})});
  // 과목 융합 탐구: 유형 → 특징(매트릭스 위치) → 예시(두 과목 성취기준·칸, 담을 내용, 더 탐구할 내용)
  var fuTypes=document.getElementById('fu-types'), fuBody=document.getElementById('fu-body'), fuCur=0;
  function mini(on,two){var h='<span></span>';DATA.processes.forEach(function(p){h+='<span>'+p[0]+'</span>'});
    DATA.knowledge.forEach(function(kn){h+='<span>'+kn[0]+'</span>';DATA.processes.forEach(function(p){var c=kn[0]+p[0],cls='';
      if(two){var a=two[0]===c,b=two[1]===c;cls=a&&b?'s01':a?'s0':b?'s1':'';}else if(on.indexOf(c)>=0)cls='on';
      h+='<i class="'+cls+'" title="'+c+' '+esc(DATA.names[c])+'"></i>'})});
    return h}
  function renderFusion(){
    fuTypes.innerHTML=DATA.fusion.map(function(t,i){return '<button type="button" data-i="'+i+'" aria-pressed="'+(i===fuCur)+'">'+esc(t.name)+'</button>'}).join('');
    var t=DATA.fusion[fuCur];
    var h='<div class="fu-type"><div><h3>'+esc(t.name)+'</h3><p class="where">매트릭스 위치: '+esc(t.where)+'</p><p>'+esc(t.feature)+'</p><p class="fu-tip"><b>이렇게 시작해 보세요</b> '+esc(t.tip)+'</p></div><div class="mini" role="img" aria-label="'+esc(t.name+'이 주로 놓이는 칸: '+t.cells.join(', '))+'">'+mini(t.cells)+'</div></div><div class="fu-list">';
    t.examples.forEach(function(e,j){
      var two=[e.subjects[0].cell,e.subjects[1].cell];
      h+='<article class="fu-ex" style="--ca:var(--c-'+(AREA[e.subjects[0].area]||'base')+');--cb:var(--c-'+(AREA[e.subjects[1].area]||'base')+')"><h4>'+esc(e.title)+'</h4><p class="q">'+esc(e.q)+'</p>';
      h+='<div class="fu-top"><div class="fu-sub">'+e.subjects.map(function(s){
        return '<div class="a-'+(AREA[s.area]||'')+'"><span class="nm"><a href="#'+s.id+'" style="color:inherit">'+esc(s.name)+'</a></span><span class="cl">'+s.cell+' '+esc(DATA.names[s.cell])+'</span><span class="st">['+esc(s.code)+'] '+esc(s.text)+'</span></div>'}).join('')+'</div>';
      h+='<div class="mini" role="img" aria-label="'+esc(e.subjects[0].name+' '+two[0]+', '+e.subjects[1].name+' '+two[1])+'">'+mini([],two)+'</div></div>';
      h+='<h5>실제로 담을 내용</h5><ol>'+e.what.map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ol><p class="o">산출물: '+esc(e.out)+'</p>';
      h+='<h5>더 탐구해 볼 내용</h5><ul>'+e.more.map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ul>';
      if(e.ref)h+='<p class="fu-ref"><b>참고한 서울대 아로리 사례</b> '+esc(e.ref)+'</p>';
      h+='<button type="button" class="fu-show" aria-pressed="false" data-cells="'+(two[0]===two[1]?two[0]:two.join(' '))+'">표에서 보기</button></article>';
    });
    fuBody.innerHTML=h+'</div>';
  }
  fuTypes.addEventListener('click',function(e){var b=e.target.closest('button[data-i]');if(!b)return;fuCur=+b.dataset.i;clearMarks();renderFusion();});
  fuBody.addEventListener('click',function(e){var b=e.target.closest('.fu-show');if(!b)return;var on=b.getAttribute('aria-pressed')!=='true';clearMarks();
    if(on){mark(b.dataset.cells.split(' '));b.setAttribute('aria-pressed','true');}});
  document.getElementById('xp-guide').addEventListener('click',function(e){var p=e.target.closest('.gd-pick');
    if(p){var n=p.dataset.ex;clearMarks();document.querySelectorAll('.gd-pick').forEach(function(x){x.setAttribute('aria-pressed',x===p?'true':'false')});
      document.querySelectorAll('.gd-exitem').forEach(function(x){x.hidden=x.dataset.ex!==n});return;}
    var b=e.target.closest('.gd-show');if(!b)return;var on=b.getAttribute('aria-pressed')!=='true';clearMarks();
    if(on){mark(b.dataset.cells.split(' '));b.setAttribute('aria-pressed','true');}});
  renderFusion();
  window.addEventListener('hashchange',render);render();
})();
</script>
<script>
// 작은 화면용 24칸 지도: 표(#mx)의 칸 상태(빈 칸 na, 강조 on)를 그대로 따라가고, 고른 칸에 sel을 붙여 그 칸만 보이게 한다.
(function(){
  var mm=document.getElementById('mm');if(!mm)return;
  var btns=[].slice.call(mm.querySelectorAll('button')),keys=btns.map(function(b){return b.dataset.c});
  var title=document.getElementById('mm-title'),small=window.matchMedia('(max-width:640px)'),sel=null,prevOn='',queued=false;
  function td(k){return document.getElementById('c-'+k)}
  function ok(k){return !td(k).classList.contains('na')}
  function pick(k){sel=k;
    keys.forEach(function(x){td(x).classList.toggle('sel',x===k)});
    btns.forEach(function(b){b.setAttribute('aria-pressed',b.dataset.c===k?'true':'false')});
    title.textContent=k+' · '+DATA.names[k];}
  function sync(){queued=false;var on=[];
    btns.forEach(function(b){var t=td(b.dataset.c),na=t.classList.contains('na'),o=t.classList.contains('on');
      b.classList.toggle('na',na);b.disabled=na;b.classList.toggle('on',o);if(o)on.push(b.dataset.c)});
    var s=on.join(','),want=sel;
    if(s&&s!==prevOn&&on.indexOf(sel)<0){want=on[0];if(small.matches)mm.scrollIntoView({behavior:'smooth',block:'start'});}
    prevOn=s;
    if(!want||!ok(want))want=keys.filter(ok)[0]||keys[0];
    if(want!==sel||!td(want).classList.contains('sel'))pick(want);}
  function step(d){var live=keys.filter(ok);if(!live.length)return;var i=live.indexOf(sel);pick(live[(i+d+live.length)%live.length]);}
  mm.addEventListener('click',function(e){var b=e.target.closest('button');if(b&&!b.disabled)pick(b.dataset.c)});
  document.getElementById('mm-prev').addEventListener('click',function(){step(-1)});
  document.getElementById('mm-next').addEventListener('click',function(){step(1)});
  new MutationObserver(function(){if(!queued){queued=true;requestAnimationFrame(sync)}})
    .observe(document.querySelector('#mx tbody'),{subtree:true,childList:true,attributes:true,attributeFilter:['class']});
  sync();
})();
</script>'''

CDN = '<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">'

def embedded(text):
    # 아티팩트는 외부 글꼴 호스트를 막으므로 페이지에 쓰인 글자만 남긴 Pretendard를 data URI로 넣는다
    src = os.environ['PRETENDARD_WOFF2']
    open('_chars.txt', 'w').write(text + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz')
    subprocess.run(['pyftsubset', src, '--text-file=_chars.txt', '--flavor=woff2', '--output-file=_sub.woff2', '--layout-features=*'], check=True)
    d = base64.b64encode(open('_sub.woff2', 'rb').read()).decode()
    os.remove('_chars.txt'); os.remove('_sub.woff2')
    return '<style>@font-face{font-family:"Pretendard Variable";font-weight:45 920;font-style:normal;font-display:swap;src:url(data:font/woff2;base64,%s) format("woff2-variations")}</style>' % d

page = body()
open(os.path.join(ROOT, 'index.html'), 'w').write('<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<style>body{margin:0}</style>\n' + CSS.replace('%%FONT%%', CDN) + '</head>\n<body>\n' + page + '\n</body>\n</html>\n')
# 앱 전용 주소(/matrix/app/): 웹페이지(index.html)는 그대로 두고, 같은 화면에 홈 화면 설치 정보·서비스 워커 등록(app/sw.js, 오프라인 저장)만 더한다.
APP_HEAD = """<link rel="apple-touch-icon" sizes="180x180" href="icons/icon-180.png">
<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="#2b67a8">
<meta name="robots" content="noindex">
<link rel="canonical" href="https://2023swhs3rd-a11y.github.io/matrix/">
<script>if('serviceWorker' in navigator&&/^https?:$/.test(location.protocol))addEventListener('load',function(){navigator.serviceWorker.register('sw.js').catch(function(){})});</script>
<script src="ios-hint.js" defer></script>
"""
os.makedirs(os.path.join(ROOT, 'app'), exist_ok=True)
open(os.path.join(ROOT, 'app', 'index.html'), 'w').write('<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<style>body{margin:0}</style>\n' + CSS.replace('%%FONT%%', APP_HEAD + CDN) + '</head>\n<body>\n' + page + '\n</body>\n</html>\n')
if os.environ.get('PRETENDARD_WOFF2'):
    open('matrix.html', 'w').write(CSS.replace('%%FONT%%', embedded(CSS + page)) + page)

# ---------- Markdown ----------
def md_matrix(get):
    rows = ['| 지식 \\ 인지 | ' + ' | '.join(f'{c}. {ko}' for c, ko, *_ in PROCESSES) + ' |', '|---' * 7 + '|']
    for kc, ko, *_ in KNOWLEDGE:
        rows.append('| ' + ' | '.join([f'**{kc}. {ko}**'] + [f'`{kc}{pc}` ' + get(kc + pc) for pc, *_ in PROCESSES]) + ' |')
    return rows

LINKS = ['## 바로가기', '',
 '| 보기 | 링크 |', '|---|---|',
 '| 웹 페이지 (GitHub Pages) | https://2023swhs3rd-a11y.github.io/matrix/ |',
 '| 웹 미리보기 (Pages 설정 전에도 열림) | https://htmlpreview.github.io/?https://github.com/2023swhs3rd-a11y/matrix/blob/main/index.html |',
 '| HTML 원본 | [index.html](index.html) |',
 '| AI 도구용 MCP 서버 | [mcp/README.md](mcp/README.md) (데이터: [data.json](data.json)) |',
 *[f'| {g} | ' + ' · '.join(f'[{s["name"]}](subjects/{s["id"]}.md)' for s in SUBJECTS if s['group'] == g) + ' |' for g in GROUPS],
 '| 이 문서 안 | [두 축](#두-축) · [전 과목 공통 매트릭스](#전-과목-공통-매트릭스) · [탐구 첫걸음](#탐구-첫걸음) · [탐구 경로 예시](#탐구-경로-예시) · [과목 융합 탐구](#과목-융합-탐구) · [편제표](#2022-개정-일반고-편제표) · [활용 안내](#활용-안내) |', '']

r = ['# 블룸의 개정 교육목표 분류로 보는 교과탐구활동 추천 매트릭스', '',
     'Anderson & Krathwohl(2001)의 개정 블룸 분류에서 **지식 차원(4)** × **인지 과정 차원(6)** 을 교차한 24칸에 탐구활동을 추천합니다. **2022 개정 교육과정** 고1 공통과목 14개(과학탐구실험 포함)와 2·3학년 일반선택·진로선택·융합선택 과목은 성취기준을 칸에 배치하고 과목별 활동을 따로 정리했습니다.', ''] + LINKS
r += ['## 두 축', '', '| 인지 과정 | 뜻 | 하위 과정 |', '|---|---|---|']
for c, ko, en, d, v in PROCESSES: r.append(f'| {c}. {ko} ({en}) | {d} | {v} |')
r += ['', '| 지식 차원 | 하위 유형 |', '|---|---|']
for c, ko, en, d in KNOWLEDGE: r.append(f'| {c}. {ko} ({en}) | {d} |')
r += ['', '## 성취수준과 견주기', '', '성취평가의 성취수준(A~E) 진술에 쓰이는 동사는 인지 과정과 대체로 이렇게 대응합니다. 같은 성취기준이라도 낮은 칸 활동은 하위 수준, 높은 칸 활동은 상위 수준 학생의 도착점으로 쓸 수 있습니다. 성취수준은 성취기준 도달 정도이고 칸은 활동이 요구하는 사고라서 같은 것은 아니니 참고용으로 보세요.', '', '| 인지 과정 | 닮은 성취수준 | 성취수준 진술의 동사 | 어려워하는 학생 지원 | 빨리 해낸 학생 심화 |', '|---|---|---|---|---|']
r += [f'| {c}. {ko} | {LEVELS[c][0]} | {LEVELS[c][1]} | {SCAFFOLD[c][0]} | {SCAFFOLD[c][1]} |' for c, ko, *_ in PROCESSES]
r += ['', '활동 옆 **평가도구** 표시는 ' + ', '.join(f"{v['org']} 「{v['name']}」" for v in SOURCES.values()) + '의 과제 상황과 평가 요소를 빌려 온 활동입니다(문항과 제시문은 옮기지 않음). 이 활동은 [tools/assess.py](tools/assess.py)에 과목별로 모여 있습니다(' + str(len(ASSESS)) + '과목). 모든 과목은 성취기준이 놓인 칸마다 그 성취기준을 근거로 한 활동이 있어야 하며 gen.py가 이를 검사합니다(평가도구가 없는 과목의 빈칸은 [tools/fill.py](tools/fill.py)에서 과제형 활동으로 채움).']
r += ['', '## 과목별 매트릭스', '', '| 구분 | 과목 | 성취기준 수 | 성취기준이 가장 많이 모인 칸 |', '|---|---|---|---|']
for s in SUBJECTS:
    cnt = {}
    for _, _, cells in s['standards']: cnt[cells[0]] = cnt.get(cells[0], 0) + 1
    top = sorted(cnt.items(), key=lambda x: -x[1])[:2]
    r.append(f'| {s["group"]} | [{s["name"]}](subjects/{s["id"]}.md) | {len(s["standards"])} | ' + ', '.join(f'{k}({cell_name(k)}) {n}개' for k, n in top) + ' |')
r += ['', '## 전 과목 공통 매트릭스', '', '각 칸: 추천 활동 · **산출물**', '']
r += md_matrix(lambda k: '<br>'.join('• ' + a for a in CELLS[k[0]][k[1]][0]) + f'<br>**산출물:** {CELLS[k[0]][k[1]][1]}')
r += ['', '## 탐구 첫걸음', '', '탐구와 교과 개념에 아직 익숙하지 않은 학생을 위한 다섯 단계입니다. 수업에서 배운 개념 하나를 직접 확인해 보는 데서 시작합니다.', '']
for _i, _st in enumerate(GUIDE_STEPS, 1):
    r.append(f"{_i}. **{_st['title']}** ({' · '.join(_st['cells'])}): {_st['do']} 확인: {_st['check']}")
r += ['', '**따라 해 보는 예시** (고1 공통과목)']
for _ex in GUIDE_EXAMPLES:
    r += ['', f"*{_ex['label']}: {_ex['title']}* ({SUBJ_BY_ID[_ex['subject']]['name']})", '']
    r += [f"- {_st['title']} ({_k}): {_t}" for (_k, _t), _st in zip(_ex['steps'], GUIDE_STEPS)]
r += [''] + ['- ' + _t.replace('<b>', '**').replace('</b>', '**') for _t in GUIDE_NOTES]
r += ['', '## 탐구 경로 예시', '']
for name, steps, desc in PATHS:
    r.append(f'- **{name}**: ' + ' → '.join(f'{s}({cell_name(s)})' for s in steps) + f'  \n  {desc}')
r += ['', '## 과목 융합 탐구', '', '두 과목의 성취기준이 매트릭스의 어느 칸에서 만나는지에 따라 융합 탐구의 유형을 나눴습니다.', '']
for t in FUSION_TYPES:
    r += [f'### {t["name"]}', '', f'- **매트릭스 위치:** {t["where"]}', f'- **특징:** {t["feature"]}', f'- **시작하기:** {t["tip"]}', '']
    for e in t['examples']:
        subs = ' + '.join(f'{SUBJ_BY_ID[sid]["name"]} [{code(SUBJ_BY_ID[sid], c)}] {k}' for sid, c, k in e['subjects'])
        r += [f'**{e["title"]}** ({subs})', '', f'- 탐구 질문: {e["q"]}', *[f'- {x}' for x in e['what']], f'- 산출물: {e["out"]}', f'- 더 탐구해 볼 내용: ' + ' / '.join(e['more']), *([f'- 참고한 서울대 아로리 사례: {e["ref"]}'] if e.get('ref') else []), '']
r += ['', '## 2022 개정 일반고 편제표', '', '과목 옆 표시는 내신 등급 산출 방식입니다(2025학년도 고1부터, 2028학년도 대입 적용). ' + ' · '.join(f'**{a}**: {b}' for a, b in GRADES.values()), '',
      '| 교과(군) | ' + ' | '.join(COLS) + ' |', '|---|' + '---|' * len(COLS)]
_bn = {s['name']: s['id'] for s in SUBJECTS}
for grp, name, cols in plan_rows():
    r.append(f'| {name} ({grp}) | ' + ' | '.join(', '.join((f'[{nm}](subjects/{_bn[nm]}.md)' if nm in _bn else nm) + f' `{GRADES[g][0]}`' for nm, g in col) or '–' for col in cols) + ' |')
r += ['', '5등급 비율은 10·24·32·24·10%입니다. 사회·과학 융합선택 9과목은 성취도(A~E)만, 체육·예술과 과학탐구실험1·2는 성취도(A·B·C)만, 교양은 이수 여부(P)만 적습니다. 출처: 교육부 고시 제2022-33호 총론, 교육부 「2028 대학입시제도 개편 확정안」(2023-12-27). 학교 편성표와 NCIC 원문으로 다시 확인하세요.']
r += ['', '## 활용 안내', '',
 '1. **성취기준 찾기:** 과목별 문서에서 수업할 성취기준의 칸을 확인합니다. 예: “이차함수의 최대, 최소를 탐구하고, 이를 실생활과 연결하여…” → 개념적 지식 × 적용(B3).',
 '2. **활동 고르기:** 그 칸의 과목별 활동을 고르거나, 전 과목 공통 활동을 과목 내용에 맞게 바꿉니다.',
 '3. **단계 배치:** 주된 칸의 왼쪽이나 위쪽 칸에서 시작해 2~4칸을 이어 탐구 경로를 만듭니다.',
 '4. **평가 정렬:** 주된 칸의 활동 결과물을 수행평가 대상으로 삼아 성취기준, 활동, 평가를 같은 칸에 맞춥니다. 화면 열 머리의 성취수준(E~A)을 채점기준표의 수준 구분에 겹쳐 봅니다.',
 '5. **기록의 흐름:** 탐구 기록은 배운 개념 → 스스로 세운 질문 → 방법 → 결과와 한계 → 다음 질문 순서로 남깁니다. 다른 과목의 개념을 쓴 경우 과목과 개념 이름을 함께 적습니다. 서울대학교 학생부종합전형 안내서는 학업역량을 “스스로 생각하고, 스스로 찾아서 깊이 있게 공부하는 노력”으로 설명합니다.',
 '6. **수업 안에서 시작하기:** 2024학년도 대입부터 수상경력, 개인 봉사활동 실적, 독서활동 상황, 자율동아리는 대입에 반영되지 않고, 정규 교육과정 밖의 소논문은 적을 수 없습니다(교육부 「대입제도 공정성 강화 방안」, 2019). 서울대 아로리 ‘나도 입학사정관’ 2024~2026학년도 사례도 수업 안 탐구와 세특이 중심입니다.', '',
 '## 출처와 수정 방법', '',
 '- 성취기준: 교육부 고시 제2022-33호 2022 개정 교육과정. 공개 정리 자료에서 옮긴 뒤 과목마다 다른 공개 자료와 문장을 대조했지만(2026-10-29), [국가교육과정정보센터(NCIC)](https://www.ncic.re.kr) 원문과 다시 확인해 사용하세요. ' + MISSING_TXT + '',
 '- 탐구·기재 예시의 기록 흐름과 수업 안 탐구 원칙: [서울대학교 아로리 ‘나도 입학사정관’](https://snuarori.snu.ac.kr/admissions/officer) 2014~2026학년도 평가 사례, [서울대학교 입학본부](https://admission.snu.ac.kr/) 학생부종합전형 안내서(2021~2027학년도).',
 '- 칸 배치는 성취기준의 동사(인지 과정)와 목적어(지식 차원)를 기준으로 한 예시이며 교사 판단에 따라 바꿀 수 있습니다.',
 '- 내용은 `tools/data.py`(공통)와 `tools/subjects.py`(고1 공통), `tools/subjects_common2.py`(고1 2학기·과학탐구실험), `tools/subjects_general.py`(일반선택), `tools/subjects_career.py`(진로선택), `tools/subjects_convergence.py`(융합선택)에 있습니다. 과목별 칸 상세 예시(주제탐구 예시와 세특 기재 예시)는 `tools/detail/<과목 id>.txt`에 있습니다. 고친 뒤 `cd tools && python3 gen.py`를 실행하면 `index.html`, `README.md`, `subjects/*.md`가 다시 만들어집니다.', '',
 '작성: 봉일천고등학교 진로진학부장 전중수 (jungsooj@korea.kr)', '',
 'Anderson, L. W., & Krathwohl, D. R. (Eds.). (2001). *A Taxonomy for Learning, Teaching, and Assessing: A Revision of Bloom’s Taxonomy of Educational Objectives.* Longman.', '']
open(os.path.join(ROOT, 'README.md'), 'w').write('\n'.join(r))

os.makedirs(os.path.join(ROOT, 'subjects'), exist_ok=True)
for s in SUBJECTS:
    m = [f'# {s["name"]} 탐구활동 추천 매트릭스', '',
         f'2022 개정 교육과정 {s["name"]} 성취기준 {len(s["standards"])}개를 개정 블룸 분류 칸에 배치하고, 칸마다 과목에 맞춘 탐구활동을 정리했습니다. [전체 README로 돌아가기](../README.md)', '',
         '## 성취기준 배치', '', '주된 칸은 굵게 표시했습니다.', '', '| 코드 | 성취기준 | 칸 |', '|---|---|---|']
    for c, t, cells in s['standards']:
        m.append(f'| [{code(s, c)}] | {t} | ' + ', '.join((f'**{k}** {cell_name(k)}' if i == 0 else f'{k} {cell_name(k)}') for i, k in enumerate(cells)) + ' |')
    by = {}
    for c, _, cells in s['standards']:
        for k in cells: by.setdefault(k, []).append(c)
    m += ['', '## 과목별 활동 매트릭스', '', '활동 뒤 괄호는 관련 성취기준 코드 뒷자리, 칸 끝의 “성취기준”은 그 칸에 배치된 성취기준입니다. 성취기준이 없는 칸(—)은 이 과목의 교육목표에 해당하지 않아 활동을 제시하지 않았습니다.', '']
    def get(k, s=s):
        if k not in by: return '—'
        own = [a for a in s['cells'][k] if set(x for x in a[1].split(',') if x) & set(by[k])] or s['cells'][k]
        acts = '<br>'.join('• ' + a + (f' ({cs.replace(",", ", ")})' if cs else '') for a, cs, *_ in own)
        return acts + (f'<br>**성취기준:** {", ".join(by[k])}' if k in by else '')
    m += md_matrix(get)
    m.append('')
    open(os.path.join(ROOT, 'subjects', f'{s["id"]}.md'), 'w').write('\n'.join(m))
# 세특 예시 점검: 대입 미반영 항목에 기대는 표현은 경고, 과목별 확장·과목 연결 문장 수 요약
import re as _re
_BAD = _re.compile(r'수상(함|했|하여|경력)|소논문|교외 (활동|대회)|캠프에 참가|R&E|봉사(에|활동에) 참여|인턴')
_EXT = _re.compile(r'확장|후속|더 나아가|다음 (과제|탐구|단계|실험)|다음에는|에도 적용|추가 탐구|추가 질문|새로운 질문|궁금증|이어 가기로|이어서')
_CROSS = _re.compile(r'(국어|수학|영어|사회|과학|물리|화학|생명|지구|역사|윤리|지리|정보|미술|음악|체육|기술|경제|통계|확률|기하|미적분|대수)\S{0,6}\s*(과목|시간|수업|교과)에서 배운|시간에 배운|에서 배운 .{0,12}(개념|원리|공식|방법)')
_low = []
for _s in SUBJECTS:
    _ex = load_detail(_s['id']) or {}
    _mapped = {c for _st in _s['standards'] for c in _st[2]}  # 화면에 예시가 나오는 칸
    assert not _ex or _mapped <= set(_ex), f"칸 예시 누락: {_s['id']} {sorted(_mapped - set(_ex))}"
    for _k, _v in _ex.items():
        if _k in _mapped and _BAD.search(_v['r']): print('경고: 대입 미반영 항목 표현', _s['id'], _k, _BAD.search(_v['r']).group(0))
    _n = sum(1 for _k, _v in _ex.items() if _k in _mapped and (_EXT.search(_v['r']) or _CROSS.search(_v['r'])))
    if _n < 2: _low.append(f"{_s['id']}({_n})")
print(f'확장·과목 연결 문장 2칸 미만 과목 {len(_low)}개:', ' '.join(_low))
# MCP 서버(mcp/)가 읽는 데이터: GitHub Pages로 /matrix/data.json 에 함께 배포된다
_TABROW = {'역사': '사회', '도덕': '사회', '체육': '체육·예술', '음악': '체육·예술', '미술': '체육·예술', '연극': '체육·예술',
           '기술·가정': '생활·교양', '정보': '생활·교양', '한문': '생활·교양', '교양': '생활·교양'}
_data = payload()
_data['meta'] = {'title': '블룸의 개정 교육목표 분류로 보는 교과탐구활동 추천 매트릭스',
    'updated': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M'),
    'subjects': len(SUBJECTS), 'standards': sum(len(x['standards']) for x in SUBJECTS),
    'source': '교육부 고시 제2022-33호 2022 개정 교육과정(국가교육위원회 고시 제2026-1호 일부개정 반영) [별책 4] 고등학교 교육과정',
    'framework': 'Anderson, L. W., & Krathwohl, D. R. (Eds.). (2001). A Taxonomy for Learning, Teaching, and Assessing. Longman.',
    'author': '봉일천고등학교 진로진학부', 'site': 'https://2023swhs3rd-a11y.github.io/matrix/'}
_data['paths'] = [{'name': n, 'cells': c, 'desc': d} for n, c, d in PATHS]
_data['tabs'] = {x['area']: _TABROW.get(x['area'], x['area']) for x in SUBJECTS}
open(os.path.join(ROOT, 'data.json'), 'w').write(json.dumps(_data, ensure_ascii=False, separators=(',', ':')))
# 성취기준이 놓였는데 그 성취기준의 활동이 없는 칸 목록(평가도구 반영 작업의 할 일 목록)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gaps.tsv'), 'w', encoding='utf-8') as _f:
    _f.write('과목id\t과목\t성취기준\t칸\n' + ''.join('\t'.join(g) + '\n' for g in GAPS))
print(f'성취기준은 놓였으나 활동이 없는 칸 {len(GAPS)}곳, {len({g[0] for g in GAPS})}과목 (tools/gaps.tsv)')
print('ok')
