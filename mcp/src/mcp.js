// 블룸 교과탐구활동 매트릭스 MCP 서버의 본체: JSON-RPC 처리와 도구·프롬프트.
// 런타임 의존성 없음. Cloudflare Workers(src/worker.js)와 Node 시험(test.mjs)이 함께 쓴다.
// 규격: Model Context Protocol, Streamable HTTP 전송의 상태 없는(stateless) JSON 응답 방식.
// 데이터: tools/gen.py 가 만드는 data.json(GitHub Pages /matrix/data.json).

export const SERVER = { name: 'bloom-matrix', title: '블룸 교과탐구활동 매트릭스', version: '1.0.0' };
const PROTOCOLS = ['2025-06-18', '2025-03-26', '2024-11-05'];
const SITE = 'https://2023swhs3rd-a11y.github.io/matrix/';

const INSTRUCTIONS = `블룸의 개정 교육목표 분류(지식 4차원 A~D × 인지 과정 6단계 1~6, 24칸)에 2022 개정 교육과정 고등학교 과목의 성취기준을 배치하고, 칸별 교과탐구활동과 학교생활기록부 세부능력 및 특기사항(세특) 기재 예시를 제공하는 서버입니다.
- 칸 이름: A 사실적·B 개념적·C 절차적·D 메타인지 지식 × 1 기억·2 이해·3 적용·4 분석·5 평가·6 창안. 예) B4 = 개념적 지식 × 분석.
- 성취기준 문장은 [별책 4] 고등학교 교육과정 원문입니다. 답할 때 성취기준 코드(예: [10공국1-01-01])를 함께 제시하세요. 성취기준의 칸 배치는 교사 판단을 돕기 위한 예시입니다.
- 과목을 정하면 그 과목 성취기준이 놓인 칸의 활동만 추천하세요. 성취기준이 없는 칸의 활동을 과목 활동처럼 만들어 내지 마세요.
- 세특 예시는 문장 틀을 보여 주는 예시입니다. 학생이 실제로 한 활동·과정·깨달음으로 바꿔 쓰도록 안내하고, 예시를 그대로 옮겨 쓰게 하지 마세요.
- 모든 활동은 정규 수업 안에서 할 수 있는 규모입니다. 수상 경력, 교외 활동·대회, 소논문은 학교생활기록부에 적을 수 없으니 제안하지 마세요.
- 학생 이름 같은 개인정보는 받지 않습니다. 매트릭스 화면: ${SITE}`;

const AREAS = ['국어', '수학', '영어', '사회', '과학', '체육·예술', '생활·교양', '제2외국어'];
const GROUPS = ['고1 공통', '일반선택', '진로선택', '융합선택'];
const CELL_RE = /^[A-D][1-6]$/;
const LENS_AREAS = ['국어', '수학', '영어', '사회', '과학'];

const norm = s => String(s ?? '').replace(/[\s·⋅()[\]]+/g, '').toLowerCase();
const has = (hay, needle) => norm(hay).includes(norm(needle));
const arr = v => (Array.isArray(v) ? v : v == null || v === '' ? [] : [v]);
const clean = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== '' && !(Array.isArray(v) && !v.length)));
const tab = (data, s) => (data.tabs && data.tabs[s.area]) || s.area;
const cellOf = c => String(c ?? '').trim().toUpperCase();
const page = (list, limit, def = 30) => list.slice(0, Math.min(Math.max(parseInt(limit, 10) || def, 1), 100));

function cellInfo(data, k) {
  const kn = data.knowledge.find(x => x[0] === k[0]), pr = data.processes.find(x => x[0] === k[1]);
  return { 칸: k, 이름: data.names[k], 지식차원: `${kn[1]}(${kn[3]})`, 인지과정: `${pr[1]}(${pr[3]})`, 하위과정: pr[4] };
}

// 과목 찾기: id, 정확한 이름, 띄어쓰기 무시 이름, 부분 일치 순
function findSubject(data, q) {
  const n = norm(q), S = data.subjects;
  return S.find(s => s.id === q) || S.find(s => norm(s.name) === n) || S.find(s => norm(s.name).includes(n)) || S.find(s => n.includes(norm(s.name)));
}
const subjMiss = (data, q) => {
  const n = norm(q);
  const near = data.subjects.filter(s => [...n].some(ch => s.name.includes(ch))).slice(0, 8).map(s => s.name);
  return { 오류: `'${q}' 과목을 찾지 못했습니다. list_subjects 로 과목 이름을 확인하세요.`, 비슷한과목: near };
};
const std = (s, x) => ({ 코드: `[${x[0]}]`, 과목: s.name, 성취기준: x[1], 칸: x[2] });
const placed = s => [...new Set(s.standards.flatMap(x => x[2]))].sort();
const example = e => e && clean({ 제목: e.t, 탐구질문: e.q, 단계: e.s, 산출물: e.o, 세특예시: e.r });

