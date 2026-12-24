# docs/ROADMAP.md — 마일스톤 체크리스트

> 설계 배경은 [docs/SPEC.md](./SPEC.md), 작업 규칙은 [AGENTS.md](../AGENTS.md).
> 체크박스는 완료될 때마다 갱신합니다. 각 마일스톤 끝의 **완료 기준(DoD)**을 모두 만족해야 다음으로 넘어갑니다.

---

## M0 — 블루프린트 ✅ (2026-12-24)

- [x] 저장소 공개(`proverb-quiz-web`, public) 및 `main` 브랜치
- [x] 제품 방향 정리: `README.md`, `docs/SPEC.md`, `docs/ROADMAP.md`
- [x] AI 협업 규칙: `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`
- [x] 데이터 스키마: `data/proverbs.schema.json`
- [x] 검증된 속담 10개 + 출처: `data/proverbs.json` (2026-12-24 검증)
- [x] 검증기: `scripts/validate.py` (표준 라이브러리만)

**DoD**: `python3 scripts/validate.py` 통과, 문서 간 링크 일관, 프론트엔드 없음(의도적).

---

## M1 — 데이터 확장 & 검증 체계

- [ ] 속담 30~50개로 확장 (국가·언어 다양성, 난이도 3 포함)
- [ ] 모든 항목 출처 2개 교차 확인, `sourceUrl` HTTP 200 확인
- [ ] `data/proverbs.json` 중복·태그 어휘 정리 (`validate.py` 통과)
- [ ] (선택) GitHub Actions: push/PR마다 `python3 scripts/validate.py`
- [ ] 링크 생존 점검 스크립트(선택): `scripts/check_sources.py` — 각 `sourceUrl`의 HTTP 상태 출력
- [ ] 데일리 선택 분포 점검: `--preview 365`로 한 해 동안 모든 속담이 고르게 나오는지 확인

**DoD**: 속담 ≥ 30개, `validate.py` 통과, `--preview 30`에서 연속 날짜의 3문제가 매일 서로 다른 3개이며 특정 속담 쏠림이 심하지 않음.

---

## M2 — 데일리 3문제 정적 UI (MVP)

- [ ] `index.html`, `styles.css`, `app.js` (바닐라, 빌드 없음, 외부 요청 0)
- [ ] KST 날짜 키 + FNV-1a/mulberry32 결정적 선택 — `python3 scripts/validate.py --preview 7` 결과와 일치 확인
- [ ] 문제 카드: 직역 + 원문 선공개 → 힌트 1(국가·언어, −15) → 힌트 2(`hintKo`, −25) → 4지선다(결정적 셔플) → 정답 공개 카드(뜻·한국어 대응·발음·해설·출처 링크·태그)
- [ ] 점수 모델: 100 / −15 / −25 / 오답 0 / 총점 300
- [ ] 결과 요약: 총점, 문제별 🟩🟨🟥, streak, 복사용 공유 텍스트 버튼
- [ ] `localStorage` `proverb-quiz-web:v1`: 진행 중 이어 풀기, 완료 기록, streak 규칙, 60일 보관
- [ ] 다크모드(`prefers-color-scheme`), 모바일 우선, 접근성(aria-live, 포커스, 기호 병행)
- [ ] 데이터 로드 실패(`file://` 등) 시 안내 문구 표시 (빈 화면 금지)
- [ ] `404.html` 또는 해시 라우팅 폴백 정리

**DoD**: `python3 -m http.server 8000`으로 열어 콘솔 JS 오류 0, 3문제 완주→요약→새로고침 후 기록 유지, 360px 폭에서 가로 스크롤 없음, Lighthouse 모바일 성능 95+ (목표).

---

## M3 — SEO 아카이브 페이지

