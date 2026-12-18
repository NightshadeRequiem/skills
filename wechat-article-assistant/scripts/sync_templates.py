#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_templates.py — 把公众号排版模板库全量镜像到本地，断网也能用

用法:
    python sync_templates.py            # 增量：只下缺失/损坏的
    python sync_templates.py --force    # 全量重下
    python sync_templates.py --check    # 只校验本地完整性，不下载

产出:
    templates/index.json        模板索引（远程拉取后落盘）
    templates/tNN-<slug>.html   43 套模板
    templates/manifest.json     每套的 sha256 / 字节数 / 拉取时间 / 来源
"""

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("[x] 缺少依赖 requests，先执行: pip install requests")

BASE = "https://dshdisk.acks.com.cn/muse/wechat-templates/"
SKILL_DIR = Path(__file__).resolve().parent.parent
TPL_DIR = SKILL_DIR / "templates"
MANIFEST = TPL_DIR / "manifest.json"
MIN_BYTES = 4000          # 小于这个基本就是错误页
SPEC_MARK = "TEMPLATE-SPEC"  # 每套模板头部注释里必带


def fetch(url, timeout=30):
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    return resp.content


def file_name(entry):
    return entry["url"].rsplit("/", 1)[-1]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_index(offline_ok=True):
    local = TPL_DIR / "index.json"
    try:
        raw = fetch(BASE + "index.json")
        TPL_DIR.mkdir(parents=True, exist_ok=True)
        local.write_bytes(raw)
        print(f"[✓] 索引已更新: {len(json.loads(raw))} 套模板")
        return json.loads(raw)
    except Exception as exc:
        if offline_ok and local.exists():
            print(f"[!] 拉取索引失败（{exc}），改用本地缓存")
            return json.loads(local.read_text(encoding="utf-8"))
        sys.exit(f"[x] 拉取索引失败且无本地缓存: {exc}")


def check_one(entry):
    """校验本地文件是否存在且看起来是正经模板。返回 (ok, 原因)。"""
    path = TPL_DIR / file_name(entry)
    if not path.exists():
        return False, "缺失"
    data = path.read_bytes()
    if len(data) < MIN_BYTES:
        return False, f"过小({len(data)}B)"
    if SPEC_MARK not in data.decode("utf-8", "ignore"):
        return False, "无 TEMPLATE-SPEC 标识"
    return True, "ok"


def download_one(entry):
    name = file_name(entry)
    data = fetch(entry["url"])
    TPL_DIR.mkdir(parents=True, exist_ok=True)
    (TPL_DIR / name).write_bytes(data)
    return {
        "n": entry.get("n"),
        "name": entry.get("name"),
        "mode": entry.get("mode"),
        "file": name,
        "bytes": len(data),
        "sha256": sha256(data),
        "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source": entry["url"],
    }


def merge_manifest(records, index):
    """合并 历史记录 + 本次下载 + 本地既有文件，落盘并返回 (manifest, 补录条数)。"""
    manifest = {}
    if MANIFEST.exists():
        try:
            manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            manifest = {}
    manifest.update(records)

    backfilled = 0
    for entry in index:
        name = file_name(entry)
        if name in manifest:
            continue
        ok, _ = check_one(entry)
        if not ok:
            continue
        data = (TPL_DIR / name).read_bytes()
        manifest[name] = {
            "n": entry.get("n"),
            "name": entry.get("name"),
            "mode": entry.get("mode"),
            "file": name,
            "bytes": len(data),
            "sha256": sha256(data),
            "fetched_at": "本地既有（无拉取时间记录）",
            "source": entry["url"],
        }
        backfilled += 1

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest, backfilled


def main():
    ap = argparse.ArgumentParser(description="镜像公众号排版模板库到本地")
    ap.add_argument("--force", action="store_true", help="忽略本地缓存，全部重下")
    ap.add_argument("--check", action="store_true", help="只校验，不下载")
    ap.add_argument("--workers", type=int, default=6, help="并发数（默认 6）")
    args = ap.parse_args()

    index = load_index(offline_ok=not args.force)
    if not index:
        sys.exit("[x] 索引为空")

    # ---- 只校验
    if args.check:
        bad = 0
        for entry in index:
            ok, why = check_one(entry)
            if not ok:
                bad += 1
                print(f"    ✗ {entry.get('n')} {entry.get('name')} — {why}")
        total = len(index)
        print(f"\n[{'✓' if bad == 0 else '!'}] 校验完成: {total - bad}/{total} 正常，{bad} 套需重下")
        print("    → 有缺失就跑 python sync_templates.py")
        sys.exit(0 if bad == 0 else 1)

    # ---- 决定要下哪些
    todo = []
    for entry in index:
        if args.force:
            todo.append(entry)
            continue
        ok, _ = check_one(entry)
        if not ok:
            todo.append(entry)

    if not todo:
        manifest, backfilled = merge_manifest({}, index)
        print(f"[✓] {len(index)} 套模板本地齐全，无需下载")
        print(f"    manifest 收录 {len(manifest)} 条" + (f"，补录 {backfilled} 条" if backfilled else ""))
        return

    print(f"[·] 需下载 {len(todo)}/{len(index)} 套，并发 {args.workers}")
    records, failed = {}, []

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(download_one, e): e for e in todo}
        done = 0
        for fut in as_completed(futures):
            entry = futures[fut]
            done += 1
            try:
                rec = fut.result()
                records[rec["file"]] = rec
                print(f"    [{done}/{len(todo)}] ✓ {rec['file']}  {rec['bytes'] // 1024}KB")
            except Exception as exc:
                failed.append((entry.get("n"), entry.get("name"), str(exc)))
                print(f"    [{done}/{len(todo)}] ✗ {file_name(entry)} — {exc}")

    manifest, backfilled = merge_manifest(records, index)

    local_count = len(list(TPL_DIR.glob("t*.html")))
    print(f"\n[{'✓' if not failed else '!'}] 本地共 {local_count}/{len(index)} 套模板，manifest 收录 {len(manifest)} 条")
    if backfilled:
        print(f"    补录了 {backfilled} 条本地既有文件的记录（未重新下载）")
    if failed:
        print(f"    {len(failed)} 套失败，重跑本脚本会自动补齐：")
        for n, name, err in failed:
            print(f"      {n} {name}: {err}")


if __name__ == "__main__":
    main()
