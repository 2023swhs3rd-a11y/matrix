#!/usr/bin/env node
// MCP 서버 시험: 저장소의 data.json(tools/gen.py 생성물)으로 HTTP 요청 단위로 도구·프롬프트를 확인한다.
//   node mcp/test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { handle, TOOLS, PROMPTS } from './src/mcp.js';

const data = JSON.parse(readFileSync(new URL('../data.json', import.meta.url), 'utf8'));
const getData = async () => data;
let id = 0;
const post = async body => handle(new Request('https://x.test/mcp', {
  method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
}), getData);
const call = async (method, params) => (await (await post({ jsonrpc: '2.0', id: ++id, method, params })).json());
const tool = async (name, args = {}) => {
  const r = await call('tools/call', { name, arguments: args });
  assert.ok(r.result, `${name}: ${JSON.stringify(r.error)}`);
  return { out: JSON.parse(r.result.content[0].text), isError: r.result.isError };
};

// 연결·HTTP
const init = await call('initialize', { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'test', version: '0' } });
assert.equal(init.result.protocolVersion, '2025-06-18');
assert.ok(init.result.capabilities.tools && init.result.instructions);
assert.equal((await call('initialize', { protocolVersion: '1999-01-01' })).result.protocolVersion, '2025-06-18');
assert.equal((await post({ jsonrpc: '2.0', method: 'notifications/initialized' })).status, 202);
assert.deepEqual((await call('ping')).result, {});
assert.equal((await call('nope')).error.code, -32601);
assert.equal((await handle(new Request('https://x.test/mcp'), getData)).status, 405);
assert.equal((await handle(new Request('https://x.test/mcp', { headers: { Accept: 'text/html' } }), getData)).status, 200);
assert.equal((await handle(new Request('https://x.test/'), getData)).status, 200);
assert.equal((await handle(new Request('https://x.test/mcp', { method: 'POST', body: '{' }), getData)).status, 400);
const batch = n => Array.from({ length: n }, (_, i) => ({ jsonrpc: '2.0', id: i, method: 'ping' }));
assert.equal((await (await post(batch(20))).json()).length, 20);
assert.equal((await post(batch(21))).status, 400);
assert.equal((await post({ jsonrpc: '2.0', id: 1, method: 'ping', params: { pad: 'x'.repeat(70000) } })).status, 413);

// 목록
const tl = (await call('tools/list')).result.tools;
assert.equal(tl.length, TOOLS.length);
for (const t of tl) assert.ok(t.name && t.description && t.inputSchema?.type === 'object' && !('run' in t), t.name);
assert.equal((await call('prompts/list')).result.prompts.length, PROMPTS.length);

// data_info
const info = (await tool('data_info')).out;
assert.equal(info.subjects, data.subjects.length);
assert.equal(info.칸.length, 24);
assert.equal(Object.values(info.교과탭별과목수).reduce((a, b) => a + b, 0), data.subjects.length);

// list_subjects
const all = (await tool('list_subjects')).out;
assert.equal(all.결과수, data.subjects.length);
assert.equal(all.목록.reduce((n, s) => n + s.성취기준수, 0), data.meta.standards);
const lang = (await tool('list_subjects', { area: '제2외국어' })).out;
assert.ok(lang.결과수 > 0 && lang.목록.every(s => s.탭 === '제2외국어'));
const hist = (await tool('list_subjects', { area: '사회', keyword: '한국사' })).out;
assert.ok(hist.결과수 > 0, '사회 탭에 역사 과목이 들어가야 함');

// get_subject
const kor = (await tool('get_subject', { subject: '공통 국어1' })).out;
assert.equal(kor.id, 'kor');
assert.ok(kor.성취기준.every(x => /^\[10공국1-\d\d-\d\d\]$/.test(x.코드)));
assert.equal(kor.탐구경로.length, 3);
const pl = new Set(kor.성취기준.flatMap(x => x.칸));
for (const c of kor.칸별활동) assert.ok(pl.has(c.칸), `성취기준 없는 칸에 활동: ${c.칸}`);
const miss = await tool('get_subject', { subject: '없는과목' });
assert.ok(miss.isError && miss.out.오류);

