# 블룸 교과탐구활동 매트릭스 MCP 서버

선생님과 학생이 Claude(또는 MCP를 지원하는 다른 AI 도구)에서 매트릭스의 성취기준, 칸별 탐구활동, 세특 기재 예시를 바로 찾아 쓸 수 있게 하는 원격 MCP 서버입니다. 로그인 없이 공개 데이터만 읽고, 아무것도 저장하지 않습니다.

- 운영 주소: `https://matrix.jjbic.workers.dev/mcp` (Cloudflare Workers)
- 규격: [Model Context Protocol](https://modelcontextprotocol.io) Streamable HTTP 전송, 상태 없는(stateless) JSON 응답(프로토콜 2025-06-18·2025-03-26·2024-11-05)
- 데이터: `tools/gen.py`가 만드는 저장소 루트의 `data.json`(GitHub Pages `https://2023swhs3rd-a11y.github.io/matrix/data.json`). 서버는 10분마다 새로 읽으므로, 과목이나 예시를 고쳐 `gen.py`를 돌리고 main에 반영하면 서버를 다시 배포할 필요가 없습니다.
- 남용 방지: 요청 본문 64KB, 한 번에 묶어 보내는 요청 20개까지.
- 런타임 의존성 없음: `src/mcp.js`(JSON-RPC·도구), `src/worker.js`(Cloudflare Workers 진입점). 2028 대입전형 MCP(`2028plan/mcp`)와 같은 구조입니다.

## 도구

| 도구 | 하는 일 |
|---|---|
| `list_subjects` 과목 목록 | 교과 탭·과목군·이름으로 과목 찾기, 과목별 성취기준 수와 성취기준이 놓인 칸 |
| `get_subject` 과목 상세 | 성취기준 전체(코드·원문·칸), 성취기준이 놓인 칸의 활동, 과목에 맞춘 탐구 경로(입문형·심화형·성찰형) |
| `search_standards` 성취기준 검색 | 낱말·코드로 성취기준 찾기(교과 탭·과목군·과목·칸으로 거르기) |
| `get_cell` 칸 상세 | 칸(A1~D6)의 뜻, 공통 활동, 수업 참여, 주제탐구 예시, 세특 기재 예시. 과목을 주면 그 과목 성취기준·활동·탐구 예시(질문·단계·산출물·세특 예시) |
| `recommend_by_topic` 주제로 활동 추천 | 주제어로 24칸 활동 틀을 채우고 관련 성취기준·과목 활동 찾기(화면의 "주제로 찾기"와 같은 규칙) |
| `get_fusion` 과목 융합 탐구 | 융합 탐구 6유형과 예시(과목·성취기준·칸·탐구 질문·활동·산출물) |
| `data_info` 데이터 안내 | 갱신 시각, 과목·성취기준 수, 출처, 24칸 이름표, 탐구 경로 |

프롬프트(메뉴에서 고르는 질문 서식): `inquiry_plan` 교과 탐구 설계, `seteuk_draft` 세특 문장 다듬기.

서버 안내문(instructions)에서 Claude에게 성취기준 코드 제시, 과목 성취기준이 있는 칸만 추천, 세특 예시를 그대로 옮기지 않기, 수상·교외 활동·소논문 제안 금지를 요청합니다.

## 처음 배포하기(한 번만)

Cloudflare 대시보드 › Workers & Pages › 만들기 › **Git 저장소 가져오기**에서 `2023swhs3rd-a11y/matrix`를 고르고, 루트 디렉터리를 `mcp`, 배포 명령을 `npx wrangler deploy`로 둡니다. 그 뒤로는 main에 push하면 자동으로 배포됩니다. 비밀값은 필요 없습니다.

직접 배포하려면 `mcp` 폴더에서 `npx wrangler deploy`를 실행합니다. 빌드 루트를 저장소 루트로 두어도 루트의 `wrangler.toml`이 `mcp/src/worker.js`를 배포합니다. 그러지 않으면 저장소의 `index.html`이 정적 사이트로 배포되어 `/mcp`가 404가 됩니다. 두 `wrangler.toml`의 내용은 같게 유지합니다.

## 선생님 설치 안내 (나눠 드릴 문구)

> 1. claude.ai(또는 Claude 앱) › 설정 › 커넥터 › **사용자 지정 커넥터 추가**
> 2. 이름: `블룸 탐구 매트릭스`, 주소: `https://matrix.jjbic.workers.dev/mcp` → 추가(로그인 없음)
> 3. 새 대화의 도구 메뉴에서 커넥터를 켜고 질문합니다. 예) "통합과학1에서 기후 변화로 할 수 있는 탐구를 B4·C6 칸으로 설계해 줘"
>
> 성취기준의 칸 배치와 세특 문장은 예시입니다. 학생이 실제로 한 활동으로 바꿔 쓰세요. 학생 이름 같은 개인정보는 넣지 마세요.

## 시험

```sh
cd tools && python3 gen.py && cd ..   # data.json 만들기
node mcp/test.mjs                     # 모든 도구·프롬프트·HTTP 응답 확인
```