- [ ] 아카이브 목록·상세(검색·국가 필터, `#/archive/{slug}`)
- [ ] `scripts/generate_pages.py`: `/proverbs/{slug}/index.html` + `/proverbs/index.html` 허브 정적 생성
- [ ] 페이지 메타: title/description/canonical/OG/Twitter, JSON-LD(`DefinedTerm` + `BreadcrumbList`)
- [ ] `sitemap.xml`, `robots.txt` 자동 생성
- [ ] 아카이브 → "오늘의 3문제" CTA, 관련 속담 내부 링크
- [ ] 연습 모드(랜덤 3문제, streak 미반영)

**DoD**: 모든 속담 상세 페이지가 정적 HTML로 생성되고, `validate.py`와 생성 스크립트가 함께 통과, 사이트맵에 전체 URL 포함.

---

## M4 — 공유 카드 · 수익화 · 실험 기능

- [ ] 공유용 시각 비교 카드(OG 이미지 `/og/{slug}.png` 또는 canvas 생성)
- [ ] 모순쌍 밸런스 게임 실험 페이지 (SPEC §6.3) — 먼저 한국 속담 쌍으로 프로토타입
- [ ] 광고 슬롯 자리(결과 요약 아래, 아카이브 상세 끝) — 높이 예약, `hidden` 상태
- [ ] 소개·개인정보처리방침·문의 페이지, 쿠키 동의(필요 지역)
- [ ] 호스팅 연결 및 도메인 결정 (Cloudflare Pages 등)
- [ ] AdSense 신청 (콘텐츠 ≥ 50개, 정책 페이지 준비 후)
- [ ] (선택) 쿠키 없는 분석 도구 도입

**DoD**: 광고를 켜기 전후 모두 게임 흐름·Core Web Vitals에 악영향 없음, 정책 페이지 링크 노출.

---

## M5 — 영어판 · 글로벌 확장

- [ ] 스키마 확장: `literalEn`, `meaningEn`, `explanationEn`(또는 `proverbs.en.json`)
- [ ] `/en/` 라우트·UI 문자열 i18n(간단한 사전 객체), `hreflang`
- [ ] 영어판 아카이브 정적 페이지 + 사이트맵
- [ ] 영어권 검색 키워드 대응(예: "Polish proverbs with literal translation")
- [ ] (선택) LLM 자유 서술 채점 실험 — 서버리스 함수, 비용 상한·남용 방지 포함

**DoD**: 영어 UI로 데일리 3문제 완주·공유 가능, 두 언어 페이지의 canonical/hreflang 정상.

---

## 이후 아이디어 (Backlog)

- [ ] PWA(홈 화면 추가) + KST 자정 알림(선택 허용)
- [ ] 날짜별 아카이브("지난 문제 다시 풀기")
- [ ] 친구에게 보내는 도전 링크(같은 3문제 비교 — 결과는 서버 없이 링크 파라미터로)
- [ ] 사용자 제안 속담(검토 후 반영)
- [ ] 한국 속담 ↔ 외국 속담 매칭 콘텐츠
- [ ] 콘텐츠 시리즈: "세계의 동물 속담", "음식 속담" 등 묶음 페이지

---

## 결정 기록 (Decision log)

| 날짜 | 결정 | 이유 |
|---|---|---|
| 2026-12-24 | 서버 없는 정적 사이트, 데일리 3문제 + 아카이브 | 비용 0원, 유지보수 최소, 검색 유입 확보 |
| 2026-12-24 | 직역·원문 선공개, 국가·언어는 힌트(−15) | 외국어를 몰라도 즐길 수 있게, 힌트에 비용 부여 |
| 2026-12-24 | 4지선다 기본, LLM 자유 서술은 선택 기능 | 핵심 루프는 외부 서비스 없이 동작해야 함 |
| 2026-12-24 | 데이터는 `proverbs.json` 단일 원천 + 스키마 + 검증기 | AI 에이전트가 안전하게 속담을 추가할 수 있게 |
| 2026-12-24 | 블루프린트 단계에서는 프론트엔드·Pages 미구축 | 방향성 합의 우선(사용자 요청) |
