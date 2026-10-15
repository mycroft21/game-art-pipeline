#!/usr/bin/env python3
"""게임 리소스 후처리 도구 (엔진 무관). 필요: pip install pillow numpy

하위 명령:
  key    단색 배경(기본: 모서리 색 자동 감지, 권장 #FF00FF)을 투명하게 만들고, 여백 자르고, 정사각형 캔버스에 맞춤
  pixel  픽셀아트화: 지정 해상도로 축소 + 공용 팔레트로 색 수 제한 (모든 에셋이 같은 팔레트 사용)
  sheet  여러 이미지를 아틀라스 PNG + JSON(TexturePacker JSON Hash: Phaser/PixiJS 호환)
         + .frames.json({frames:{name:{x,y,w,h}}} 단순 좌표)으로 묶음

예시:
  python3 asset_post.py key   --in raw/   --out keyed/  --size 512
  python3 asset_post.py pixel --in keyed/ --out pixel/  --res 64 --colors 16 --preview 8
  python3 asset_post.py pixel --in keyed/ --out pixel/  --res 64 --palette palette.hex
  python3 asset_post.py sheet --in pixel/ --out sheet.png --cols 8
"""
import argparse, json, os, re
import numpy as np
from PIL import Image, ImageFilter

EXTS = (".png", ".jpg", ".jpeg", ".webp")


def files(d):
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(EXTS)]


def save(img, out_dir, src):
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + ".png")
    img.save(dst)
    print("저장:", os.path.abspath(dst))


