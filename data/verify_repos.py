#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 docs/06_优质开源资源目录.md 提取所有 GitHub 仓库 URL，批量核验可达性与许可证，
输出结构化清单（CSV/JSON），作为采集前的"可信仓库白名单"。

这落实了资料库第14节的要求：入库前核验 URL、默认分支、许可证、可访问性。

用法:
    python data/verify_repos.py --catalog docs/06_优质开源资源目录.md --out data/verified_repos.csv
    python data/verify_repos.py --catalog docs/06_优质开源资源目录.md --out data/verified_repos.json --limit 40

说明:
    - 核验方式: raw.githubusercontent.com 探测 README + git ls-remote 探测可达性
    - 有 PAT 时通过 GITHUB_TOKEN 环境变量使用 API，避免匿名限流
    - 只做只读核验，不下载仓库内容
"""
import os
import re
import csv
import json
import argparse
import subprocess
from pathlib import Path


def extract_repos(catalog: Path):
    """从目录文档提取 github.com/owner/repo 形式的仓库 URL。"""
    text = catalog.read_text(encoding="utf-8")
    # 匹配 https://github.com/owner/repo （去掉子路径、.git、尾部标点）
    pattern = r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)"
    repos = set()
    for m in re.finditer(pattern, text):
        owner, name = m.group(1), m.group(2)
        # 过滤非仓库路径（topics、org 页面等）
        if name in ("topics", "orgs", "features", "sponsors", "collections"):
            continue
        name = name.rstrip(".,;)")
        if not name or name.startswith("."):
            continue
        repos.add(f"{owner}/{name}")
    return sorted(repos)


def check_reachable(repo: str, timeout=10):
    """核验仓库可达：先用 raw README 探测（快、准），失败再用 git ls-remote。

    git ls-remote 对超大仓库响应慢，单独使用会误判，故降级为二次确认。
    """
    # 主判据：raw.githubusercontent 探测 README（轻量，不受大仓库体积影响）
    for branch in ["main", "master"]:
        for readme in ["README.md", "README.rst", "readme.md", "README"]:
            url = f"https://raw.githubusercontent.com/{repo}/{branch}/{readme}"
            try:
                r = subprocess.run(
                    ["curl", "-s", "-m", "8", "-o", "/dev/null", "-w", "%{http_code}", url],
                    capture_output=True, text=True, timeout=timeout,
                )
                if r.stdout.strip() == "200":
                    return True
            except Exception:
                pass
    # 二次确认：git ls-remote（大仓库可能慢，但不轻易判死）
    try:
        r = subprocess.run(
            ["git", "ls-remote", "--exit-code", f"https://github.com/{repo}.git", "HEAD"],
            capture_output=True, text=True, timeout=timeout,
        )
        return r.returncode == 0
    except Exception:
        return False


def check_license(repo: str, token=None):
    """尝试通过 raw 探测常见许可证文件名。"""
    candidates = ["LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"]
    for branch in ["main", "master"]:
        for lic in candidates:
            url = f"https://raw.githubusercontent.com/{repo}/{branch}/{lic}"
            try:
                cmd = ["curl", "-s", "-m", "10", "-o", "/dev/null", "-w", "%{http_code}", url]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
                if r.stdout.strip() == "200":
                    return lic
            except Exception:
                pass
    return "未识别"


def get_stars(repo: str, token=None):
    """通过 API 获取 stars（有 token 时可用，否则跳过以避免限流）。"""
    if not token:
        return ""
    try:
        cmd = [
            "curl", "-s", "-m", "12",
            "-H", f"Authorization: Bearer {token}",
            "-H", "User-Agent: Mozilla/5.0",
            f"https://api.github.com/repos/{repo}",
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=14)
        d = json.loads(r.stdout)
        return d.get("stargazers_count", "")
    except Exception:
        return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", default="docs/06_优质开源资源目录.md")
    parser.add_argument("--out", default="data/verified_repos.csv")
    parser.add_argument("--limit", type=int, default=0, help="只核验前 N 个（调试）")
    parser.add_argument("--skip-license", action="store_true", help="跳过许可证探测（更快）")
    args = parser.parse_args()

    catalog = Path(args.catalog)
    if not catalog.exists():
        print(f"[错误] 找不到目录文件 {catalog}")
        return

    repos = extract_repos(catalog)
    if args.limit:
        repos = repos[:args.limit]
    print(f"[提取] 共 {len(repos)} 个仓库")

    token = os.environ.get("GITHUB_TOKEN")
    results = []
    for i, repo in enumerate(repos, 1):
        print(f"[{i}/{len(repos)}] {repo} ...", end=" ", flush=True)
        reachable = check_reachable(repo)
        lic = "跳过" if args.skip_license else (check_license(repo, token) if reachable else "不可达")
        stars = get_stars(repo, token) if reachable else ""
        status = "OK" if reachable else "FAIL"
        print(f"{status} | license={lic}")
        results.append({
            "repo": repo,
            "reachable": reachable,
            "license": lic,
            "stars": stars,
            "url": f"https://github.com/{repo}",
        })

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix == ".json":
        out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["repo", "reachable", "license", "stars", "url"])
            w.writeheader()
            w.writerows(results)

    ok = sum(1 for r in results if r["reachable"])
    print(f"\n[完成] 可达 {ok}/{len(results)} → {out}")


if __name__ == "__main__":
    main()
