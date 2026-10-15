# game-art-pipeline

AI 이미지 생성(Gemini / GPT)으로 **톤이 통일된 64px 픽셀아트 게임 아이콘**을 뽑고,
**Phaser / PixiJS**에서 바로 읽는 아틀라스로 내보내는 파이프라인입니다.

```
prompts/items.txt ──▶ 생성(Gemini) ──▶ 배경 투명화 ──▶ 64px 픽셀화(공용 팔레트·외곽선) ──▶ items.png + items.json
                      styles/ + 기준 이미지 + 시드                palettes/                     (TexturePacker JSON Hash)
```

## 준비

```bash
pip install -r requirements.txt          # pillow, numpy
export GEMINI_API_KEY=...                # 생성 단계에만 필요 (후처리·테스트는 키 없이 동작)
```

Claude Code 클라우드 세션에서 쓸 때는 환경 설정에서
① `GEMINI_API_KEY`를 환경변수/시크릿으로 넣고 ② 네트워크에서 `generativelanguage.googleapis.com`이 허용돼 있어야 합니다.

## 사용법

```bash
# 1) 기준 아이콘 1장: 마음에 들 때까지 SEED만 바꿔 재실행
echo "health_potion | red health potion in a round glass flask" > prompts/base.txt
SEED=42 ./make_icons.sh prompts/base.txt out/base

# 2) 기준 아이콘의 화풍을 따라 전체 생성
REF=out/base/raw/001_health_potion.png ./make_icons.sh prompts/items.txt out/icons
```

결과물 (`out/icons/`)

| 경로 | 내용 |
|---|---|
| `64/` | 게임용 64×64 PNG (투명 배경, 팔레트 색만 사용) |
| `preview_x8/` | 확인용 8배 확대본 |
| `items.png` + `items.json` | Phaser/PixiJS 아틀라스 (TexturePacker JSON Hash) |
| `items.frames.json` | 단순 좌표 `{image, frames:{name:{x,y,w,h}}}` (puzzle-a 규약) |

### 프롬프트 파일 형식 (`prompts/items.txt`)

```
health_potion | red health potion in a round glass flask with a cork
iron_sword    | iron short sword
```

`|` 왼쪽 이름이 파일명과 **아틀라스 프레임 키**가 됩니다 (영문 소문자/숫자/_).

### 옵션 (환경변수)

| 변수 | 기본값 | 설명 |
|---|---|---|
| `REF` | 없음 | 톤 기준 이미지 (Gemini에 함께 전달) |
| `SEED` | `42` | 시드 |
| `PALETTE` | `palettes/endesga32.hex` | 공용 팔레트 ([Lospec](https://lospec.com/palette-list) `.hex` 형식) |
| `OUTLINE` | `181425` | 실루엣 바깥 1px 외곽선 색 |
| `SKIP_GEN` | 없음 | `1`이면 생성 건너뛰고 `$OUT/raw`로 후처리만 |

## 결과물 규약 (puzzle-a 등 소비 측)

생성 도구는 이 저장소에만 두고, 게임 쪽은 **결과물만** 가져갑니다.

- 시트 PNG 1장 + 좌표 JSON
- 64×64 픽셀아트, 투명 배경(알파 0/255만), 공용 팔레트 고정(`palettes/`), 실루엣 바깥 1px 외곽선
- 좌표 JSON은 두 가지를 함께 출력 (좌표값 동일, 테스트로 일치 검증):
  - `items.frames.json` — `{"image": "items.png", "frames": {"health_potion": {"x":2,"y":2,"w":64,"h":64}, ...}}`
  - `items.json` — 같은 좌표를 TexturePacker JSON Hash로 (`frames.<name>.frame`)
- 프레임 사이 2px 여백 (확대 시 옆 프레임 번짐 방지). 프레임 키 = `prompts/*.txt`의 이름

## 게임 엔진에서 쓰기

`items.png` + `items.json`은 TexturePacker **JSON Hash** 형식입니다.

**Phaser 3**
```js
new Phaser.Game({ pixelArt: true, /* ... */ });                 // nearest 필터
this.load.atlas("items", "items.png", "items.json");             // preload
this.add.image(x, y, "items", "health_potion").setScale(2);      // create
```

**PixiJS 8**
```js
PIXI.TextureSource.defaultOptions.scaleMode = "nearest";
const sheet = await PIXI.Assets.load("items.json");
const sprite = new PIXI.Sprite(sheet.textures["health_potion"]);
```

데모 (**완성**, Playwright로 두 엔진 모두 로드·렌더 확인): `demo/phaser.html`, `demo/pixi.html` — 인벤토리 그리드 + 마우스 오버 시 이름 표시

```bash
cd demo && python3 -m http.server 8000
# http://localhost:8000/phaser.html
# 다른 아틀라스 보기: http://localhost:8000/phaser.html?atlas=../out/icons/items  (서버를 레포 루트에서 띄운 경우)
```

> `demo/assets/`의 아이콘은 테스트용 **더미 도형**입니다 (AI 생성 결과 아님).

## 구성

```
pipeline/gen_image.py    생성 (gemini/openai, --style --ref --seed --batch --dry-run)
pipeline/asset_post.py   후처리: key(배경 투명화) / pixel(픽셀화·팔레트·외곽선) / sheet(아틀라스)
pipeline/tone_match.py   일반 일러스트·배경용 색감 맞추기 (Lab 색 전이)
styles/                  스타일 프리셋 (pixel_icon.txt = 64px 아이콘용)
palettes/                endesga32.hex(기본), pico8.hex
prompts/items.txt        RPG 아이템 16종 예시
tests/test_pipeline.sh   API 키 없이 후처리 전체 검증
demo/                    Phaser / PixiJS 데모
```

## 테스트

```bash
./tests/test_pipeline.sh
```
더미 입력(AI 출력처럼 격자 어긋남·블러·노이즈·마젠타 배경)으로 후처리를 돌리고,
64×64 / 알파 0·255 / 팔레트 외 색 없음 / 마젠타 잔여 없음 / 아틀라스 JSON 정합성 / frames.json 좌표 일치를 확인합니다.
> 실제 Gemini 생성 결과로는 아직 검증되지 않았습니다 (키가 있는 환경에서 첫 실행 후 확인 필요).

## 알려진 한계

- **팔레트 고정 = 팔레트에 없는 색은 근사색으로 바뀜.** 예: ENDESGA 32엔 진한 보라가 없어 보라 보석이 분홍으로 감. 게임에 맞는 팔레트를 먼저 정하세요.
- 노란색 계열 경계에서 마젠타 배경을 뺄 때 붉은 점이 몇 개 남을 수 있음 (외곽선이 있는 스타일이면 대부분 가려짐).
- AI가 그린 "픽셀"의 격자가 64px 격자와 안 맞으면 일부 면에 점무늬(두 색이 섞임)가 생길 수 있음.
- 같은 캐릭터의 애니메이션 프레임은 AI로 일관되게 뽑기 어려움 → 아이템·타일·초상화 등 단일 컷 위주로 사용 권장.
- 무료/유료 및 상업적 이용 조건은 생성 엔진 약관을 확인하세요.
