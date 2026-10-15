# game-art-pipeline — Claude 작업 안내

게임용 64px 픽셀아트 아이콘을 AI로 생성하고 Phaser/PixiJS 아틀라스로 내보내는 레포. 사용자와는 한국어로 대화.

## 가장 중요한 원칙: 톤 통일
여러 배치에 걸쳐 아이콘이 같은 게임에 속한 것처럼 보여야 한다. 아래를 임의로 바꾸지 말 것 (바꾸려면 사용자에게 먼저 확인):
- `styles/pixel_icon.txt` (스타일 문구), `PALETTE`, `OUTLINE`, `SEED`, 기준 이미지 `REF`
- 새 아이템을 추가할 때도 기존 배치와 같은 REF/팔레트/외곽선으로 생성

## 작업 흐름
1. 기준 아이콘이 없으면: `prompts/base.txt`에 1줄 → `SEED=n ./make_icons.sh prompts/base.txt out/base` → 사용자에게 `out/base/preview_x8/` 보여주고 확정받기
2. 전체 생성: `REF=<확정된 raw 이미지> ./make_icons.sh prompts/items.txt out/icons`
3. 결과 확인: `out/icons/preview_x8/*.png`를 직접 열어보고 이상한 것(배경 잔여, 잘림, 다른 화풍)은 해당 줄만 재생성
4. 엔진용 결과물: `out/icons/items.png` + `items.json`(Phaser/PixiJS) + `items.frames.json`(puzzle-a 규약 `{frames:{name:{x,y,w,h}}}`). 프레임 키 = items.txt의 이름
   - puzzle-a는 결과물만 가져감. 결과물 형식을 바꾸면 README의 '결과물 규약'과 테스트도 같이 수정

생성 없이 목록만 확인: `python3 pipeline/gen_image.py gemini --batch prompts/items.txt --dry-run`

## 검증
- 코드 수정 후 반드시 `./tests/test_pipeline.sh` (API 키 불필요)
- 데모 확인: `cd demo && python3 -m http.server 8000` 후 `phaser.html` / `pixi.html`. 클라우드 환경에서 CDN이 막혀 있으면
  `npm i phaser@3.80.1 pixi.js@8.5.2`를 레포 밖 폴더에 받아 Playwright `page.route`로 CDN URL을 로컬 파일로 대체해 스크린샷 확인

## 환경
- 생성에는 `GEMINI_API_KEY` 필요. 없으면 사용자에게 환경 설정에 추가하도록 안내하고, 채팅에 키를 붙여넣게 하지 말 것.
- 네트워크: `generativelanguage.googleapis.com` 허용 필요 (OpenAI 사용 시 `api.openai.com`).
- `out/`은 gitignore 대상. 유지할 결과물은 사용자와 상의해 별도 폴더(예: `assets/`)에 커밋.

## 파일
- `pipeline/gen_image.py` 생성 · `pipeline/asset_post.py` key/pixel/sheet · `pipeline/tone_match.py` 일러스트 색감 맞추기
- `asset_post.py key`는 마젠타(#FF00FF) 배경 전제. 스타일 문구에서 마젠타 배경 지시를 빼지 말 것.
