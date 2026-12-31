"""Explicit, read-only GitHub public Release asset counts; no credentials, no telemetry."""
import argparse, datetime, json, re, urllib.request
from pathlib import Path

def summary(owner, repo, releases):
    entries=[]
    for release in releases:
        if release.get("draft") or release.get("prerelease"):continue
        for asset in release.get("assets",[]):
            if not isinstance(asset.get("download_count"),int):continue
            entries.append({"tag":release["tag_name"],"asset":asset["name"],"asset_id":asset["id"],"download_count":asset["download_count"],"release_url":release["html_url"]})
    return {"platform":"GitHub","repo":owner+"/"+repo,"captured_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"scope":"Public non-prerelease asset counters; downloads are not unique users. Auto-generated source archives excluded.","assets":entries}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("owner");p.add_argument("repo");p.add_argument("--out",required=True)
    a=p.parse_args()
    if not all(re.fullmatch(r"[A-Za-z0-9_.-]+",x) and x not in (".","..") for x in (a.owner,a.repo)):p.error("Invalid owner/repo")
    releases=[]
    for page in range(1,51):
        url=f"https://api.github.com/repos/{a.owner}/{a.repo}/releases?per_page=100&page={page}"
        req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"INSIGHT-AI-release-statistics"})
        with urllib.request.urlopen(req,timeout=30) as f:batch=json.load(f)
        if not isinstance(batch,list):raise RuntimeError("Unexpected GitHub response")
        releases.extend(batch)
        if len(batch)<100:break
    else:raise RuntimeError("Too many releases; no partial snapshot saved")
    report=summary(a.owner,a.repo,releases)
    with Path(a.out).open("x",encoding="utf8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print("Saved asset counts:",len(report["assets"]))
if __name__=="__main__":main()