// 주제어 점수: 화면의 '주제로 찾기'와 같은 규칙(주제어 3점, 연관어는 흔할수록 낮은 가중치)
function topicScorer(data, q) {
  let ts = String(q).split(/[\s,·/]+/).filter(x => x.length >= 2);
  if (!ts.length && q) ts = [String(q)];
  const rel = [];
  for (const t of ts) {
    const ks = data.related[t] ? [t] : Object.keys(data.related).filter(k => t.length >= 2 && k.length >= 2 && (k.includes(t) || t.includes(k)));
    for (const k of ks) for (const w of data.related[k]) if (!ts.includes(w) && !rel.includes(w)) rel.push(w);
  }
  const DF = {};
  const df = w => DF[w] ?? (DF[w] = data.subjects.reduce((n, s) => n + s.standards.filter(x => x[1].includes(w)).length, 0));
  const score = (text, withRel = true) => {
    let n = 0;
    for (const t of ts) if (text.includes(t)) n += 3;
    if (withRel) for (const w of rel) if (text.includes(w)) { const d = df(w); n += d <= 10 ? 1 : d <= 40 ? 0.6 : 0.3 }
    return n;
  };
  return { ts, rel, score };
}

const tabEnum = { type: 'string', enum: AREAS, description: '교과 탭(국어·수학·영어·사회·과학·체육·예술·생활·교양·제2외국어). 사회 탭에는 역사·도덕이 들어 있음' };
const cellProp = { type: 'string', pattern: '^[A-Da-d][1-6]$', description: '칸(A1~D6). A 사실적·B 개념적·C 절차적·D 메타인지 지식 × 1 기억·2 이해·3 적용·4 분석·5 평가·6 창안' };

