# auto-monetize-agent

수요(트렌드) 데이터를 기반으로 니치를 자동 선정하고, 쿠팡파트너스 제휴 상품을 소개하는
인스타그램/페이스북 카드뉴스를 매일 자동 생성·발행하는 파이프라인입니다.

인프라 비용은 $0 (GitHub Actions + GitHub Pages 무료 티어)이고, 매달 지출은 거의 전부
Claude API 호출(캡션/카피 생성)에만 들어가므로 월 $20 예산 안에서 운영하도록 설계했습니다.

## 동작 방식

매일 GitHub Actions cron이 아래 순서로 실행합니다.

1. **니치 선정** (`src/trend_research.py`) — Google Trends(pytrends, 무료/키 불필요)로
   후보 쇼핑 키워드 목록의 최근 상승폭을 비교해 오늘의 주제를 고릅니다. 최근 14일간
   사용한 키워드는 자동으로 제외합니다(`state/history.json`).
2. **상품 탐색 + 제휴 링크 생성** (`src/coupang.py`) — 쿠팡파트너스 Open API로 해당
   키워드의 상품을 검색하고, 딥링크 API로 추적 가능한 제휴 링크를 만듭니다.
3. **카피 생성** (`src/content_writer.py`) — Claude API(Haiku)로 카드뉴스 슬라이드 문구,
   인스타그램 캡션, 해시태그를 생성합니다. 공정거래위원회 가이드라인에 따른 제휴 표기
   문구("쿠팡 파트너스 활동의 일환으로 일정 수수료를 제공받을 수 있습니다")가 캡션에
   자동으로 포함됩니다.
4. **이미지 제작** (`src/image_builder.py`) — Pillow로 1080x1350 카드뉴스 이미지를
   생성합니다.
5. **링크 페이지 생성** (`src/linkpage.py`) — 인스타그램은 캡션에 클릭 가능한 링크를
   넣을 수 없으므로, "오늘의 추천 상품" 랜딩 페이지(`docs/index.html`)를 만들어
   GitHub Pages로 호스팅하고, 인스타그램 프로필의 bio 링크는 이 페이지 URL 하나로
   고정합니다(최초 1회 수동 설정, 이후 내용만 매일 자동 갱신).
6. **발행** (`src/instagram_publish.py`, `src/facebook_publish.py`) — Meta Graph API로
   인스타그램 캐러셀 게시물을 발행하고, 동일 내용을 페이스북 페이지에도 크로스포스팅합니다.

## 왜 니치를 "경험"이 아니라 "수요"로 고르나

이 파이프라인은 운영자의 전문성이 아니라, 오늘 상승세인 쇼핑 카테고리를 데이터로 찾아
그 카테고리의 상품을 소개하는 방식입니다. `src/trend_research.py`의
`CANDIDATE_KEYWORDS` 리스트가 "탐색 가능한 니치 풀"이며, 원하는 카테고리를
자유롭게 추가/삭제할 수 있습니다.

## 필요한 계정 및 API 키 (사용자가 직접 가입해야 하는 항목)

Claude는 계정 생성이나 본인 인증을 대신 할 수 없으므로, 아래는 전부 직접 진행하셔야 합니다.

