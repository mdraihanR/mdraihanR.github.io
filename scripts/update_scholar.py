"""Fetch the Google Scholar profile and write scholar.json for the website.

Runs daily from .github/workflows/scholar.yml. Uses only the Python standard
library. If Google Scholar blocks the request or the page layout changes, the
script exits without touching scholar.json, so the site keeps the last good numbers.
"""
import datetime
import html
import json
import sys
import urllib.request
from html.parser import HTMLParser

USER = "hHDdT_QAAAAJ"
BASE = "https://scholar.google.com"
PROFILE = f"{BASE}/citations?user={USER}&hl=en"
URL = f"{PROFILE}&cstart=0&pagesize=100&sortby=pubdate"
OUT = "scholar.json"


class ScholarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stats = []          # all, since-year pairs: citations, h-index, i10-index
        self.papers = []
        self._in_stat = False
        self._row = None
        self._field = None
        self._gray = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class", "") or ""
        if tag == "td" and "gsc_rsb_std" in cls:
            self._in_stat = True
            self.stats.append("")
        elif tag == "tr" and "gsc_a_tr" in cls:
            self._row = {"title": "", "url": "", "citations": 0, "cited_by_url": "", "authors": "", "venue": "", "year": ""}
            self._gray = 0
        elif self._row is not None:
            if tag == "a" and "gsc_a_at" in cls:
                self._field = "title"
                self._row["url"] = BASE + html.unescape(a.get("href", ""))
            elif tag == "a" and "gsc_a_ac" in cls:
                self._field = "citations"
                self._row["cited_by_url"] = html.unescape(a.get("href", "") or "")
            elif tag == "div" and "gs_gray" in cls:
                self._gray += 1
                self._field = "authors" if self._gray == 1 else "venue"
            elif tag == "span" and "gsc_a_h" in cls:
                self._field = "year"

    def handle_endtag(self, tag):
        if tag == "td":
            self._in_stat = False
        if tag in ("a", "div", "span"):
            self._field = None
        if tag == "tr" and self._row is not None:
            r = self._row
            r["citations"] = int(r["citations"]) if str(r["citations"]).strip().isdigit() else 0
            if r["title"].strip():
                r = {k: (v.strip() if isinstance(v, str) else v) for k, v in r.items()}
                self.papers.append(r)
            self._row = None

    def handle_data(self, data):
        if self._in_stat and self.stats:
            self.stats[-1] += data.strip()
        elif self._row is not None and self._field:
            if self._field == "citations":
                self._row["citations"] = (str(self._row["citations"] or "") + data.strip()).lstrip("0") or "0"
            else:
                self._row[self._field] += data


def main():
    req = urllib.request.Request(URL, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    })
    try:
        page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    except Exception as e:
        print("Could not reach Google Scholar, keeping the old numbers:", e)
        return 0

    p = ScholarParser()
    p.feed(page)
    if len(p.stats) < 6 or not p.papers:
        print("Google Scholar page not recognised (possibly blocked), keeping the old numbers.")
        return 0

    data = {
        "profile": PROFILE,
        "citations": int(p.stats[0]),
        "h_index": int(p.stats[2]),
        "i10_index": int(p.stats[4]),
        "updated": datetime.date.today().isoformat(),
        "papers": p.papers,
    }
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        old = {}
    same = {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in data.items() if k != "updated"}
    if same:
        print("No change on Google Scholar.")
        return 0
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Updated: {data['citations']} citations, h-index {data['h_index']}, {len(data['papers'])} papers.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
