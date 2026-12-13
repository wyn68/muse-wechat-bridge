#!/usr/bin/env python3
"""短视频链接解析：本地 yt-dlp 优先，失败走 bugpk 公开解析接口兜底。

用法: python3 video_parse.py <分享链接或整段分享文本>
输出: JSON {ok, platform, title, desc, author, cover, video_url, images, duration, source, error}
注意: bugpk 为第三方接口，只应传入公开分享链接，不要传带登录态/私密内容的链接。
"""
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request

import os, shutil
YT_DLP = os.environ.get("BRIDGE_YT_DLP") or shutil.which("yt-dlp") or "yt-dlp"
# 第三方解析兜底默认关闭 (会把公开分享链接发给第三方); 主人明确同意后
# 设 BRIDGE_VIDEO_FALLBACK=1 开启。只传公开分享链接, 不传私密链接。
FALLBACK_ON = os.environ.get("BRIDGE_VIDEO_FALLBACK") == "1"
BUGPK = "https://api.bugpk.com/api/"

PLATFORM_RULES = [
    ("douyin", re.compile(r"(douyin\.com|iesdouyin\.com)"), "douyin"),
    ("xiaohongshu", re.compile(r"(xiaohongshu\.com|xhslink\.com)"), "xhsjx"),
    ("kuaishou", re.compile(r"(kuaishou\.com|gifshow\.com|chenzhongtech\.com)"), "ksjx"),
    ("bilibili", re.compile(r"(bilibili\.com|b23\.tv)"), "short_videos"),
]


def extract_url(text):
    m = re.search(r"https?://[^\s\"'<>，。；;]+", text or "")
    return m.group(0) if m else (text or "").strip()


def detect_platform(url):
    for name, pat, endpoint in PLATFORM_RULES:
        if pat.search(url):
            return name, endpoint
    return "unknown", "short_videos"


def try_yt_dlp(url):
    try:
        p = subprocess.run(
            [YT_DLP, "--dump-json", "--skip-download", "--no-warnings",
             "--socket-timeout", "20", url],
            capture_output=True, text=True, timeout=70,
        )
    except Exception as e:
        return None, f"yt-dlp 运行失败: {e}"
    if p.returncode != 0 or not p.stdout.strip():
        err = (p.stderr or "").strip().splitlines()
        return None, err[-1][:200] if err else "yt-dlp 无输出"
    try:
        d = json.loads(p.stdout)
    except Exception:
        return None, "yt-dlp 输出非 JSON"
    return {
        "title": d.get("title") or "",
        "desc": d.get("description") or "",
        "author": d.get("uploader") or d.get("channel") or "",
        "cover": d.get("thumbnail") or "",
        "video_url": d.get("url") or "",
        "images": [],
        "duration": d.get("duration"),
    }, None


def try_bugpk(url, endpoint):
    api = BUGPK + endpoint + "?url=" + urllib.parse.quote(url, safe="")
    req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            d = json.loads(r.read().decode("utf-8", "ignore"))
    except Exception as e:
        return None, f"解析接口请求失败: {e}"
    data = d.get("data")
    if d.get("code") not in (200, 0) or not isinstance(data, dict) or not data:
        return None, f"解析接口返回失败: code={d.get('code')} msg={d.get('msg')}"
    author = data.get("author")
    if isinstance(author, dict):
        author = author.get("name") or ""
    images = data.get("images") or []
    if isinstance(images, list):
        images = [i.get("url") if isinstance(i, dict) else i for i in images]
        images = [i for i in images if i]
    else:
        images = []
    return {
        "title": data.get("title") or "",
        "desc": data.get("desc") or data.get("description") or "",
        "author": author or "",
        "cover": data.get("cover") or data.get("pic") or "",
        "video_url": data.get("url") or data.get("video_url") or "",
        "images": images,
        "duration": data.get("duration"),
    }, None


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"ok": False, "error": "用法: video_parse.py <链接>"}, ensure_ascii=False))
        return 2
    url = extract_url(" ".join(sys.argv[1:]))
    platform, endpoint = detect_platform(url)
    errors = []

    result, err = try_yt_dlp(url)
    source = "yt-dlp"
    if not result and FALLBACK_ON:
        errors.append(err)
        result, err = try_bugpk(url, endpoint)
        source = "bugpk"
        if not result:
            errors.append(err)
    if not result or not (result.get("title") or result.get("desc") or result.get("video_url")):
        print(json.dumps({"ok": False, "platform": platform, "url": url,
                          "error": "；".join(e for e in errors if e) or "解析无内容"},
                         ensure_ascii=False))
        return 1
    out = {"ok": True, "platform": platform, "source": source, "url": url}
    out.update(result)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
