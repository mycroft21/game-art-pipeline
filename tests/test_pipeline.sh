#!/usr/bin/env bash
# API 키 없이 후처리 파이프라인 전체를 검증: ./tests/test_pipeline.sh
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=out/test
rm -rf "$OUT"
python3 pipeline/gen_image.py gemini --batch prompts/items.txt --dry-run -o "$OUT/raw" | head -3
python3 tests/make_fixtures.py "$OUT/raw"
SKIP_GEN=1 ./make_icons.sh prompts/items.txt "$OUT" | grep -v "^저장:"
python3 - "$OUT" <<'PY'
import json, sys, glob
import numpy as np
from PIL import Image
out = sys.argv[1]
pal = {tuple(int(l[i:i+2], 16) for i in (0, 2, 4)) for l in open("palettes/endesga32.hex").read().split()}
for f in sorted(glob.glob(f"{out}/64/*.png")):
    a = np.asarray(Image.open(f))
    assert a.shape == (64, 64, 4), (f, a.shape)
    assert set(np.unique(a[..., 3])) <= {0, 255}, f"{f}: 반투명 픽셀 존재"
    cols = {tuple(c) for c in a[..., :3][a[..., 3] > 0]}
    assert cols <= pal, f"{f}: 팔레트 밖 색 {cols - pal}"
    rgb = a[..., :3][a[..., 3] > 0].astype(int)
    assert not ((rgb[:, 0] - rgb[:, 1] > 60) & (rgb[:, 2] - rgb[:, 1] > 60) & (rgb[:, 0] > 200)).any(), f"{f}: 마젠타 잔여"
atlas = json.load(open(f"{out}/items.json"))
sheet = Image.open(f"{out}/items.png")
assert (sheet.width, sheet.height) == (atlas["meta"]["size"]["w"], atlas["meta"]["size"]["h"])
names = sorted(atlas["frames"])
assert names == sorted(["health_potion", "iron_sword", "gold_coin", "gem", "apple", "bronze_key"]), names
for n, fr in atlas["frames"].items():
    r = fr["frame"]
    assert r["x"] + r["w"] <= sheet.width and r["y"] + r["h"] <= sheet.height, n
simple = json.load(open(f"{out}/items.frames.json"))
assert simple["image"] == "items.png"
assert {n: fr["frame"] for n, fr in atlas["frames"].items()} == simple["frames"], "frames.json 좌표 불일치"
assert all(set(v) == {"x", "y", "w", "h"} for v in simple["frames"].values())
print(f"OK: {len(names)}개 아이콘 검증 통과 -> {names}")
PY