// ── 도구 ──
export const TOOLS = [
  {
    name: 'list_subjects',
    title: '과목 목록',
    description: '매트릭스에 들어 있는 과목(고1 공통, 2·3학년 일반·진로·융합선택)을 교과 탭·과목군·이름으로 거른 목록입니다. 과목 이름이나 id를 확인할 때 먼저 씁니다.',
    inputSchema: { type: 'object', properties: { area: tabEnum, group: { type: 'string', enum: GROUPS }, keyword: { type: 'string', description: '과목 이름 일부' } } },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(data, a) {
      const L = data.subjects.filter(s => (!a.area || tab(data, s) === a.area) && (!a.group || s.group === a.group) && (!a.keyword || has(s.name, a.keyword)));
      return { 결과수: L.length, 목록: L.map(s => ({ id: s.id, 과목: s.name, 교과: s.area, 탭: tab(data, s), 과목군: s.group, 성취기준수: s.standards.length, 성취기준칸: placed(s) })) };
    },
  },
  {
    name: 'get_subject',
    title: '과목 상세',
    description: '한 과목의 성취기준 전체(코드·원문·배치된 칸)와 칸별 추천 활동, 과목에 맞춘 탐구 경로(입문형·심화형·성찰형)를 돌려줍니다. 칸별 탐구 예시와 세특 예시는 get_cell 로 봅니다.',
    inputSchema: { type: 'object', properties: { subject: { type: 'string', description: '과목 이름 또는 id(예: 공통국어1, 물리학, kor)' } }, required: ['subject'] },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(data, a) {
      const s = findSubject(data, a.subject);
      if (!s) return subjMiss(data, a.subject);
      const pl = new Set(placed(s));
      const cells = Object.keys(s.cells).filter(k => pl.has(k)).sort().map(k => ({ 칸: k, 이름: data.names[k], 활동: s.cells[k].acts.map(([t, c, src]) => clean({ 활동: t, 성취기준: c.map(x => `[${x}]`), 근거: src })) }));
      const paths = data.paths.map((p, i) => ({ 경로: p.name, 설명: p.desc, 기본칸: p.cells, 과목칸: (s.paths[i] || []).map(([c, o]) => (o ? `${c}(원래 ${o})` : c)) }));
      return { id: s.id, 과목: s.name, 교과: s.area, 과목군: s.group, 성취기준수: s.standards.length, 성취기준: s.standards.map(x => std(s, x)), 칸별활동: cells, 탐구경로: paths,
        안내: '탐구경로의 과목칸에서 "원래" 표시는 이 과목 성취기준이 없는 칸을 가까운 칸으로 바꾼 것입니다.', 화면: `${SITE}#${s.id}` };
    },
  },
  {
    name: 'search_standards',
    title: '성취기준 검색',
    description: '성취기준 원문과 코드를 낱말로 찾습니다. 교과 탭·과목군·과목·칸으로 거를 수 있고, 결과마다 배치된 칸이 붙습니다.',
    inputSchema: {
      type: 'object',
      properties: {
        keyword: { type: 'string', description: '성취기준 문장이나 코드에서 찾을 말(예: 논증, 확률, 12물리01)' },
        area: tabEnum, group: { type: 'string', enum: GROUPS }, subject: { type: 'string', description: '과목 이름 또는 id' }, cell: cellProp,
        limit: { type: 'integer', minimum: 1, maximum: 100, description: '최대 결과 수(기본 30)' },
      },
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(data, a) {
      let S = data.subjects;
      if (a.subject) { const s = findSubject(data, a.subject); if (!s) return subjMiss(data, a.subject); S = [s]; }
      S = S.filter(s => (!a.area || tab(data, s) === a.area) && (!a.group || s.group === a.group));
      const k = a.cell ? cellOf(a.cell) : '';
      if (k && !CELL_RE.test(k)) return { 오류: `칸은 A1~D6 형식이어야 합니다: ${a.cell}` };
      const L = S.flatMap(s => s.standards.filter(x => (!k || x[2].includes(k)) && (!a.keyword || has(x[1], a.keyword) || has(x[0], a.keyword))).map(x => ({ ...std(s, x), 교과: s.area })));
      return { 결과수: L.length, 목록: page(L, a.limit) };
    },
  },
  {
    name: 'get_cell',
    title: '칸 상세',
    description: '한 칸(A1~D6)의 뜻, 전 과목 공통 활동과 산출물, 수업 참여 활동, 주제탐구 예시, 세특 기재 예시를 돌려줍니다. 과목을 주면 그 과목 성취기준과 칸별 활동, 과목 탐구 예시(탐구 질문·단계·산출물·세특 예시)를 함께 돌려줍니다.',
    inputSchema: { type: 'object', properties: { cell: cellProp, subject: { type: 'string', description: '과목 이름 또는 id(선택)' } }, required: ['cell'] },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(data, a) {
      const k = cellOf(a.cell);
      if (!CELL_RE.test(k)) return { 오류: `칸은 A1~D6 형식이어야 합니다: ${a.cell}` };
      const d = data.detail[k], c = data.common[k];
      const out = { ...cellInfo(data, k), 공통활동: c.acts.map(x => x[0]), 공통산출물: c.out, 수업참여: d.part,
        주제탐구예시: d.ex.map(example), 세특기재예시: d.rec, 세특문장틀: d.tpl, 덧붙임: d.extra,
        성취수준대응: data.levels && data.levels[k[1]] ? `성취수준 ${data.levels[k[1]][0]} 진술의 동사(${data.levels[k[1]][1]})와 닮은 수행(참고용)` : undefined,
        수준별지원: data.scaffold && data.scaffold[k[1]] ? { 하위수준: data.scaffold[k[1]][0], 상위수준: data.scaffold[k[1]][1] } : undefined };
      if (!a.subject) return clean(out);
      const s = findSubject(data, a.subject);
      if (!s) return subjMiss(data, a.subject);
      const own = s.standards.filter(x => x[2].includes(k));
      const subj = { 과목: s.name, 성취기준: own.map(x => std(s, x)) };
      if (!own.length) {
        subj.안내 = `${s.name}에는 ${k} 칸에 놓인 성취기준이 없습니다. 이 과목은 다음 칸에 성취기준이 있습니다.`;
        subj.성취기준칸 = placed(s);
      } else {
        subj.활동 = (s.cells[k]?.acts || []).map(([t, cs, src]) => clean({ 활동: t, 성취기준: cs.map(x => `[${x}]`), 근거: src }));
        subj.탐구예시 = example(s.ex && s.ex[k]);
      }
      return clean({ ...out, 과목: clean(subj) });
    },
  },
  {
    name: 'recommend_by_topic',
    title: '주제로 활동 추천',
    description: '탐구 주제어(예: 미세플라스틱, 인공지능 윤리)로 24칸별 활동 틀을 채우고, 주제어와 연관어가 들어 있는 성취기준과 과목 활동을 찾아 줍니다. 매트릭스 화면의 "주제로 찾기"와 같은 규칙입니다.',
    inputSchema: {
      type: 'object',
      properties: {
        topic: { type: 'string', description: '탐구 주제어' },
        area: { type: 'string', enum: LENS_AREAS, description: '교과 관점(국어·수학·영어·사회·과학). 비우면 관련 성취기준이 많은 교과 순으로 고름' },
        cells: { type: 'array', items: { type: 'string', pattern: '^[A-Da-d][1-6]$' }, description: '볼 칸만(예: ["B4","C6"]). 비우면 24칸 전체' },
        limit: { type: 'integer', minimum: 1, maximum: 100, description: '성취기준·과목 활동 최대 수(기본 20)' },
      },
      required: ['topic'],
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(data, a) {
      const q = String(a.topic || '').trim();
      if (!q) return { 오류: '주제어를 입력하세요.' };
      const { rel, score } = topicScorer(data, q);
      const subs = data.subjects.filter(s => !a.area || tab(data, s) === a.area);
      const stds = [], acts = [];
      for (const s of subs) {
        for (const x of s.standards) { const n = score(x[1]); if (n >= 0.6) stds.push({ s, x, n, d: score(x[1], false) > 0 }) }
        const pl = new Set(placed(s));
        for (const k of Object.keys(s.cells).filter(k => pl.has(k))) for (const [t] of s.cells[k].acts) { const n = score(t); if (n >= 1) acts.push({ s, k, t, n }) }
      }
      stds.sort((p, r) => r.n - p.n); acts.sort((p, r) => r.n - p.n);
      const aw = {};
      for (const r of stds.slice(0, 40)) { const t = tab(data, r.s); aw[t] = (aw[t] || 0) + r.n }
      const order = LENS_AREAS.slice().sort((p, r) => (aw[r] || 0) - (aw[p] || 0));
      const keys = Object.keys(data.names);
      const want = arr(a.cells).map(cellOf).filter(k => CELL_RE.test(k));
      const cells = keys.filter(k => !want.length || want.includes(k)).map(k => {
        const i = keys.indexOf(k);
        const L = a.area ? [[a.area, data.lens[a.area][k]], ['추천', data.topic[k][i % 2]]] : [[order[0], data.lens[order[0]][k]], [order[1 + i % 4], data.lens[order[1 + i % 4]][k]]];
        return clean({ 칸: k, 이름: data.names[k], 활동틀: L.map(([v, t]) => `[${v}] ${t.split('{t}').join(q)}`),
          과목활동: acts.filter(r => r.k === k).slice(0, 2).map(r => `${r.t} (${r.s.name})`),
          성취기준: stds.filter(r => r.x[2][0] === k).slice(0, 3).map(r => `[${r.x[0]}]`) });
      });
      const n = Math.min(Math.max(parseInt(a.limit, 10) || 20, 1), 100);
      return clean({ 주제: q, 연관어: rel.slice(0, 12), 교과관점: a.area || order.slice(0, 2).join('·'), 칸별추천: cells,
        관련성취기준수: stds.length, 주제어직접포함: stds.filter(r => r.d).length,
        관련성취기준: stds.slice(0, n).map(r => ({ ...std(r.s, r.x), 주제어직접포함: r.d })),
        관련과목활동: acts.slice(0, n).map(r => ({ 과목: r.s.name, 칸: r.k, 활동: r.t })),
        안내: '활동틀은 주제어를 넣은 출발점입니다. 과목을 정한 뒤 get_cell(칸, 과목)으로 그 과목 성취기준에 맞는지 확인하세요.' });
    },
  },
  {
    name: 'get_fusion',
    title: '과목 융합 탐구',
    description: '두 과목 이상의 성취기준을 엮는 융합 탐구 유형(사실·자료 결합형 등)과 예시(과목·성취기준·칸·탐구 질문·활동·산출물)를 돌려줍니다. 유형 id나 과목·낱말로 거를 수 있습니다.',
    inputSchema: {
      type: 'object',
      properties: { type: { type: 'string', description: '유형 id 또는 이름 일부(비우면 전체)' }, subject: { type: 'string', description: '이 과목이 들어간 예시만' }, keyword: { type: 'string', description: '제목·탐구 질문에서 찾을 말' } },
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(data, a) {
      let subjId = null;
      if (a.subject) { const s = findSubject(data, a.subject); if (!s) return subjMiss(data, a.subject); subjId = s.id; }
      const types = data.fusion.filter(t => !a.type || t.id === a.type || has(t.name, a.type)).map(t => {
        const ex = t.examples.filter(e => (!subjId || e.subjects.some(x => x.id === subjId)) && (!a.keyword || has(e.title, a.keyword) || has(e.q, a.keyword)));
        return { id: t.id, 유형: t.name, 칸: t.cells, 위치: t.where, 특징: t.feature, 도움말: t.tip,
          예시: ex.map(e => clean({ 제목: e.title, 탐구질문: e.q, 과목: e.subjects.map(x => ({ 과목: x.name, 코드: `[${x.code}]`, 성취기준: x.text, 칸: x.cell })), 활동: e.what, 산출물: e.out, 확장: e.more, '참고(서울대 아로리 사례)': e.ref })) };
      }).filter(t => t.예시.length || (!subjId && !a.keyword));
      return { 결과수: types.reduce((n, t) => n + t.예시.length, 0), 유형: types };
    },
  },
  {
    name: 'data_info',
    title: '데이터 안내',
    description: '데이터 갱신 시각, 과목·성취기준 수, 출처, 24칸 이름표, 교과 탭별 과목 수를 돌려줍니다. 수록 범위를 묻거나 칸 이름을 확인할 때 씁니다.',
    inputSchema: { type: 'object', properties: {} },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(data) {
      const byTab = {};
      for (const s of data.subjects) byTab[tab(data, s)] = (byTab[tab(data, s)] || 0) + 1;
      return { ...data.meta, 교과탭별과목수: byTab, 칸: Object.keys(data.names).map(k => cellInfo(data, k)), 탐구경로: data.paths };
    },
  },
];

// ── 프롬프트(메뉴에서 고르는 질문 서식) ──
export const PROMPTS = [
  {
    name: 'inquiry_plan',
    title: '교과 탐구 설계',
    description: '과목과 관심 주제로 성취기준에 맞춘 단계별 탐구 계획을 만듭니다.',
    arguments: [
      { name: 'subject', description: '과목(예: 통합과학1, 공통국어2)', required: true },
      { name: 'interest', description: '관심 주제나 진로(예: 기후 변화, 간호사)', required: true },
    ],
    text: a => `${a.subject} 수업 안에서 할 수 있는 '${a.interest}' 관련 교과 탐구를 설계해 주세요.
1) get_subject 로 ${a.subject}의 성취기준과 탐구 경로를 보고, recommend_by_topic 으로 주제와 맞닿는 성취기준을 찾으세요.
2) 이 과목 성취기준이 놓인 칸만 써서 3~4단계 탐구 경로(칸 순서)를 정하고, 단계마다 get_cell(칸, 과목)의 예시를 참고해 탐구 질문·활동·산출물을 쓰세요.
3) 단계마다 근거 성취기준 코드를 붙이고, 교외 활동·대회·소논문은 넣지 마세요.`,
  },
  {
    name: 'seteuk_draft',
    title: '세특 문장 다듬기',
    description: '학생이 실제로 한 활동 메모를 칸과 성취기준에 맞춘 세특 문장 초안으로 정리합니다.',
    arguments: [
      { name: 'subject', description: '과목', required: true },
      { name: 'activity', description: '학생이 실제로 한 활동·과정·어려움·깨달음 메모(개인정보 없이)', required: true },
    ],
    text: a => `${a.subject} 세부능력 및 특기사항 문장 초안을 써 주세요. 학생 개인정보는 없습니다.
활동 메모: ${a.activity}
search_standards 로 이 활동과 맞는 ${a.subject} 성취기준과 칸을 찾고, get_cell(칸, 과목)의 세특 예시는 문장 구조만 참고하세요.
메모에 없는 활동이나 결과를 지어내지 말고, 과정·어려움·깨달음이 드러나게 2~3문장으로 쓰세요. '돋보임', '우수함' 같은 상투어와 수상·교외 활동·소논문은 쓰지 마세요. 끝에 근거 성취기준 코드를 따로 적어 주세요.`,
  },
];

// ── JSON-RPC ──
const ok = (id, result) => ({ jsonrpc: '2.0', id, result });
const fail = (id, code, message) => ({ jsonrpc: '2.0', id: id ?? null, error: { code, message } });

export async function rpc(msg, getData) {
  if (!msg || msg.jsonrpc !== '2.0' || typeof msg.method !== 'string') return fail(msg && msg.id, -32600, 'Invalid Request');
  const { id, method, params = {} } = msg;
  if (id === undefined) return null; // 알림(notifications/*): 응답 없음
  switch (method) {
    case 'initialize': {
      const v = PROTOCOLS.includes(params.protocolVersion) ? params.protocolVersion : PROTOCOLS[0];
      return ok(id, { protocolVersion: v, capabilities: { tools: { listChanged: false }, prompts: { listChanged: false } }, serverInfo: SERVER, instructions: INSTRUCTIONS });
    }
    case 'ping': return ok(id, {});
    case 'tools/list':
      return ok(id, { tools: TOOLS.map(({ run, ...t }) => t) });
    case 'tools/call': {
      const t = TOOLS.find(x => x.name === params.name);
      if (!t) return fail(id, -32602, `Unknown tool: ${params.name}`);
      try {
        const res = t.run(await getData(), params.arguments || {});
        return ok(id, { content: [{ type: 'text', text: JSON.stringify(res) }], isError: !!res.오류 });
      } catch (e) {
        return ok(id, { content: [{ type: 'text', text: `데이터를 불러오지 못했습니다: ${e.message}` }], isError: true });
      }
    }
    case 'prompts/list':
      return ok(id, { prompts: PROMPTS.map(({ text, ...p }) => p) });
    case 'prompts/get': {
      const p = PROMPTS.find(x => x.name === params.name);
      if (!p) return fail(id, -32602, `Unknown prompt: ${params.name}`);
      const a = params.arguments || {};
      const miss = p.arguments.filter(x => x.required && !a[x.name]).map(x => x.name);
      if (miss.length) return fail(id, -32602, `Missing arguments: ${miss.join(', ')}`);
      return ok(id, { description: p.description, messages: [{ role: 'user', content: { type: 'text', text: p.text(a) } }] });
    }
    default: return fail(id, -32601, `Method not found: ${method}`);
  }
}

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'POST, GET, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, Accept, Mcp-Session-Id, Mcp-Protocol-Version',
  'Access-Control-Expose-Headers': 'Mcp-Session-Id',
};
const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', ...CORS } });

const info = url => new Response(`${SERVER.title} MCP 서버 (v${SERVER.version})\n\n이 주소는 Claude 같은 AI 도구가 쓰는 주소라 브라우저에서는 이 안내만 보입니다.\nClaude 설정 › 커넥터 › 사용자 지정 커넥터 추가에 아래 주소를 넣으세요.\n${url.origin}/mcp\n\n매트릭스: ${SITE}\n`, { headers: { 'Content-Type': 'text/plain; charset=utf-8', ...CORS } });

const MAX_BODY = 64 * 1024, MAX_BATCH = 20;

// HTTP 요청 처리: POST /mcp 가 MCP 엔드포인트. GET / 은 사람이 보는 안내.
export async function handle(request, getData) {
  const url = new URL(request.url);
  if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: CORS });
  if (url.pathname === '/' && request.method === 'GET') return info(url);
  if (url.pathname !== '/mcp') return new Response('Not Found', { status: 404, headers: CORS });
  // 상태 없는 서버라 서버→클라이언트 SSE 스트림과 세션 종료는 지원하지 않는다(규격상 405). 브라우저로 연 사람에게는 안내를 보여 준다.
  if (request.method === 'GET' && (request.headers.get('Accept') || '').includes('text/html')) return info(url);
  if (request.method !== 'POST') return new Response('Method Not Allowed', { status: 405, headers: { Allow: 'POST', ...CORS } });
  if (+(request.headers.get('Content-Length') || 0) > MAX_BODY) return json(fail(null, -32600, 'Request too large'), 413);
  const text = await request.text();
  if (text.length > MAX_BODY) return json(fail(null, -32600, 'Request too large'), 413);
  let body;
  try { body = JSON.parse(text) } catch { return json(fail(null, -32700, 'Parse error'), 400) }
  if (Array.isArray(body)) {
    if (body.length > MAX_BATCH) return json(fail(null, -32600, `Batch too large (max ${MAX_BATCH})`), 400);
    const res = (await Promise.all(body.map(m => rpc(m, getData)))).filter(Boolean);
    return res.length ? json(res) : new Response(null, { status: 202, headers: CORS });
  }
  const res = await rpc(body, getData);
  return res ? json(res) : new Response(null, { status: 202, headers: CORS });
}