// search_standards
const s1 = (await tool('search_standards', { keyword: '논증' })).out;
assert.ok(s1.결과수 > 0 && s1.목록.every(x => x.성취기준.includes('논증')));
const s2 = (await tool('search_standards', { subject: 'kor', cell: 'b5' })).out;
assert.ok(s2.결과수 > 0 && s2.목록.every(x => x.칸.includes('B5') && x.과목 === '공통국어1'));
assert.ok((await tool('search_standards', { cell: 'E9' })).isError);

// get_cell
const c1 = (await tool('get_cell', { cell: 'a1' })).out;
assert.equal(c1.칸, 'A1');
assert.ok(c1.공통활동.length && c1.세특기재예시.length && !c1.과목);
const kc = kor.성취기준[0].칸[0];
const c2 = (await tool('get_cell', { cell: kc, subject: 'kor' })).out;
assert.ok(c2.과목.성취기준.length && c2.과목.탐구예시?.세특예시, '과목 탐구 예시');
const empty = ['A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6'].find(k => !pl.has(k));
if (empty) { const c3 = (await tool('get_cell', { cell: empty, subject: 'kor' })).out; assert.ok(c3.과목.안내 && !c3.과목.활동) }

// recommend_by_topic
const r1 = (await tool('recommend_by_topic', { topic: '기후 변화' })).out;
assert.equal(r1.칸별추천.length, 24);
assert.ok(r1.관련성취기준수 > 0 && r1.칸별추천.every(c => c.활동틀.length === 2 && !c.활동틀.some(t => t.includes('{t}'))));
const r2 = (await tool('recommend_by_topic', { topic: '인공지능 윤리', area: '사회', cells: ['B4', 'c6'] })).out;
assert.deepEqual(r2.칸별추천.map(c => c.칸), ['B4', 'C6']);
assert.ok(r2.관련성취기준.every(x => data.tabs[data.subjects.find(s => s.name === x.과목).area] === '사회'));

// get_fusion
const f1 = (await tool('get_fusion')).out;
assert.equal(f1.유형.length, data.fusion.length);
assert.ok(f1.결과수 > 0 && f1.유형[0].예시[0].과목.length >= 2);
const f2 = (await tool('get_fusion', { subject: '생명과학' })).out;
assert.ok(f2.유형.every(t => t.예시.every(e => e.과목.some(x => x.과목 === '생명과학'))));

// 프롬프트
for (const p of PROMPTS) {
  const args = Object.fromEntries(p.arguments.map(x => [x.name, '시험']));
  const g = await call('prompts/get', { name: p.name, arguments: args });
  assert.ok(g.result.messages[0].content.text.length > 50, p.name);
  assert.equal((await call('prompts/get', { name: p.name, arguments: {} })).error.code, -32602);
}

// 평가도구 근거와 성취수준 대응
{
  const { out } = await tool('get_subject', { subject: '금융과 경제생활' });
  const acts = out.칸별활동.flatMap(c => c.활동);
  assert.ok(acts.some(a => a.근거 && a.근거.includes('경기 성취평가 표준화 평가도구')), '금융 활동 근거');
  const { out: c } = await tool('get_cell', { cell: 'B4', subject: 'finance' });
  assert.match(c.성취수준대응, /성취수준 B/);
  assert.ok(c.수준별지원 && c.수준별지원.하위수준);
  assert.ok(c.과목.활동.some(a => a.근거));
}
console.log(`ok: 도구 ${TOOLS.length}개, 프롬프트 ${PROMPTS.length}개, 과목 ${data.subjects.length}개, 성취기준 ${data.meta.standards}개`);
