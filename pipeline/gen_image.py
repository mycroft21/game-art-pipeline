#!/usr/bin/env python3
"""GPT / Gemini 이미지 생성 스크립트 (표준 라이브러리만 사용).

톤 통일을 위한 옵션:
  --style FILE   모든 프롬프트 앞에 붙일 고정 스타일 문구 (예: style.txt)
  --ref IMG ...  기준 이미지 (gemini 전용) - 이 이미지의 화풍/색감을 따르게 함
  --seed N       시드 고정 (같은 조건이면 비슷한 결과)
  --batch FILE   프롬프트 목록 파일(한 줄에 하나, '이름 | 프롬프트' 형식 가능) -> 같은 설정으로 연속 생성

사용법:
  python3 gen_image.py gemini "a cat astronaut" -o out.png
  python3 gen_image.py gemini --batch prompts.txt --style style.txt --ref base.png --seed 42 -o outdir/
  python3 gen_image.py openai "a cat astronaut" --style style.txt -o out.png

필요한 환경변수:
  gemini -> GEMINI_API_KEY
  openai -> OPENAI_API_KEY
"""
import argparse, base64, json, mimetypes, os, re, sys, urllib.request, urllib.error

DEFAULT_MODELS = {"gemini": "gemini-2.5-flash-image", "openai": "gpt-image-1"}


def post(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()[:1000]}")


def gemini(prompt, a):
    key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY 환경변수가 없습니다.")
    parts = []
    for path in a.ref or []:
        with open(path, "rb") as f:
            parts.append({"inlineData": {"mimeType": mimetypes.guess_type(path)[0] or "image/png",
                                         "data": base64.b64encode(f.read()).decode()}})
    if a.ref:
        prompt = "Match the exact art style, color palette, lighting and tone of the reference image(s). " + prompt
    parts.append({"text": prompt})
    config = {"responseModalities": ["TEXT", "IMAGE"]}
    if a.seed is not None:
        config["seed"] = a.seed
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{a.model}:generateContent"
    res = post(url, {"x-goog-api-key": key}, {"contents": [{"parts": parts}], "generationConfig": config})
    for part in res.get("candidates", [{}])[0].get("content", {}).get("parts", []):
        if "inlineData" in part:
            return base64.b64decode(part["inlineData"]["data"])
        if "text" in part:
            print("모델 응답 텍스트:", part["text"])
    sys.exit(f"이미지가 응답에 없습니다: {json.dumps(res)[:800]}")


def openai(prompt, a):
    key = os.environ.get("OPENAI_API_KEY") or sys.exit("OPENAI_API_KEY 환경변수가 없습니다.")
    if a.ref:
        print("경고: openai 모드에서는 --ref를 아직 지원하지 않아 무시합니다.")
    res = post("https://api.openai.com/v1/images/generations", {"Authorization": f"Bearer {key}"},
               {"model": a.model, "prompt": prompt, "size": a.size, "n": 1})
    item = res["data"][0]
    if "b64_json" in item:
        return base64.b64decode(item["b64_json"])
    with urllib.request.urlopen(item["url"], timeout=60) as r:  # dall-e 계열은 URL로 반환
        return r.read()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("provider", choices=["gemini", "openai"])
    p.add_argument("prompt", nargs="?")
    p.add_argument("-o", "--out", help="단일: 파일 경로 / --batch: 폴더 경로")
    p.add_argument("-m", "--model")
    p.add_argument("--size", default="1024x1024", help="openai 전용")
    p.add_argument("--style", help="모든 프롬프트 앞에 붙일 스타일 문구 파일")
    p.add_argument("--ref", nargs="+", help="톤 기준 이미지 (gemini 전용)")
    p.add_argument("--seed", type=int)
    p.add_argument("--dry-run", action="store_true", help="API 호출 없이 생성할 목록만 출력")
    p.add_argument("--batch", help="프롬프트 목록 파일 (한 줄에 하나)")
    a = p.parse_args()
    a.model = a.model or DEFAULT_MODELS[a.provider]
    a.out = a.out or ("out" if a.batch else "out.png")

    style = open(a.style, encoding="utf-8").read().strip() if a.style else ""
    if a.batch:
        lines = [l.strip() for l in open(a.batch, encoding="utf-8") if l.strip() and not l.startswith("#")]
        os.makedirs(a.out, exist_ok=True)
        jobs = []
        for i, line in enumerate(lines, 1):  # "이름 | 프롬프트" 형식이면 이름을 파일명/프레임 키로 사용
            name, _, pr = line.partition("|") if "|" in line else ("", "", line)
            name = re.sub(r"[^a-z0-9_]+", "_", name.strip().lower()).strip("_")
            jobs.append((pr.strip(), os.path.join(a.out, f"{i:03d}_{name}.png" if name else f"{i:03d}.png")))
    elif a.prompt:
        jobs = [(a.prompt, a.out)]
    else:
        p.error("prompt 또는 --batch 중 하나가 필요합니다.")

    if a.dry_run:
        for prompt, out in jobs:
            print(f"{out}\t{prompt}")
        sys.exit(0)
    gen = {"gemini": gemini, "openai": openai}[a.provider]
    for prompt, out in jobs:
        full = f"{style}\n\nSubject: {prompt}" if style else prompt
        data = gen(full, a)
        with open(out, "wb") as f:
            f.write(data)
        print(f"저장 완료: {os.path.abspath(out)} ({len(data):,} bytes)")
