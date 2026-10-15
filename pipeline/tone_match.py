#!/usr/bin/env python3
"""생성된 이미지들의 색감/톤을 기준 이미지에 맞추는 후처리 (엔진 무관).

Lab 색공간에서 각 채널의 평균/표준편차를 기준 이미지에 맞춥니다 (Reinhard color transfer).
--size를 주면 모든 결과를 같은 크기로 중앙 크롭합니다.

사용법:
  python3 tone_match.py --ref base.png --in outdir/ --out matched/ [--strength 0.8] [--size 1024x1024]
필요: pip install pillow numpy
"""
import argparse, os
import numpy as np
from PIL import Image, ImageOps

_M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
_WHITE = np.array([0.95047, 1.0, 1.08883])


def rgb_to_lab(rgb):
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ _M.T / _WHITE
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def lab_to_rgb(lab):
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * _WHITE
    c = xyz @ np.linalg.inv(_M).T
    c = np.where(c > 0.0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(c * 255, 0, 255).astype(np.uint8)


def load(path):
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)


def match(src, ref_stats, strength):
    lab = rgb_to_lab(src)
    mu, sd = lab.reshape(-1, 3).mean(0), lab.reshape(-1, 3).std(0) + 1e-6
    out = (lab - mu) / sd * ref_stats[1] + ref_stats[0]
    return lab_to_rgb(lab + (out - lab) * strength)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ref", required=True, help="톤 기준 이미지")
    p.add_argument("--in", dest="src", required=True, help="입력 폴더")
    p.add_argument("--out", required=True, help="출력 폴더")
    p.add_argument("--strength", type=float, default=0.8, help="0=원본, 1=완전히 맞춤")
    p.add_argument("--size", help="예: 1024x1024 (모두 같은 크기로 중앙 크롭)")
    a = p.parse_args()

    ref_lab = rgb_to_lab(load(a.ref)).reshape(-1, 3)
    ref_stats = (ref_lab.mean(0), ref_lab.std(0))
    os.makedirs(a.out, exist_ok=True)
    size = tuple(map(int, a.size.lower().split("x"))) if a.size else None
    for name in sorted(os.listdir(a.src)):
        if not name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            continue
        img = Image.fromarray(match(load(os.path.join(a.src, name)), ref_stats, a.strength))
        if size:
            img = ImageOps.fit(img, size, Image.LANCZOS)
        dst = os.path.join(a.out, os.path.splitext(name)[0] + ".png")
        img.save(dst)
        print("저장:", os.path.abspath(dst))
