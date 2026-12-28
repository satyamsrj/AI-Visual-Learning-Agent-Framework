"""Collects introductory ML papers from arXiv whose licence allows sharing adapted versions.

The choice is mechanical: search results in arXiv's order, keep the first N with an open licence
and LaTeX source. The importer was fixed using the first set (papers.json). The second set
(papers_unseen.json) carries on where the first stopped: python evals/fetch_papers.py 20 85 papers_unseen Sources stay in research_cache/, which is not committed.
"""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(__file__).parents[1] / "research_cache"
OPEN = ("creativecommons.org/licenses/by/", "creativecommons.org/licenses/by-sa/", "creativecommons.org/publicdomain/")
QUERY = '(cat:cs.LG OR cat:stat.ML) AND (ti:tutorial OR ti:"introduction to")'


def get(url: str) -> bytes:
    for wait in (3.2, 15, 40):
        time.sleep(wait)  # arXiv asks for at most one request every 3 seconds
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "paper-eval-script/0.1"})
            return urllib.request.urlopen(req, timeout=60).read()
        except Exception as e:
            print("retry", url[:90], e, flush=True)
    raise RuntimeError(url)


def main(want: int, skip: int, name: str):
    CACHE.mkdir(exist_ok=True)
    q = urllib.parse.urlencode({"search_query": QUERY, "start": 0, "max_results": 200, "sortBy": "relevance"})
    feed = get("https://export.arxiv.org/api/query?" + q).decode()
    ids = [re.sub(r"v\d+$", "", i) for i in re.findall(r"<id>http://arxiv.org/abs/([^<]+)</id>", feed)]
    print(len(ids), "candidates", flush=True)
    kept, looked = [], 0
    for id in ids[skip:]:
        if len(kept) >= want:
            break
        looked += 1
        try:
            rec = get(f"https://export.arxiv.org/oai2?verb=GetRecord&identifier=oai:arXiv.org:{id}&metadataPrefix=arXiv").decode()
            licence = (re.search(r"<license>([^<]*)", rec) or [None, ""])[1]
            if not any(o in licence for o in OPEN):
                continue
            title = re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", rec, re.S)[1])
            data = get(f"https://export.arxiv.org/e-print/{id}")
        except Exception as e:
            print("skip", id, e, flush=True)
            continue
        if data[:4] == b"%PDF":
            print("no LaTeX", id, flush=True)
            continue
        (CACHE / (id.replace("/", "_") + ".src")).write_bytes(data)
        kept.append({"id": id, "title": title, "licence": licence})
        print("kept", id, title[:70], flush=True)
    (CACHE / f"{name}.json").write_text(json.dumps({"query": QUERY, "skipped": skip, "looked_at": looked, "papers": kept}, indent=1))


if __name__ == "__main__":
    a = sys.argv[1:]
    main(int(a[0]) if a else 20, int(a[1]) if len(a) > 1 else 0, a[2] if len(a) > 2 else "papers")
