#!/usr/bin/env python3
"""API 키 없이 후처리 파이프라인을 검증하기 위한 더미 입력 생성.
AI가 만든 '가짜 픽셀아트'를 흉내냄: 1024px, 어긋난 픽셀 격자, 블러, 노이즈, 마젠타 배경.
  python3 tests/make_fixtures.py OUT_DIR
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(3)
INK = (40, 20, 30)


def potion(d):
    d.ellipse((12, 20, 44, 52), fill=(200, 30, 40), outline=INK)
    d.rectangle((23, 8, 33, 22), fill=(170, 190, 210), outline=INK)
    d.rectangle((24, 4, 32, 9), fill=(150, 100, 60))
    d.ellipse((18, 28, 26, 36), fill=(255, 140, 140))


def sword(d):
    d.polygon([(40, 6), (48, 8), (20, 40), (14, 36)], fill=(190, 200, 215), outline=(40, 40, 60))
    d.rectangle((8, 36, 22, 40), fill=(120, 80, 40))
    d.line((10, 46, 18, 38), fill=(90, 60, 30), width=4)


def coin(d):
    d.ellipse((10, 10, 46, 46), fill=(240, 190, 40), outline=(110, 70, 20))
    d.ellipse((18, 18, 38, 38), outline=(190, 130, 30), width=2)


def gem(d):
    d.polygon([(28, 8), (48, 24), (28, 50), (8, 24)], fill=(150, 60, 200), outline=(50, 20, 70))
    d.polygon([(28, 8), (36, 24), (20, 24)], fill=(210, 150, 255))


def apple(d):
    d.ellipse((12, 16, 46, 50), fill=(210, 40, 40), outline=INK)
    d.line((29, 16, 31, 6), fill=(90, 60, 30), width=3)
    d.ellipse((31, 6, 42, 13), fill=(70, 170, 60))
    d.ellipse((18, 22, 25, 30), fill=(255, 170, 160))


def key(d):
    d.ellipse((8, 10, 26, 28), outline=(150, 100, 40), width=5)
    d.rectangle((24, 16, 50, 21), fill=(190, 130, 50), outline=INK)
    d.rectangle((40, 21, 44, 30), fill=(190, 130, 50))
    d.rectangle((46, 21, 50, 27), fill=(190, 130, 50))


for i, (fn, name) in enumerate([(potion, "health_potion"), (sword, "iron_sword"), (coin, "gold_coin"),
                                (gem, "gem"), (apple, "apple"), (key, "bronze_key")], 1):
    s = Image.new("RGB", (56, 56), (255, 0, 255))
    fn(ImageDraw.Draw(s))
    im = Image.new("RGB", (1024, 1024), (255, 0, 255))
    im.paste(s.resize((1000, 1000), Image.NEAREST), (9, 15))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(2))).astype(float) + rng.normal(0, 6, (1024, 1024, 3))
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(OUT, f"{i:03d}_{name}.png"))
print("fixtures:", OUT)
