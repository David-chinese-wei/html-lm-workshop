#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 docs/06_优质开源资源目录.md 提取所有 GitHub 仓库 URL，批量核验可达性与许可证，
输出结构化清单（CSV/JSON），作为采集前的"可信仓库白名单"。

这落实了资料库第14节的要求：入库前核验 URL、默认分支、许可证、可访问性。

核验策略（v2，快速版）：
    有 GITHUB_TOKEN 时：走 GitHub API，一次请求拿全 可达性/许可证/stars/默认分支/archived，
                        配合并发，440 个仓库约 1-2 分钟； token 不落盘、不回显。
    无 token 时：降级 raw README 探测 + git ls-remote（并发）。

用法:
    export GITHUB_TOKEN=ghp_xxx
    python data/verify_repos.py --catalog docs/06_优质开源资源目录.md --out data/verified_repos.csv
    python data/verify_repos.py --catalog docs/06_优质开源资源目录.md --out data/verified_repos.json --limit 40
    python data/verify_repos.py --skip-api --limit 20        # 强制用 curl 降级模式
"""
import os
import re
import csv
import json
import time
import argparse
import subprocess
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

API = "https://api.github.com/repos/{repo}"
UA = "Mozilla/5.0 (compatible; html-lm-workshop-verifier)"


# 文档里常见的失效/迁移仓库路径 → 实际有效路径（核验时自动修正）
REPO_ALIASES = {
    "DOMPurify/DOMPurify": "cure53/DOMPurify",
    "ghost/ghost": "TryGhost/Ghost",
    "Loaders-css/loaders.css": "loaderscss/loaders.css",
    "percy/percy": "percy/cli",
    "shader-park/shader-park": "shader-park/core",
}


def extract_repos(catalog: Path):
    """从目录文档提取 github.com/owner/repo 形式的仓库 URL。

    过滤 topics 话题页、占位符；对已知迁移路径做别名修正。
    """
    text = catalog.read_text(encoding="utf-8")
    pattern = r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)"
    repos = set()
    for m in re.finditer(pattern, text):
        owner, name = m.group(1), m.group(2)
        name = name.rstrip(".,;)")
        # 过滤话题页/组织页/占位符/文档路径（非真实仓库）
        if owner in ("topics", "orgs", "features", "sponsors", "collections", "owner"):
            continue
        if name in ("topics", "orgs", "features", "sponsors", "collections", "repo"):
            continue
        if not name or name.startswith("."):
            continue
        repo = f"{owner}/{name}"
        repo = REPO_ALIASES.get(repo, repo)  # 迁移修正
        repos.add(repo)
    return sorted(repos)


def check_repo_api(repo: str, token: str):
    """用 GitHub API 一次请求拿全信息。返回统一结构。"""
    base = {
        "repo": repo, "reachable": False, "license": "未识别",
        "stars": "", "default_branch": "", "archived": "",
        "url": f"https://github.com/{repo}",
    }
    req = urllib.request.Request(
        API.format(repo=repo),
        headers={
            "Authorization": f"Bearer {token}",
            "User-Agent": UA,
            "Accept": "application/vnd.github+json",
        },
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.loads(r.read().decode("utf-8"))
            lic = ""
            if d.get("license"):
                lic = d["license"].get("spdx_id") or d["license"].get("name") or ""
            base.update({
                "reachable": True,
                "license": lic or "未声明",
                "stars": d.get("stargazers_count", ""),
                "default_branch": d.get("default_branch", ""),
                "archived": "是" if d.get("archived") else "否",
            })
            return base
        except urllib.error.HTTPError as e:
            if e.code == 404:
                base["license"] = "不可达(404)"
                return base
            if e.code in (403, 429):
                time.sleep(2 * (attempt + 1))  # 二次限流退避
                continue
            base["license"] = f"不可达(HTTP {e.code})"
            return base
        except Exception:
            if attempt < 2:
                time.sleep(1)
                continue
            base["license"] = "不可达(网络)"
            return base
    base["license"] = "不可达(限流)"
    return base


def check_repo_curl(repo: str, skip_license=False):
    """无 token 降级：raw README 探测 + git ls-remote，HTTP 探测许可证。"""
    base = {
        "repo": repo, "reachable": False, "license": "未识别",
        "stars": "", "default_branch": "", "archived": "",
        "url": f"https://github.com/{repo}",
    }
    reachable = False
    for branch in ["main", "master"]:
        for readme in ["README.md", "readme.md", "README"]:
            url = f"https://raw.githubusercontent.com/{repo}/{branch}/{readme}"
            try:
                r = subprocess.run(
                    ["curl", "-s", "-m", "6", "-o", "/dev/null", "-w", "%{http_code}", url],
                    capture_output=True, text=True, timeout=9,
                )
                if r.stdout.strip() == "200":
                    reachable = True
                    base["default_branch"] = branch
                    break
            except Exception:
                pass
        if reachable:
            break
    if not reachable:
        try:
            r = subprocess.run(
                ["git", "ls-remote", "--exit-code", f"https://github.com/{repo}.git", "HEAD"],
                capture_output=True, text=True, timeout=10,
            )
            reachable = r.returncode == 0
        except Exception:
            reachable = False
    base["reachable"] = reachable
    if not reachable:
        base["license"] = "不可达"
        return base
    if skip_license:
        base["license"] = "跳过"
        return base
    for branch in [base["default_branch"] or "main", "master"]:
        for lic in ["LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"]:
            url = f"https://raw.githubusercontent.com/{repo}/{branch}/{lic}"
            try:
                r = subprocess.run(
                    ["curl", "-s", "-m", "6", "-o", "/dev/null", "-w", "%{http_code}", url],
                    capture_output=True, text=True, timeout=9,
                )
                if r.stdout.strip() == "200":
                    base["license"] = lic
                    return base
            except Exception:
                pass
    return base


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", default="docs/06_优质开源资源目录.md")
    parser.add_argument("--out", default="data/verified_repos.csv")
    parser.add_argument("--limit", type=int, default=0, help="只核验前 N 个（调试）")
    parser.add_argument("--skip-license", action="store_true", help="curl 模式跳过许可证探测")
    parser.add_argument("--skip-api", action="store_true", help="强制 curl 降级模式")
    parser.add_argument("--workers", type=int, default=8, help="并发数")
    args = parser.parse_args()

    catalog = Path(args.catalog)
    if not catalog.exists():
        print(f"[错误] 找不到目录文件 {catalog}")
        return

    repos = extract_repos(catalog)
    if args.limit:
        repos = repos[:args.limit]
    print(f"[提取] 共 {len(repos)} 个仓库", flush=True)

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    use_api = bool(token) and not args.skip_api
    print(f"[模式] {'API+token (快)' if use_api else 'curl 降级 (慢)'} | 并发 {args.workers}", flush=True)

    results = []
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        if use_api:
            futures = {ex.submit(check_repo_api, repo, token): repo for repo in repos}
        else:
            futures = {
                ex.submit(check_repo_curl, repo, args.skip_license): repo for repo in repos
            }
        for fut in as_completed(futures):
            repo = futures[fut]
            try:
                res = fut.result()
            except Exception as e:
                res = {
                    "repo": repo, "reachable": False, "license": f"核验异常:{e}",
                    "stars": "", "default_branch": "", "archived": "",
                    "url": f"https://github.com/{repo}",
                }
            results.append(res)
            done += 1
            if done % 20 == 0 or done == len(repos):
                print(f"  进度 {done}/{len(repos)}", flush=True)

    # 按仓库名排序，保证输出稳定
    results.sort(key=lambda x: x["repo"])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = ["repo", "reachable", "license", "stars", "default_branch", "archived", "url"]
    if out.suffix == ".json":
        out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(results)

    ok = sum(1 for r in results if r["reachable"])
    lic_ok = sum(1 for r in results if r["reachable"] and r["license"] not in ("未识别", "未声明", "不可达"))
    print(f"\n[完成] 可达 {ok}/{len(results)} | 有明确许可证 {lic_ok} → {out}")


if __name__ == "__main__":
    main()
