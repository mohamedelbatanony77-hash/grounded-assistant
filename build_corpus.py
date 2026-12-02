"""Download the MedlinePlus health-topics XML and split it into one text file per topic.

    python build_corpus.py              # download the newest file, write ./corpus
    python build_corpus.py topics.xml   # use an XML file you already downloaded
"""
import datetime
import html
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

URL = "https://medlineplus.gov/xml/mplus_topics_{}.xml"
OUT = "corpus"
MIN_CHARS = 400          # skip stub topics with almost no text


def download(dest):
    """MedlinePlus publishes a dated file, so walk back from today until one exists."""
    today = datetime.date.today()
    for back in range(21):
        url = URL.format((today - datetime.timedelta(days=back)).isoformat())
        req = urllib.request.Request(url, headers={"User-Agent": "grounded-assistant/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
                f.write(r.read())
            print("Downloaded", url)
            return
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        except urllib.error.URLError as e:
            sys.exit(f"Could not reach medlineplus.gov ({e.reason}).\n"
                     "Download the XML by hand from https://medlineplus.gov/xml.html "
                     "and run: python build_corpus.py <file.xml>")
    sys.exit("No topics file found for the last 3 weeks. Download it from "
             "https://medlineplus.gov/xml.html and pass the path as an argument.")


def clean(raw):
    s = html.unescape(raw or "")
    s = re.sub(r"</(li|p|ul|ol|h\d)>|<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in s.split("\n")]
    lines = [ln if ln[-1] in ".!?:" else ln + "." for ln in lines if ln]
    return " ".join(lines)


def slug(title):
    return re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:50]


def main(path=None):
    if path is None:
        path = "topics.xml"
        download(path)
    topics = []
    for _, el in ET.iterparse(path):
        if el.tag != "health-topic":
            continue
        if el.get("language") == "English":
            text = clean(el.findtext("full-summary"))
            if len(text) >= MIN_CHARS:
                topics.append((el.get("title"), el.get("url"), el.get("id"), text))
        el.clear()
    if not topics:
        sys.exit("No usable topics found in the XML file.")
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if old.endswith(".txt"):
            os.remove(os.path.join(OUT, old))
    topics.sort(key=lambda t: t[0].lower())
    for title, url, tid, text in topics:
        name = f"{slug(title)}_{tid}.txt"
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(f"TITLE: {title}\nURL: {url}\n\n{text}\n")
    print(f"Wrote {len(topics)} topics to ./{OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