def parse_hex(h):
    h = h.strip().lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def cmd_key(a):
    for path in files(a.src):
        rgb = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
        if a.bg:
            bg = np.array(parse_hex(a.bg), dtype=np.float64)
        else:  # 네 모서리 픽셀의 중앙값을 배경색으로 간주
            k = max(2, min(rgb.shape[:2]) // 50)
            corners = np.concatenate([rgb[:k, :k], rgb[:k, -k:], rgb[-k:, :k], rgb[-k:, -k:]]).reshape(-1, 3)
            bg = np.median(corners, 0)
        dist = np.linalg.norm(rgb - bg, axis=-1)
        alpha = np.clip((dist - a.tol) / a.soft, 0, 1)
        # 반투명 가장자리에서 배경색 번짐 제거 (un-premultiply)
        a3 = np.maximum(alpha[..., None], 1e-3)
        fg = np.clip((rgb - (1 - a3) * bg) / a3, 0, 255)
        if a.despill:  # 투명 영역에서 N px 이내 가장자리만: 배경색 성분을 빼서 테두리 번짐 제거
            near = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(a.despill * 2 + 1))
            band = (np.asarray(near) < 250)[..., None]
            # 배경색 방향 성분 = 배경색에서 가장 강한 채널들의 최솟값이 나머지 채널을 넘는 양
            strong = bg >= bg.max() * 0.5
            spill = np.clip(fg[..., strong].min(-1) - (fg[..., ~strong].max(-1) if (~strong).any() else 0), 0, None)
            fg = np.where(band, fg - spill[..., None] * strong, fg)
        img = Image.fromarray(np.dstack([fg, alpha * 255]).astype(np.uint8), "RGBA")
        bbox = img.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
        if bbox:
            img = img.crop(bbox)
        if a.size:  # 비율 유지하며 정사각 캔버스 중앙(하단 정렬 옵션)에 배치
            inner = int(a.size * (1 - 2 * a.pad))
            img.thumbnail((inner, inner), Image.LANCZOS)
            canvas = Image.new("RGBA", (a.size, a.size), (0, 0, 0, 0))
            y = a.size - int(a.size * a.pad) - img.height if a.bottom else (a.size - img.height) // 2
            canvas.paste(img, ((a.size - img.width) // 2, y), img)
            img = canvas
        save(img, a.out, path)


def build_palette(imgs, colors):
    # 모든 에셋의 불투명 픽셀을 모아 하나의 공용 팔레트를 만듦
    px = np.concatenate([np.asarray(i)[..., :3][np.asarray(i)[..., 3] >= 128] for i in imgs])
    strip = Image.fromarray(px.reshape(1, -1, 3).astype(np.uint8), "RGB")
    return strip.quantize(colors, method=Image.Quantize.MEDIANCUT).getpalette()[:colors * 3]


def cmd_pixel(a):
    paths = files(a.src)
    imgs = []
    for p in paths:
        img = Image.open(p).convert("RGBA")
        img.thumbnail((a.res, a.res), Image.BOX)
        imgs.append(img)
    if a.palette:
        pal = [c for line in open(a.palette) if line.strip() and not line.startswith(";") for c in parse_hex(line)]
    else:
        pal = build_palette(imgs, a.colors)
    pal_img = Image.new("P", (1, 1))
    pal_img.putpalette(pal + pal[:3] * (256 - len(pal) // 3))
    print(f"팔레트: {len(pal) // 3}색 -> " + " ".join("#%02X%02X%02X" % tuple(pal[i:i + 3]) for i in range(0, len(pal), 3)))
    for p, img in zip(paths, imgs):
        alpha = img.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
        q = img.convert("RGB").quantize(palette=pal_img, dither=Image.Dither.NONE).convert("RGBA")
        q.putalpha(alpha)
        if a.res_canvas:  # 모든 아이콘을 res x res 캔버스 중앙에 배치
            canvas = Image.new("RGBA", (a.res, a.res), (0, 0, 0, 0))
            canvas.paste(q, ((a.res - q.width) // 2, (a.res - q.height) // 2))
            q = canvas
        px = np.array(q)
        if a.clean:  # 상하좌우 이웃이 하나도 없는 외톨이 픽셀 제거
            op = px[..., 3] > 0
            pad = np.pad(op, 1)
            lonely = op & ~(pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:])
            px[lonely, 3] = 0
        if a.outline:  # 실루엣 바깥에 1px 외곽선을 같은 색으로 통일
            op = px[..., 3] > 0
            pad = np.pad(op, 1)
            ring = ~op & (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:])
            px[ring] = parse_hex(a.outline) + [255]
        q = Image.fromarray(px, "RGBA")
        if a.preview > 1:
            big = q.resize((q.width * a.preview, q.height * a.preview), Image.NEAREST)
            if a.preview_dir:
                save(big, a.preview_dir, p)
            else:
                q = big
        save(q, a.out, p)
    if not a.palette:
        hex_path = os.path.join(a.out, "palette.hex")
        with open(hex_path, "w") as f:
            f.write("\n".join("%02x%02x%02x" % tuple(pal[i:i + 3]) for i in range(0, len(pal), 3)) + "\n")
        print("팔레트 저장 (다음 배치에 --palette로 재사용):", os.path.abspath(hex_path))


def frame_name(path):
    # "001_health_potion.png" -> "health_potion", 이름이 없으면 "001"
    stem = os.path.splitext(os.path.basename(path))[0]
    return re.sub(r"^\d+_", "", stem)


def cmd_sheet(a):
    """TexturePacker 'JSON Hash' 형식의 아틀라스 출력.
    Phaser: this.load.atlas(key, 'x.png', 'x.json') / PixiJS: Assets.load('x.json') 로 바로 읽힘."""
    imgs = [(frame_name(p), Image.open(p).convert("RGBA")) for p in files(a.src)]
    if len({n for n, _ in imgs}) != len(imgs):
        raise SystemExit("프레임 이름이 중복됩니다. 입력 파일명을 확인하세요.")
    cw, ch = max(i.width for _, i in imgs), max(i.height for _, i in imgs)
    pad, cols = a.padding, min(a.cols, len(imgs))
    rows = -(-len(imgs) // a.cols)
    w, h = cols * (cw + pad) + pad, rows * (ch + pad) + pad
    sheet = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    frames = {}
    for n, (name, img) in enumerate(imgs):
        x, y = pad + (n % a.cols) * (cw + pad), pad + (n // a.cols) * (ch + pad)
        ox, oy = (cw - img.width) // 2, (ch - img.height) // 2
        sheet.paste(img, (x + ox, y + oy))
        frames[name] = {"frame": {"x": x, "y": y, "w": cw, "h": ch}, "rotated": False, "trimmed": False,
                        "spriteSourceSize": {"x": 0, "y": 0, "w": cw, "h": ch}, "sourceSize": {"w": cw, "h": ch}}
    sheet.save(a.out)
    meta = os.path.splitext(a.out)[0] + ".json"
    with open(meta, "w") as f:
        json.dump({"frames": frames, "meta": {"app": "game-art-pipeline", "version": "1.0",
                   "image": os.path.basename(a.out), "format": "RGBA8888",
                   "size": {"w": w, "h": h}, "scale": "1"}}, f, indent=2)
    # 단순 좌표 형식 (puzzle-a 규약): {"image", "frames": {name: {x, y, w, h}}}
    simple = os.path.splitext(a.out)[0] + ".frames.json"
    with open(simple, "w") as f:
        json.dump({"image": os.path.basename(a.out),
                   "frames": {n: fr["frame"] for n, fr in frames.items()}}, f, indent=2)
    print(f"저장: {os.path.abspath(a.out)} / {os.path.abspath(meta)} / {os.path.abspath(simple)} ({len(frames)} frames)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("key")
    k.add_argument("--in", dest="src", required=True)
    k.add_argument("--out", required=True)
    k.add_argument("--bg", help="배경색 hex (생략 시 자동 감지)")
    k.add_argument("--tol", type=float, default=40, help="이 거리 이하는 완전 투명")
    k.add_argument("--soft", type=float, default=40, help="가장자리 부드러움 폭")
    k.add_argument("--size", type=int, help="정사각 캔버스 크기(px)")
    k.add_argument("--pad", type=float, default=0.05, help="캔버스 여백 비율")
    k.add_argument("--despill", type=int, default=3, help="가장자리 배경색 번짐 제거 폭(px), 0=끔")
    k.add_argument("--bottom", action="store_true", help="캐릭터처럼 바닥에 정렬")
    x = sub.add_parser("pixel")
    x.add_argument("--in", dest="src", required=True)
    x.add_argument("--out", required=True)
    x.add_argument("--res", type=int, default=64, help="최종 픽셀 해상도 (긴 변)")
    x.add_argument("--colors", type=int, default=16, help="공용 팔레트 색 수")
    x.add_argument("--palette", help=".hex 팔레트 파일 (Lospec 형식, 한 줄에 하나)")
    x.add_argument("--preview", type=int, default=1, help="확대 배율 (nearest)")
    x.add_argument("--preview-dir", help="지정 시: --out엔 원본 해상도, 여기엔 확대본 저장")
    x.add_argument("--res-canvas", action="store_true", help="결과를 res x res 정사각 캔버스로 통일")
    x.add_argument("--outline", help="실루엣 바깥 1px 외곽선 색 hex (예: 181425)")
    x.add_argument("--clean", action="store_true", help="외톨이 픽셀 제거")
    s = sub.add_parser("sheet")
    s.add_argument("--in", dest="src", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--cols", type=int, default=8)
    s.add_argument("--padding", type=int, default=2, help="프레임 사이 여백(px) - 확대 시 옆 프레임 번짐 방지")
    a = p.parse_args()
    {"key": cmd_key, "pixel": cmd_pixel, "sheet": cmd_sheet}[a.cmd](a)
