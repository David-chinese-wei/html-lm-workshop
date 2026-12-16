#!/usr/bin/env python3
"""批量抓取 Pelican Benchmark 的鹈鹕骑车作品源码 + 元数据。

两个 track: classic_svg (~86), animated_html (~108)
源码地址:
  SVG  -> https://works.pelicanbenchmark.com/<id>.svg
  HTML -> https://works.pelicanbenchmark.com/<id>.html
详情页(元数据): https://pelicanbenchmark.com/results/<id>
直连可访问，无需代理。
"""
import os, re, json, time, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup

BASE = "https://pelicanbenchmark.com"
WORKS = "https://works.pelicanbenchmark.com"
OUT = "/workspace/html-lm-workshop/data/pelican/raw"
os.makedirs(OUT, exist_ok=True)
S = requests.Session()
S.headers.update({"User-Agent":"Mozilla/5.0"})

def collect_ids(track, max_pages=30):
    ids = {}
    for page in range(1, max_pages+1):
        url = BASE + ("/" if track=="classic_svg" else "/?track=animated_html")
        if page > 1:
            url += ("&" if "?" in url else "?") + f"page={page}"
        try:
            r = S.get(url, timeout=25)
        except Exception as e:
            print(f"  [{track} p{page}] 请求失败 {e}", flush=True); break
        found = set(re.findall(r'/results/([A-Za-z0-9_-]{10,})', r.text))
        new = found - set(ids)
        for i in new: ids[i] = track
        print(f"  [{track} p{page}] 本页{len(found)}个, 累计{len(ids)}个", flush=True)
        if not new or len(found)==0:
            break
        time.sleep(0.3)
    return ids

def fetch_one(rid, track):
    ext = ".svg" if track=="classic_svg" else ".html"
    src_url = f"{WORKS}/{rid}{ext}"
    rec = {"id":rid, "track":track, "src_url":src_url, "detail_url":f"{BASE}/results/{rid}"}
    try:
        r = S.get(src_url, timeout=30)
        if r.status_code==200 and len(r.text.strip())>50:
            fp = os.path.join(OUT, f"{track}_{rid}{ext}")
            open(fp,"w",encoding="utf-8").write(r.text)
            rec["ok"]=True; rec["bytes"]=len(r.content); rec["file"]=os.path.basename(fp)
            rec["code"]=r.text
        else:
            rec["ok"]=False; rec["err"]=f"HTTP {r.status_code} len={len(r.text)}"
    except Exception as e:
        rec["ok"]=False; rec["err"]=str(e)[:80]
    # 元数据：详情页抓取（可选，失败不影响）
    try:
        d = S.get(rec["detail_url"], timeout=20)
        soup = BeautifulSoup(d.text,"html.parser")
        txt = soup.get_text(" ", strip=True)
        m = re.search(r'([A-Z][^·]{1,40})\s*\((High|Max|Medium|Low|Thinking on|XHigh)\)', txt)
        rec["model_hint"] = m.group(0)[:60] if m else ""
    except Exception:
        rec["model"] = ""
    rec.pop("code", None)  # manifest 不重复存代码
    return rec

def main():
    print("===== 收集作品ID ...", flush=True)
    ids = {}
    ids.update(collect_ids("classic_svg"))
    ids.update(collect_ids("animated_html"))
    print(f"总计收集 {len(ids)} 个作品ID", flush=True)

    results=[]
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs=[ex.submit(fetch_one,rid,track) for rid,track in ids.items()]
        for i,f in enumerate(as_completed(futs),1):
            rec=f.result(); results.append(rec)
            if i%20==0: print(f"  抓取进度 {i}/{len(ids)}", flush=True)
    ok=sum(1 for r in results if r["ok"])
    manifest={"total":len(results),"ok":ok,"items":sorted(results,key=lambda x:(x["track"],x["id"]))}
    json.dump(manifest, open("/workspace/html-lm-workshop/data/pelican/manifest.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n完成: 成功 {ok}/{len(results)}", flush=True)
    print(f"  SVG: {sum(1 for r in results if r['track']=='classic_svg' and r['ok'])}", flush=True)
    print(f"  HTML: {sum(1 for r in details(track='animated_html')) if False else sum(1 for r in results if r['track']=='animated_html' and r['ok'])}", flush=True)

if __name__=="__main__":
    main()