| 항목 | 용도 | 비용 |
|---|---|---|
| [Anthropic API 키](https://console.anthropic.com/) | 캡션/카피 생성 | 종량제, 월 $20 예산 내 충분히 운용 가능 (아래 비용 추정 참고) |
| [쿠팡파트너스](https://partners.coupang.com/) 가입 → Open API 키 발급 | 상품 검색 + 제휴 딥링크 생성 | 무료 (가입 시 본인 명의 계좌 연결 필요) |
| [Meta for Developers](https://developers.facebook.com/) 앱 생성 + Instagram Business 계정 연동 + Facebook 페이지 | 인스타그램/페이스북 자동 발행 | 무료 |
| [Pexels API 키](https://www.pexels.com/api/) (선택) | 배경 이미지가 필요할 때 보강용 | 무료 |
| GitHub 저장소 (이 프로젝트) | 실행 환경(Actions) + 링크 페이지 호스팅(Pages) | 무료 |

### Instagram/Facebook 토큰 발급 핵심 단계

개인/소규모 운영이라면 **Meta App Review(심사)는 받을 필요가 없습니다.** 앱을 "개발
모드"에 둔 채, 본인 계정을 앱의 관리자(Admin)로 추가하면 본인 소유 Instagram/Facebook
계정에 대해서는 바로 API를 쓸 수 있습니다. 심사는 "다른 사람"의 계정에 앱을 공개
제공할 때만 필요합니다.

1. [Meta for Developers](https://developers.facebook.com/apps)에서 비즈니스 유형 앱 생성 → 제품에 "Instagram" 추가.
2. 인스타그램 계정을 "프로페셔널(비즈니스/크리에이터)" 계정으로 전환하고 Facebook 페이지와 연결.
3. [Graph API Explorer](https://developers.facebook.com/tools/explorer/)에서 내 앱을
   선택하고, 권한(`pages_show_list`, `pages_read_engagement`, `pages_manage_posts`,
   `instagram_basic`, `instagram_content_publish`)을 추가해 단기(1시간) 사용자 토큰을 발급.
4. `python3 scripts/get_meta_tokens.py` 실행 → App ID/Secret과 위에서 발급한 단기
   토큰을 입력하면, **만료되지 않는** 페이지 액세스 토큰과 `IG_USER_ID`/`FB_PAGE_ID`를
   한 번에 뽑아줍니다. 출력된 값을 그대로 `.env`에 붙여넣으면 됩니다.
   (페이지 액세스 토큰은 장기 사용자 토큰으로 발급받으면 만료 기한이 없습니다. 단,
   비밀번호를 바꾸거나 앱 권한을 해제하면 함께 무효화되니 그 점만 유의하세요.)
5. `python3 scripts/check_meta_setup.py`로 `.env`에 넣은 값이 실제로 동작하는지
   (읽기 전용 호출로) 확인.

### 쿠팡파트너스 핵심 제약
- **승인 심사**: 가입 직후 바로 활동할 수 있는 게 아니라, 일정 기간 내 활동 실적(혹은 심사)에
  따라 계정이 유지/제한될 수 있습니다. 초기에는 소량 테스트로 시작하세요.
- **표시 의무**: 상품 소개 게시물에는 반드시 유료 제휴 활동임을 밝혀야 합니다
  (이 파이프라인은 캡션에 자동 삽입합니다. 임의로 제거하지 마세요).

## 로컬 설정

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# .env 파일을 열어 발급받은 키를 채워넣으세요
```

### 콘텐츠만 먼저 테스트 (발행 없이)

계정 승인을 기다리는 동안에도 콘텐츠 생성 파이프라인은 `ANTHROPIC_API_KEY`만으로
바로 테스트할 수 있습니다.

```bash
python3 main.py prepare --dry-run
```

`out/`(로컬 테스트) 또는 `docs/`(실제 실행) 폴더에 생성된 이미지/캡션을 확인하세요.

### 쿠팡 Open API 승인 전: 수동 입력 모드

쿠팡파트너스 Open API 키는 **누적 판매금액 15만원**을 달성해야 발급 신청이 가능합니다
(수익이 아니라 판매금액 기준). 그 전까지는 대시보드의 "링크 생성" 메뉴에서 직접 만든
상품 링크를 가지고도 캡션/이미지/발행 파이프라인을 그대로 쓸 수 있습니다.

```bash
cp products.json.example products.json
# products.json을 열어 상품명/가격/이미지 URL/제휴 링크를 직접 채워넣으세요
python3 main.py manual --niche "캠핑의자" --products-file products.json --dry-run
```

`--dry-run`을 빼면 `docs/`에 실제 발행용 이미지가 생성되고(`publish`로 이어서 발행 가능),
`--niche`를 생략하면 실행 중에 물어봅니다. 15만원 달성 후 Open API 키를 발급받으면
`prepare`/`run` 명령으로 완전 자동화 모드로 전환하면 됩니다.

### 릴스/쇼츠용 세로 영상 만들기

카드뉴스(이미지 캐러셀) 대신, 같은 상품 데이터로 AI 내레이션 + 배경음악이 들어간
세로 영상(1080x1920 mp4)을 만들 수 있습니다.

```bash
python3 main.py video --niche "캠핑의자" --products-file products.json --dry-run
```

- 장면마다 상품 사진이 천천히 확대되는 모션(켄번즈 효과) + 고정 텍스트 오버레이
- 내레이션은 [edge-tts](https://github.com/rany2/edge-tts)(무료, API 키 불필요)로
  한국어 음성 합성. 목소리는 `src/narration.py`의 `DEFAULT_VOICE`에서 변경 가능
  (`ko-KR-SunHiNeural`=여성, `ko-KR-InJoonNeural`=남성 등).
- 배경음악은 기본적으로 저작권 문제 없는 합성 앰비언트 패드를 코드로 직접 생성합니다
  (`src/music.py`). 더 좋은 음질을 원하면 [Pixabay Music](https://pixabay.com/music/)
  같은 곳에서 받은 무료 음원을 `assets/music/bgm.mp3`로 저장해두면 그걸 자동으로
  우선 사용합니다.
- 영상 인코딩에는 ffmpeg가 필요한데, `moviepy`가 의존하는 `imageio-ffmpeg` 패키지가
  정적 바이너리를 자동으로 함께 설치하므로 **별도로 ffmpeg를 설치할 필요가 없습니다.**
- 인스타그램 릴스를 API로 자동 발행하면 **인스타그램 자체의 "트렌딩 오디오" 라이브러리는
  쓸 수 없습니다** (앱에서 사람이 직접 편집할 때만 선택 가능). 자동 생성된 영상은
  파일 자체에 들어있는 소리(내레이션+배경음악)만 재생됩니다.
- 생성 시간이 카드뉴스보다 오래 걸립니다 (내레이션 합성 + 영상 인코딩 때문에, 상품
  2~3개 기준 1~3분 정도).

`--dry-run` 없이 실행하면 `docs/video/<날짜>/reel.mp4`로 저장되고, 이어서
`python3 main.py publish`로 인스타그램 릴스로 자동 발행할 수 있습니다(Meta
토큰이 `.env`에 설정돼 있어야 함). 영상은 GitHub Pages에 먼저 올라가 있어야
Meta 서버가 `video_url`을 가져갈 수 있으므로, GitHub Actions 없이 로컬에서
`publish`를 실행할 때는 `docs/`를 먼저 커밋·푸시하고 Pages 배포가 끝난 뒤에
실행하세요.

## GitHub Actions로 자동화하기

1. 이 저장소를 GitHub에 push. GitHub Pages는 무료 플랜에서 비공개 저장소를 지원하지
   않으므로, 저장소를 공개(public)로 둬야 한다(코드에는 비밀키가 없으니 안전함 — 실제
   키는 전부 GitHub Secrets/로컬 `.env`에만 있음).
2. Settings → Secrets and variables → Actions 에 아래 시크릿 등록:
   `ANTHROPIC_API_KEY`, `COUPANG_ACCESS_KEY`, `COUPANG_SECRET_KEY`,
   `COUPANG_SUB_ID`, `IG_USER_ID`, `IG_ACCESS_TOKEN`, `GRAPH_API_VERSION`,
   `FB_PAGE_ID`, `FB_PAGE_ACCESS_TOKEN`, `PAGES_BASE_URL`(예:
   `https://<username>.github.io/<repo>` — GitHub이 `GITHUB_`로 시작하는 시크릿
   이름을 막아서 `GITHUB_PAGES_BASE_URL`이 아니라 `PAGES_BASE_URL`로 등록해야 함),
   `PEXELS_API_KEY`(선택).
3. Settings → Pages 에서 Source를 `main` 브랜치 `/docs` 폴더로 설정.
4. Settings → Actions → General → Workflow permissions을
   "Read and write permissions"으로 변경 (워크플로우가 결과를 커밋하기 위함).
5. 인스타그램 프로필 bio 링크를 Pages 주소(`https://<username>.github.io/<repo>`) 값으로
   1회 수동 설정.
6. `.github/workflows/daily-post.yml`의 cron 시간을 원하는 발행 시각으로 조정
   (기본값은 UTC 00:00 = KST 09:00).

Actions 탭에서 `Run workflow`로 수동 실행해 첫 테스트를 해볼 수 있습니다.

## 비용 추정 (월 $20 예산 기준)

- GitHub Actions: 하루 1회, 실행 약 2~5분 → 월 150분 내외, public 저장소는 무료,
  private이어도 무료 한도(2,000분) 내.
- GitHub Pages: 무료.
- Claude Haiku: 1회 실행당 입출력 합쳐 수천 토큰 → 하루 1회 기준 월 1~3천 원 수준.
- Pexels: 무료 티어(시간당 요청 제한 있음, 하루 1회 실행이면 충분).
- 쿠팡파트너스 Open API: 무료.
- Meta Graph API: 무료(요청량 많아지면 앱 레벨 Rate Limit 존재).

즉 정상 범위에서는 월 $20는 거의 소진되지 않고, 여유분으로 이미지 생성 API(DALL·E 등)를
나중에 추가하거나 Claude 모델을 Sonnet으로 격상하는 데 쓸 수 있습니다.

## 알아둘 위험 요소

- **계정 정지 리스크**: 인스타그램/쿠팡파트너스 모두 "전적으로 자동화된, 가치 없는
  반복 콘텐츠"에 제재를 가할 수 있습니다. 주기적으로 사람이 결과물을 검수하고,
  캡션/이미지 품질을 조정하는 것을 권장합니다.
- **토큰 무효화**: `scripts/get_meta_tokens.py`로 받은 페이지 토큰은 만료 기한이
  없지만, Facebook 비밀번호 변경이나 앱 권한 해제 시 무효화됩니다. 워크플로우가
  401/190 오류로 실패하면 토큰을 재발급하세요.
- **트렌드 데이터 신뢰성**: `pytrends`는 비공식 라이브러리라 Google 쪽 변경으로
  깨질 수 있습니다. 실패 시 후보 키워드 중 가장 오래 안 쓴 키워드로 자동 대체(fallback)
  하도록 만들어뒀지만, 더 견고한 신호가 필요하면 네이버 데이터랩(NAVER API HUB,
  NCP 계정+결제수단 필요)로 교체하는 것을 고려하세요.
