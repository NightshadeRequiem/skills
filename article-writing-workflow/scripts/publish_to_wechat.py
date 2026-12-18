#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
publish_to_wechat.py — 把 Markdown 文章推进微信公众号草稿箱

依赖:  pip install requests          （可选: Pillow —— 自动生成纯色封面时用）

用法:
    python publish_to_wechat.py --article 文章.md
    python publish_to_wechat.py --article 文章.md --cover 封面.jpg --author 笔名
    python publish_to_wechat.py --article 文章.md --dry-run        # 只生成 HTML，不发请求
    python publish_to_wechat.py --article 文章.md --publish        # 存完草稿后提交发表

配置优先级: 命令行 > 环境变量 > 同目录 wechat_config.json
    WECHAT_APP_ID / WECHAT_APP_SECRET

行为约定（重要）:
  * 默认只写草稿箱，绝不群发。只有显式 --publish 才调用 freepublish/submit。
  * freepublish ≠ 群发：不给粉丝推通知，且 2026-04-21 起发布内容不进公众号主页（官方预期行为）。
  * token 走 stable_token 普通模式，force_refresh 恒为 False，不会挤掉别处正在用的 token。
"""

import argparse
import base64
import html
import json
import os
import re
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("[x] 缺少依赖 requests，先执行: pip install requests")

API = "https://api.weixin.qq.com"
SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = SCRIPT_DIR / "wechat_config.json"
TOKEN_CACHE = SCRIPT_DIR / ".wechat_token.json"

# 公众号正文的稳妥排版参数（内联样式，编辑器不会过滤）
ST = {
    "wrap": "font-size:16px;line-height:1.75;color:#3f3f3f;letter-spacing:0.5px;word-break:break-word;",
    "p": "margin:0 0 20px;font-size:16px;line-height:1.75;color:#3f3f3f;letter-spacing:0.5px;text-align:justify;",
    "h1": "margin:32px 0 20px;font-size:21px;line-height:1.4;font-weight:bold;color:#1a1a1a;",
    "h2": "margin:30px 0 16px;padding-left:12px;border-left:4px solid #c9a227;font-size:18px;line-height:1.4;font-weight:bold;color:#1a1a1a;",
    "h3": "margin:24px 0 12px;font-size:16px;line-height:1.4;font-weight:bold;color:#1a1a1a;",
    "quote": "margin:0 0 20px;padding:14px 18px;background:#f7f7f7;border-left:3px solid #d9d9d9;font-size:15px;line-height:1.75;color:#6b6b6b;",
    "ul": "margin:0 0 20px;padding-left:24px;",
    "li": "margin:0 0 8px;font-size:16px;line-height:1.75;color:#3f3f3f;",
    "code_inline": "padding:2px 6px;margin:0 2px;border-radius:3px;background:#f2f2f2;font-size:14px;color:#c7254e;font-family:Consolas,Menlo,monospace;",
    "pre": "margin:0 0 20px;padding:16px;overflow-x:auto;background:#f6f8fa;border-radius:6px;font-size:13px;line-height:1.6;color:#2f2f2f;",
    "a": "color:#576b95;text-decoration:none;border-bottom:1px solid #576b95;",
    "strong": "font-weight:bold;color:#1a1a1a;",
    "em": "font-style:italic;",
    "img": "max-width:100%;height:auto;display:block;margin:0 auto 20px;",
    "hr": "margin:28px 0;border:none;border-top:1px solid #e5e5e5;",
    "table": "width:100%;margin:0 0 20px;border-collapse:collapse;font-size:14px;",
    "th": "padding:8px 10px;border:1px solid #e0e0e0;background:#fafafa;font-weight:bold;text-align:left;",
    "td": "padding:8px 10px;border:1px solid #e0e0e0;",
}

ERROR_HINTS = {
    40164: "当前机器公网 IP 不在公众号后台的 IP 白名单里。把下面的 IP 填进「设置与开发 → 基本配置 → IP白名单 → 修改」。家用宽带是动态 IP，过几天可能又变。",
    40001: "access_token 无效或不是最新。常见原因：AppSecret 填错，或别的脚本用了 force_refresh=true 把 token 顶掉。",
    40125: "AppSecret 无效。回「基本配置」核对；确认错了就重置一次（重置后旧的立即失效）。",
    40013: "AppID 不合法，检查大小写与有无多余字符。",
    48001: "该接口无权限。未认证公众号拿不到发布/群发权限，草稿箱以外的能力会被拦。",
    45009: "接口调用超日限额，改天再推。",
    45110: "author 字段超长（上限 16 字），脚本已自动截断；若仍报错请手动缩短笔名。",
    40007: "media_id 无效，封面图必须先作为永久素材上传成功。",
    40137: "封面图格式不支持，换 jpg / png。",
    53404: "账号受限（电商相关），需在公众号后台排查。",
}


class WeChatError(RuntimeError):
    def __init__(self, payload, where=""):
        self.payload = payload if isinstance(payload, dict) else {"raw": str(payload)}
        self.code = self.payload.get("errcode", -999)
        self.msg = self.payload.get("errmsg", "")
        self.where = where
        super().__init__(self._render())

    def _render(self):
        lines = [f"[x] {self.where}失败: errcode={self.code} errmsg={self.msg}"]
        hint = ERROR_HINTS.get(self.code)
        if hint:
            lines.append(f"    → {hint}")
        if self.code == 40164:
            ip = re.search(r"(\d{1,3}(?:\.\d{1,3}){3})", self.msg)
            if ip:
                lines.append(f"    → 要填的白名单 IP: {ip.group(1)}")
        lines.append(f"    原始返回: {json.dumps(self.payload, ensure_ascii=False)}")
        return "\n".join(lines)


# ---------------------------------------------------------------- 凭据 / token

def load_credentials(args):
    app_id = args.app_id or os.environ.get("WECHAT_APP_ID")
    app_secret = args.app_secret or os.environ.get("WECHAT_APP_SECRET")
    if (not app_id or not app_secret) and CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            app_id = app_id or cfg.get("app_id")
            app_secret = app_secret or cfg.get("app_secret")
        except json.JSONDecodeError as exc:
            sys.exit(f"[x] {CONFIG_PATH.name} 不是合法 JSON: {exc}")
    if not app_id or not app_secret:
        sys.exit(
            "[x] 缺少 AppID / AppSecret。三种给法任选其一：\n"
            f"    1) 在 {CONFIG_PATH} 里填 {{\"app_id\": \"...\", \"app_secret\": \"...\"}}\n"
            "    2) 环境变量 WECHAT_APP_ID / WECHAT_APP_SECRET\n"
            "    3) 命令行 --app-id / --app-secret\n"
            "    取值位置：mp.weixin.qq.com → 设置与开发 → 基本配置"
        )
    if app_id.strip() != app_id or app_secret.strip() != app_secret:
        sys.exit("[x] AppID / AppSecret 首尾有空白字符，检查是否复制多了换行。")
    return app_id, app_secret


def get_access_token(app_id, app_secret, use_cache=True):
    """stable_token 普通模式。force_refresh 恒为 False —— 置 True 会让别处持有的 token 立即失效。"""
    if use_cache and TOKEN_CACHE.exists():
        try:
            cache = json.loads(TOKEN_CACHE.read_text(encoding="utf-8"))
            if cache.get("app_id") == app_id and cache.get("expire_at", 0) > time.time() + 300:
                return cache["access_token"]
        except (json.JSONDecodeError, KeyError):
            pass

    try:
        resp = requests.post(
            f"{API}/cgi-bin/stable_token",
            json={
                "grant_type": "client_credential",
                "appid": app_id,
                "secret": app_secret,
                "force_refresh": False,
            },
            timeout=15,
        )
        data = resp.json()
    except requests.RequestException as exc:
        sys.exit(f"[x] 请求 stable_token 失败（网络问题）: {exc}")

    if "access_token" not in data:
        raise WeChatError(data, "获取 access_token ")

    try:
        TOKEN_CACHE.write_text(
            json.dumps(
                {
                    "app_id": app_id,
                    "access_token": data["access_token"],
                    "expire_at": time.time() + int(data.get("expires_in", 7200)),
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except OSError:
        pass  # 缓存写不了不影响主流程
    return data["access_token"]


# ---------------------------------------------------------------- HTML 转换

def _split_row(row):
    """把 | a | b | 切成 ['a', 'b']，忽略首尾空单元格。"""
    return [c.strip() for c in row.strip().strip("|").split("|")]


def _inline(text):
    """行内标记 → 内联样式 HTML。先转义，再按 code → link → strong → em 的顺序处理。"""
    text = html.escape(text, quote=False)
    codes = []

    def _stash_code(m):
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", _stash_code, text)
    text = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda m: f'<a href="{m.group(2)}" style="{ST["a"]}">{m.group(1)}</a>',
        text,
    )
    text = re.sub(r"\*\*([^*]+)\*\*", lambda m: f'<strong style="{ST["strong"]}">{m.group(1)}</strong>', text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", lambda m: f'<em style="{ST["em"]}">{m.group(1)}</em>', text)
    for i, code in enumerate(codes):
        text = text.replace(f"\x00{i}\x00", f'<code style="{ST["code_inline"]}">{code}</code>')
    return text


def markdown_to_wechat_html(md, img_map=None):
    """极简但够用的 Markdown → 公众号 HTML。只处理长文常用语法，不做表格外的花活。"""
    img_map = img_map or {}
    lines = md.replace("\r\n", "\n").split("\n")
    out, i, n = [], 0, len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # 代码块
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            code = html.escape("\n".join(buf))
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f'<pre style="{ST["pre"]}"><code{cls}>{code}</code></pre>')
            continue

        # 分隔线
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            out.append(f'<hr style="{ST["hr"]}"/>')
            i += 1
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            level = min(len(m.group(1)), 3)
            out.append(f'<h{level} style="{ST[f"h{level}"]}">{_inline(m.group(2))}</h{level}>')
            i += 1
            continue

        # 引用块（连续 > 行合并）
        if stripped.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            body = "<br/>".join(_inline(x) for x in buf if x)
            out.append(f'<blockquote style="{ST["quote"]}">{body}</blockquote>')
            continue

        # 有序列表
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            lis = "".join(f'<li style="{ST["li"]}">{_inline(x)}</li>' for x in items)
            out.append(f'<ol style="{ST["ul"]}">{lis}</ol>')
            continue

        # 无序列表
        if re.match(r"^[-*+]\s+", stripped):
            items = []
            while i < n and re.match(r"^[-*+]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*+]\s+", "", lines[i].strip()))
                i += 1
            lis = "".join(f'<li style="{ST["li"]}">{_inline(x)}</li>' for x in items)
            out.append(f'<ul style="{ST["ul"]}">{lis}</ul>')
            continue

        # 表格（GFM 管道语法：表头行 + 分隔行 + 数据行）
        if (
            stripped.startswith("|")
            and stripped.endswith("|")
            and i + 1 < n
            and re.fullmatch(r"\|[\s:\-|]+\|", lines[i + 1].strip())
        ):
            headers = _split_row(stripped)
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(_split_row(lines[i].strip()))
                i += 1
            head_html = "".join(f'<th style="{ST["th"]}">{_inline(c)}</th>' for c in headers)
            body_html = "".join(
                "<tr>" + "".join(f'<td style="{ST["td"]}">{_inline(c)}</td>' for c in row) + "</tr>"
                for row in rows
            )
            out.append(
                f'<table style="{ST["table"]}"><thead><tr>{head_html}</tr></thead>'
                f"<tbody>{body_html}</tbody></table>"
            )
            continue

        # 独占一行的图片
        m = re.fullmatch(r"!\[([^\]]*)\]\(([^)\s]+)\)", stripped)
        if m:
            src = img_map.get(m.group(2), m.group(2))
            out.append(f'<img src="{src}" alt="{m.group(1)}" style="{ST["img"]}"/>')
            i += 1
            continue

        # 空行
        if not stripped:
            i += 1
            continue

        # 段落（吃到空行为止）
        buf = []
        while i < n and lines[i].strip() and not re.match(
            r"^(#{1,6}\s|>|```|\d+\.\s|[-*+]\s|!\[)", lines[i].strip()
        ) and not re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        if buf:
            body = "<br/>".join(_inline(x) for x in buf)
            out.append(f'<p style="{ST["p"]}">{body}</p>')
        else:
            i += 1  # 保险丝，避免死循环

    return f'<section style="{ST["wrap"]}">{"".join(out)}</section>'


# ---------------------------------------------------------------- 前后处理

def parse_front_matter(raw):
    """识别开头 --- ... --- 的 YAML 轻量头，只取本流程用得上的几个键。"""
    meta, body = {}, raw
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            for line in parts[1].strip().split("\n"):
                if ":" in line:
                    key, val = line.split(":", 1)
                    meta[key.strip().lower()] = val.strip().strip("\"'")
            body = parts[2].lstrip("\n")
    return meta, body


def collect_local_images(md, base_dir):
    """返回 [(markdown 里的原始引用, 绝对路径)]，按出现顺序去重。"""
    items, seen = [], set()
    for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]+)", md):
        ref = m.group(1)
        if re.match(r"^(https?:)?//", ref) or ref.startswith("data:"):
            continue
        p = (base_dir / ref).resolve()
        if p.is_file() and str(p) not in seen:
            seen.add(str(p))
            items.append((ref, p))
    return items


def upload_inline_image(token, path):
    """正文图片走 media/uploadimg，换成微信图床 URL（不占永久素材额度）。"""
    if path.stat().st_size > 1024 * 1024:
        print(f"    ! {path.name} 超过 1MB，微信可能拒收，建议先压缩")
    with path.open("rb") as fh:
        resp = requests.post(
            f"{API}/cgi-bin/media/uploadimg",
            params={"access_token": token},
            files={"media": (path.name, fh, mimetypes_guess(path))},
            timeout=60,
        )
    data = resp.json()
    if "url" not in data:
        raise WeChatError(data, f"上传正文图片 {path.name} ")
    return data["url"]


def mimetypes_guess(path):
    return {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".gif": "image/gif", ".bmp": "image/bmp"}.get(path.suffix.lower(), "image/jpeg")


def upload_cover(token, path):
    """封面走 material/add_material（永久图片素材），拿 thumb_media_id。"""
    if path.stat().st_size > 10 * 1024 * 1024:
        sys.exit(f"[x] 封面 {path.name} 超过 10MB，微信拒收。压到 1MB 以内、长边 900px 左右。")
    with path.open("rb") as fh:
        resp = requests.post(
            f"{API}/cgi-bin/material/add_material",
            params={"access_token": token, "type": "image"},
            files={"media": (path.name, fh, mimetypes_guess(path))},
            timeout=60,
        )
    data = resp.json()
    if "media_id" not in data:
        raise WeChatError(data, "上传封面 ")
    return data["media_id"]


FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyhbd.ttc",       # 微软雅黑 Bold
    "C:/Windows/Fonts/msyh.ttc",         # 微软雅黑
    "C:/Windows/Fonts/simhei.ttf",       # 黑体
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]


def _load_cjk_font(size):
    """找得到中文字体就用，找不到返回 None（宁可不出字，也不要吐一屏方块）。"""
    from PIL import ImageFont

    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return None


def make_placeholder_cover(title, out_path):
    """没有可用封面时生成一张深色占位图，避免整个流程卡住。"""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        sys.exit(
            "[x] 找不到封面图，且未安装 Pillow，无法自动生成占位图。\n"
            "    两条路任选：① pip install Pillow  ② 用 --cover 指定一张本地 jpg/png"
        )
    gold = (201, 162, 39)
    img = Image.new("RGB", (900, 383), (34, 34, 34))
    d = ImageDraw.Draw(img)
    font = _load_cjk_font(46)
    if font:
        lines = [title[i:i + 14] for i in range(0, min(len(title), 28), 14)][:2]
        y = 148
        for line in lines:
            d.text((60, y), line, font=font, fill=(245, 245, 245))
            y += 62
        d.rectangle([60, y + 12, 60 + 180, y + 18], fill=gold)
    else:
        d.rectangle([60, 190, 60 + 180, 190 + 6], fill=gold)
    img.save(out_path, "JPEG", quality=88)
    return out_path


def add_draft(token, article):
    resp = requests.post(
        f"{API}/cgi-bin/draft/add",
        params={"access_token": token},
        data=json.dumps({"articles": [article]}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        timeout=30,
    )
    data = resp.json()
    if "media_id" not in data:
        raise WeChatError(data, "创建草稿 ")
    return data["media_id"]


def submit_publish(token, media_id):
    resp = requests.post(
        f"{API}/cgi-bin/freepublish/submit",
        params={"access_token": token},
        data=json.dumps({"media_id": media_id}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        timeout=30,
    )
    data = resp.json()
    if data.get("errcode"):
        raise WeChatError(data, "提交发表 ")
    return data.get("publish_id")


def poll_publish(token, publish_id, attempts=6, interval=5):
    for i in range(attempts):
        resp = requests.post(
            f"{API}/cgi-bin/freepublish/get",
            params={"access_token": token},
            data=json.dumps({"publish_id": publish_id}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        data = resp.json()
        status = data.get("publish_status")
        # 0 成功 / 1 发布中 / 2 原创失败 / 3 常规失败 / 4 平台审核不通过 / 5 成功后用户删除 / 6 系统失败
        if status == 0:
            print(f"    ✓ 发表完成，已进入「发表记录」")
            return True
        if status in (1, None):
            print(f"    · 发布中（{i + 1}/{attempts}），{interval}s 后重查")
            time.sleep(interval)
            continue
        raise WeChatError(data, "发表状态查询 ")
    print("    ! 未在预期时间内拿到终态，去后台「发表记录」确认")
    return False


def to_data_uri(path):
    """把本地图内联成 data URI，供 dry-run 产物自包含。"""
    data = path.read_bytes()
    if len(data) > 4 * 1024 * 1024:
        print(f"    ! {path.name} 超过 4MB，内联后 HTML 会很大，建议先压到 1MB 以内")
    return f"data:{mimetypes_guess(path)};base64,{base64.b64encode(data).decode()}"


def local_image_to_placeholder(md, base_dir):
    """md 导入读不到本地图，把本地图片引用换成显眼占位提示；公网图原样保留。"""
    def _repl(m):
        alt, ref = m.group(1).strip(), m.group(2)
        if re.match(r"^(https?:)?//", ref) or ref.startswith("data:"):
            return m.group(0)
        label = alt or os.path.basename(ref)
        return f"【图片：{label} —— 导入后在此处手动插入】"

    return re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", _repl, md)


def strip_duplicate_h1(body, title):
    """正文首个 H1 与草稿标题相同时删掉，避免标题重复出现。"""
    m = re.match(r"^\s*#\s+(.+?)\s*$", body, re.M)
    if m and re.sub(r"\s+", "", m.group(1)) == re.sub(r"\s+", "", title):
        return (body[: m.start()] + body[m.end():]).lstrip("\n")
    return body


def make_digest(md, limit=100):
    """从正文抽摘要：去掉小标题行、图片、代码块、HTML 标签，压成纯文本。"""
    text = re.sub(r"```.*?```", "", md, flags=re.S)
    text = re.sub(r"^#{1,6}\s+.*$", "", text, flags=re.M)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    # 行内代码先拆掉反引号并清掉其中的标签字符，再走整体去标签
    text = re.sub(r"`([^`]+)`", lambda m: re.sub(r"<[^>]+>", "", m.group(1)), text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", text, flags=re.M)
    text = text.replace("*", "")
    text = re.sub(r"[>#|]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:limit]


# ---------------------------------------------------------------- 主流程

def main():
    ap = argparse.ArgumentParser(description="把 Markdown 文章推进微信公众号草稿箱（默认只存草稿）")
    ap.add_argument("--article", required=True, help="文章 md 路径")
    ap.add_argument("--cover", help="本地封面图 jpg/png")
    ap.add_argument("--author", help="作者署名（≤16 字，脚本自动截断）")
    ap.add_argument("--digest", help="摘要（≤120 字，默认取正文前 100 字）")
    ap.add_argument("--source-url", dest="source_url", help="原文链接")
    ap.add_argument("--footer", help="结尾附加的 HTML 片段（署名区/引导关注）")
    ap.add_argument("--app-id", dest="app_id", help="覆盖 AppID")
    ap.add_argument("--app-secret", dest="app_secret", help="覆盖 AppSecret")
    ap.add_argument("--publish", action="store_true", help="草稿建好后立即提交发表（不给粉丝发通知）")
    ap.add_argument("--wait", action="store_true", help="配合 --publish，轮询发表结果")
    ap.add_argument("--dry-run", action="store_true", help="只生成 HTML 存本地，不调用任何微信接口")
    ap.add_argument(
        "--emit-md",
        dest="emit_md",
        action="store_true",
        help="导出一份去掉 YAML 头、可直接粘/导入公众号后台的 .md",
    )
    args = ap.parse_args()

    md_path = Path(args.article).expanduser().resolve()
    if not md_path.is_file():
        sys.exit(f"[x] 找不到文章: {md_path}")
    raw = md_path.read_text(encoding="utf-8")
    meta, body = parse_front_matter(raw)
    base_dir = md_path.parent

    # ---- 标题：--title 无此参数，按 front matter → 首个 # 标题 → 文件名 兜底
    title = meta.get("title") or ""
    if not title:
        m = re.search(r"^#\s+(.*)$", body, re.M)
        title = m.group(1).strip() if m else md_path.stem
    raw_title = title.strip()
    title = raw_title[:32]
    if len(raw_title) > 32:
        print(f"    ! 标题超 32 字上限，已截断为: {title}")

    # 正文首行 H1 若与标题撞车，去掉它，免得草稿里标题出现两遍
    body = strip_duplicate_h1(body, raw_title)

    author = (args.author or meta.get("author") or "")[:16]
    digest = args.digest or meta.get("digest") or ""
    if not digest:
        digest = make_digest(body)

    # ---- emit-md：给公众号后台「导入文档 / 粘贴转换」用的干净稿
    if args.emit_md:
        n_local = len(collect_local_images(body, base_dir))
        clean = local_image_to_placeholder(body, base_dir)
        out_md = md_path.with_name(md_path.stem + ".import.md")
        out_md.write_text(clean.strip() + "\n", encoding="utf-8")
        print("[✓] 已导出可直接导入的 markdown，未调用任何微信接口")
        print(f"    标题（需单独填进后台标题栏）: {title}")
        print(f"    摘要（会自动带入，可手动改）: {digest}")
        print(f"    文件: {out_md}")
        if n_local:
            print(f"    ! 有 {n_local} 处本地图片被替换成占位提示，导入后需手动插图")
        print("    → 后台「文档导入」上传，或全选粘贴等「检测到 Markdown 语法」后点转换")
        return

    # ---- dry-run：不碰接口，直接出 HTML
    if args.dry_run:
        # 本地图片内联成 data URI，这样整份 HTML 自包含，手动粘贴时图不会断
        dry_map = {}
        for ref, p in collect_local_images(body, base_dir):
            dry_map[ref] = to_data_uri(p)
        out_html = md_path.with_suffix(".wechat.html")
        out_html.write_text(markdown_to_wechat_html(body, dry_map), encoding="utf-8")
        print(f"[✓] dry-run 完成，未调用任何微信接口")
        print(f"    标题: {title}")
        print(f"    摘要: {digest}")
        print(f"    内联图片: {len(dry_map)} 张")
        print(f"    HTML: {out_html}")
        print("    → 打开这个文件全选复制，粘进公众号编辑器即可，图片会自动转存")
        return

    app_id, app_secret = load_credentials(args)
    print(f"[·] AppID {app_id[:6]}…{app_id[-4:]}，开始推送")

    token = get_access_token(app_id, app_secret)
    print("[✓] access_token 就绪")

    # ---- 本地图片换微信图床
    local_imgs = collect_local_images(body, base_dir)
    img_map = {}
    if local_imgs:
        print(f"[·] 正文有 {len(local_imgs)} 张本地图，逐张上传")
        for ref, p in local_imgs:
            img_map[ref] = upload_inline_image(token, p)
            print(f"    ✓ {p.name}")
    md_for_render = body

    content = markdown_to_wechat_html(md_for_render, img_map)
    if args.footer:
        content = content.replace("</section>", f"{args.footer}</section>")
    if len(content) > 20000:
        sys.exit(
            f"[x] 正文 HTML 长度 {len(content)} 字符，超过草稿箱 2 万字符上限。\n"
            "    → 把这篇文章拆成上下篇，或精简正文。"
        )

    # ---- 封面
    cover_path = Path(args.cover).expanduser() if args.cover else None
    if cover_path and not cover_path.is_file():
        sys.exit(f"[x] 封面不存在: {cover_path}")
    if not cover_path:
        cover_path = next(
            (p for _, p in local_imgs if p.suffix.lower() in (".jpg", ".jpeg", ".png")), None
        )
        if cover_path:
            print(f"[·] 未指定 --cover，自动取正文第一张图: {cover_path.name}")
    if not cover_path:
        cover_path = make_placeholder_cover(title, md_path.with_name(".wechat_cover.jpg"))
        print(f"[·] 没有可用封面，已生成占位图: {cover_path}（发文前记得在后台换掉）")
    thumb_media_id = upload_cover(token, cover_path)
    print("[✓] 封面已上传")

    article = {
        "article_type": "news",
        "title": title,
        "author": author,
        "digest": digest,
        "content": content,
        "content_source_url": args.source_url or meta.get("source_url", ""),
        "thumb_media_id": thumb_media_id,
        "need_open_comment": 0,
        "only_fans_can_comment": 0,
    }
    draft_id = add_draft(token, article)
    print(f"[✓] 草稿已创建 media_id={draft_id}")
    print("    → mp.weixin.qq.com → 草稿箱 → 排版检查无误后手动群发")

    if args.publish:
        print("[·] --publish 已开启，提交发表（注意：不推粉丝通知，也不进主页）")
        publish_id = submit_publish(token, draft_id)
        print(f"[✓] 已提交，publish_id={publish_id}")
        if args.wait:
            poll_publish(token, publish_id)


if __name__ == "__main__":
    try:
        main()
    except WeChatError as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        sys.exit("\n[!] 已中断")
