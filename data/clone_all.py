#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全量克隆白名单里的所有可达仓库（走 cokecloud 本地代理，并发浅克隆）。

从 data/verified_repos.csv 读取 reachable=True 的仓库，并发 --depth 1 克隆到
/workspace/training_repos/。已克隆的自动跳过（支持断点续跑）。

特性：
  - 并发克隆（默认 8 线程），大幅提速
  - 每个仓库独立超时 + 失败重试
  - 实时写 JSONL 结果（边跑边存，中断不丢进度）
  - 自动跳过已克隆仓库（断点续跑）
  - 记录体积与 HTML/CSS 文件数

用法:
    python data/clone_all.py --workers 8
    python data/clone_all.py --workers 8 --timeout 240 --retries 1
"""
import os
import csv
import json
import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

PROXY = os.environ.get("HTTPS_PROXY", "http://127.0.0.1:17890")


def load_repos(csv_path, limit=0):
    """从核验结果读取可达仓库。"""
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    repos = [r["repo"] for r in rows if r["reachable"] == "True"]
    if limit:
        repos = repos[:limit]
    return repos


def clone_one(repo, out_dir, timeout, retries):
    """浅克隆单个仓库，返回 dict 结果。"""
    name = repo.replace("/", "__")
    dest = out_dir / name
    if (dest / ".git").exists():
        return {"repo": repo, "status": "SKIP", "msg": "已存在", "path": str(dest), "size_mb": "", "html_css": 0}
    # 残留的非 git 目录（上次失败留下的空壳/半成品）→ 清理，避免 clone 冲突
    if dest.exists() and not (dest / ".git").exists():
        subprocess.run(["rm", "-rf", str(dest)], capture_output=True)
    url = f"https://github.com/{repo}.git"
    cmd = [
        "git", "-c", f"http.proxy={PROXY}", "-c", f"https.proxy={PROXY}",
        "clone", "--depth", "1", "--single-branch", url, str(dest),
    ]
    env = dict(os.environ)
    env["http_proxy"] = PROXY
    env["https_proxy"] = PROXY
    msg = ""
    for attempt in range(retries + 1):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
            if r.returncode == 0:
                break
            lines = (r.stderr or "").strip().splitlines()
            msg = lines[-1] if lines else f"exit {r.returncode}"
        except subprocess.TimeoutExpired:
            msg = "超时"
        if attempt < retries:
            subprocess.run(["rm", "-rf", str(dest)], capture_output=True)
    else:
        return {"repo": repo, "status": "FAIL", "msg": msg[:150], "path": "", "size_mb": "", "html_css": 0}

    # 统计体积与 HTML/CSS 文件数
    size_mb = ""
    hc = 0
    try:
        r = subprocess.run(["du", "-sm", str(dest)], capture_output=True, text=True)
        if r.stdout:
            size_mb = r.stdout.split()[0]
    except Exception:
        pass
    try:
        for p in dest.rglob("*"):
            if ".git" in p.parts or "node_modules" in p.parts:
                continue
            if p.suffix.lower() in (".html", ".htm", ".css", ".astro", ".vue", ".svelte", ".jsx", ".tsx"):
                hc += 1
    except Exception:
        pass
    return {"repo": repo, "status": "OK", "msg": "", "path": str(dest), "size_mb": size_mb, "html_css": hc}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default="data/verified_repos.csv")
    parser.add_argument("--out-dir", default="/workspace/training_repos")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--limit", type=int, default=0, help="只克隆前 N 个（调试）")
    parser.add_argument("--jsonl", default="data/clone_all_progress.jsonl")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    repos = load_repos(args.csv, args.limit)
    print(f"代理: {PROXY} | 待处理 {len(repos)} 个仓库 | 并发 {args.workers}", flush=True)

    jsonl = Path(args.jsonl)
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    done_f, ok_f, fail_f, skip_f = 0, 0, 0, 0
    total = len(repos)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(clone_one, repo, out_dir, args.timeout, args.retries): repo for repo in repos}
        for fut in as_completed(futures):
            done_f += 1
            try:
                res = fut.result()
            except Exception as e:
                res = {"repo": futures[fut], "status": "ERROR", "msg": str(e)[:150], "size_mb": "", "html_css": 0, "path": ""}
            st = res["status"]
            if st == "OK": ok_f += 1
            elif st == "FAIL" or st == "ERROR": fail_f += 1
            elif st == "SKIP": skip_f += 1
            # 实时写 JSONL
            with open(jsonl, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            if done_f % 10 == 0 or done_f == total:
                print(f"  进度 {done_f}/{total} | OK {ok_f} FAIL {fail_f} SKIP {skip_f}", flush=True)

    print(f"\n[完成] OK {ok_f} | FAIL {fail_f} | SKIP {skip_f} | 共 {total}")
    print(f"结果: {jsonl}")


if __name__ == "__main__":
    main()
