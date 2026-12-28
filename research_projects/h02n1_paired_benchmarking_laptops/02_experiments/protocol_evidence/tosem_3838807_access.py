#!/usr/bin/env python3
"""Access log for DOI 10.1145/3838807 (the paper the investor asked to be read before the protocol).
Standard library only. Fetches public metadata from Crossref; never touches the publisher site.
Run: python3 tosem_3838807_access.py > tosem_3838807_access_stdout.txt
"""
import datetime
import json
import re
import urllib.request

DOI = "10.1145/3838807"
print("run_utc", datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
req = urllib.request.Request("https://api.crossref.org/works/" + DOI, headers={"User-Agent": "research-client/1.0"})
with urllib.request.urlopen(req, timeout=30) as r:
    print("crossref_http", r.status)
    m = json.load(r)["message"]
print("title:", m["title"][0])
print("journal:", m["container-title"][0])
print("issued:", m["issued"]["date-parts"][0])
print("authors:", "; ".join(a.get("family", "") for a in m.get("author", [])))
print("license entries in Crossref:", len(m.get("license", [])))
print("full-text links in Crossref:", [l.get("URL") for l in m.get("link", [])])
abstract = re.sub(r"<jats:tex-math[^>]*>\\\((.*?)\\\)</jats:tex-math>", r"\1", m.get("abstract", ""))
abstract = re.sub(r"<[^>]+>", " ", abstract)
abstract = re.sub(r"\s+", " ", abstract).strip()
print("abstract_words:", len(abstract.split()))
print("abstract (verbatim from Crossref, tags removed):")
print(abstract)
