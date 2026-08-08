# 🍯 꿀템 리스트 자동화 파이프라인

스레드(Threads) 특가 글 자동 게시 → 카톡 오픈채팅방 유입 → 쿠팡 파트너스/토스쇼핑 수익화 자동화.

```
[특가 수집]──골드박스 API + 뽐뿌 RSS
     │
[신규 딜 선별]──중복 제거, 쿠팡 우선
     │
[쿠파스 딥링크 자동 생성]──파트너스 API
     │
[글 자동 생성]──스레드 본문 + 첫 댓글 + 카톡 메시지 (Claude 다듬기 옵션)
     │
├──▶ [스레드 자동 게시]──공식 API (본문 + 댓글에 링크·오픈챗)
├──▶ [feed.json 발행]──GitHub Pages
│         ├──▶ [카톡봇]──공기계 메신저봇R이 5분마다 읽어 방에 자동 전송
│         └──▶ [랜딩페이지]──꿀템 리스트 웹 (docs/index.html)
└──▶ [기록]──posted.json (중복 방지)
```

GitHub Actions가 하루 3회(KST 07:30 / 12:30 / 18:30) 자동 실행합니다. 서버 비용 0원.

---

## 1단계 — 저장소 만들기 (5분)

1. GitHub에 **Public 저장소** 생성
   - ✅ Public이어도 안전: 비밀키/토큰은 코드 파일이 아니라 **GitHub Secrets**(4단계)에만 저장됩니다. 코드에는 비밀이 없어요. (`.gitignore`가 토큰 파일 커밋도 차단)
   - Public이라야 무료로 Actions 자동실행 + Pages(랜딩/피드)가 됩니다.
2. 이 폴더 전체 업로드 (`git push` 또는 웹에서 드래그 업로드)
3. Settings → Pages → Source: `main` 브랜치 `/docs` 폴더 → Save
   - 랜딩페이지 주소: `https://<아이디>.github.io/<저장소>/`
   - 카톡봇이 읽는 피드: `https://<아이디>.github.io/<저장소>/feed.json`

## 2단계 — 쿠팡 파트너스 API 키 (5분)

1. [파트너스](https://partners.coupang.com) 로그인 → 링크 생성 → **API 키 발급** 메뉴
2. Access Key / Secret Key 복사
3. ※ API는 최종 승인된 계정에서 발급 가능

## 3단계 — Threads API 연동 (20분, 최초 1회)

1. [Meta for Developers](https://developers.facebook.com) → 앱 만들기 → 사용 사례에서 **"Threads API 액세스"** 선택
2. 앱 대시보드 → App roles → Roles → **Add People** → 내 스레드 계정을 **Threads Tester**로 추가
3. 스레드 앱 → 설정 → 계정 → **웹사이트 권한** → 초대 수락
4. 앱 대시보드 → Use cases → Threads API 설정 → **User Token Generator**에서 토큰 생성
   (권한: `threads_basic`, `threads_content_publish` 체크)
5. 단기 토큰이면 장기 토큰(60일)으로 교환:
   ```bash
   python src/post_threads.py exchange <단기토큰> <Threads앱시크릿>
   ```
6. 연동 확인:
   ```bash
   THREADS_ACCESS_TOKEN=<장기토큰> python src/post_threads.py whoami
   ```
   내 계정 id/username이 나오면 성공.

> ⏰ **토큰은 60일마다 만료** → 캘린더에 50일 반복 알림을 걸고, 그날 `python src/post_threads.py refresh` 실행 후 나온 새 토큰을 GitHub Secrets의 `THREADS_ACCESS_TOKEN`에 덮어쓰세요. (자세한 건 `docs/실행가이드.html` 7번)

> 본인 계정만 쓰는 구조라 **앱 심사 불필요** (Tester 권한으로 충분).

## 4단계 — GitHub Secrets 등록

저장소 Settings → Secrets and variables → Actions → New repository secret:

| 이름 | 값 | 필수 |
|---|---|---|
| `COUPANG_ACCESS_KEY` | 쿠파스 액세스 키 | ✅ |
| `COUPANG_SECRET_KEY` | 쿠파스 시크릿 키 | ✅ |
| `COUPANG_SUB_ID` | 채널 구분용 서브ID (예: threads) | 선택 |
| `THREADS_ACCESS_TOKEN` | 3단계의 장기 토큰 | ✅ |
| `OPENCHAT_URL` | 카톡 오픈채팅방 초대 링크 | ✅ |
| `ANTHROPIC_API_KEY` | 글 다듬기용 Claude API 키 | 선택 |

## 5단계 — 첫 실행

Actions 탭 → `deal-pipeline` → **Run workflow** (수동 실행) → 로그 확인.
게시 없이 테스트만 하려면 로컬에서:

```bash
python src/main.py --dry-run
```

## 6단계 — 카톡 완전자동 봇

`kakao_bot/SETUP.md` 참고 (공기계 + 메신저봇R). **반드시 부계정으로.**

---

## 운영 팁

- **게시량**: 스레드 하루 3~6개가 적정. 같은 문구 반복 금지 (템플릿이 자동으로 순환됨)
- **대가성 문구**: 모든 게시물 첫 줄 `#광고` + 댓글/카톡/랜딩에 전문 표기 — 공정위 표시광고법 필수, 빼면 파트너스 제재 대상
- **토스쇼핑**: 쉐어링크는 API가 없어 토스 앱에서 수동 발급 → 발급한 링크로 feed의 해당 딜을 교체하거나 카톡에 직접 공유 (매출 10% 정산)
- **성과 확인**: `python -c "from src.coupang_api import CoupangPartners; print(CoupangPartners().report('commission','20260801','20260808'))"`
- **리스크 관리**: 쿠팡 파트너스는 메신저 직접 공유를 제재한 사례가 있음 → 카톡방에는 랜딩페이지 경유 방식 병행 권장 (SETUP.md 마지막 섹션)

## 파일 구조

```
src/
  main.py            # 오케스트레이션 (수집→링크→글→게시→피드)
  collect_deals.py   # 골드박스 API + 뽐뿌 RSS 수집
  coupang_api.py     # 쿠파스 API (HMAC 서명, 딥링크, 골드박스, 리포트)
  write_content.py   # 스레드 글/댓글/카톡 메시지 생성 (+Claude 옵션)
  post_threads.py    # 스레드 게시 + 토큰 자동 갱신
kakao_bot/
  dealbot.js         # 메신저봇R 스크립트 (완전자동 전송)
  SETUP.md           # 공기계 세팅 가이드
docs/
  index.html         # 꿀템 리스트 랜딩페이지 (GitHub Pages)
  feed.json          # 카톡봇/랜딩이 읽는 특가 피드 (자동 생성)
.github/workflows/
  daily.yml          # 하루 3회 자동 실행
```
