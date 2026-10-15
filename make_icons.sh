#!/usr/bin/env bash
# 64px 픽셀아트 아이템 아이콘 파이프라인: 생성 -> 배경 투명화 -> 64px 픽셀화 -> Phaser/PixiJS 아틀라스
#   ./make_icons.sh [프롬프트파일=prompts/items.txt] [출력폴더=out/icons]
# 환경변수: GEMINI_API_KEY(필수)  REF=기준아이콘.png  SEED=42  PALETTE=palettes/endesga32.hex  OUTLINE=181425
#          SKIP_GEN=1  -> 생성 건너뛰고 $OUT/raw 에 있는 이미지로 후처리만 실행
set -euo pipefail
cd "$(dirname "$0")"
PROMPTS=${1:-prompts/items.txt}; OUT=${2:-out/icons}
SEED=${SEED:-42}; PALETTE=${PALETTE:-palettes/endesga32.hex}; OUTLINE=${OUTLINE:-181425}

if [[ -z "${SKIP_GEN:-}" ]]; then
  python3 pipeline/gen_image.py gemini --batch "$PROMPTS" --style styles/pixel_icon.txt --seed "$SEED" ${REF:+--ref "$REF"} -o "$OUT/raw"
fi
python3 pipeline/asset_post.py key   --in "$OUT/raw"   --out "$OUT/keyed" --size 1024 --pad 0.06
python3 pipeline/asset_post.py pixel --in "$OUT/keyed" --out "$OUT/64" --res 64 --res-canvas --palette "$PALETTE" \
        --outline "$OUTLINE" --clean --preview 8 --preview-dir "$OUT/preview_x8"
python3 pipeline/asset_post.py sheet --in "$OUT/64" --out "$OUT/items.png" --cols 8
echo "완료: $OUT/64 (64px 개별), $OUT/preview_x8 (확인용 8배), $OUT/items.png + items.json (Phaser/PixiJS) + items.frames.json (단순 좌표)"
