"""Scholarly APIs: Semantic Scholar, arXiv and OpenAlex, behind one `Paper` record.

Every response is cached on disk, so a re-run or a resumed run makes no network calls for queries it has
already made, and the cache doubles as evidence of what the APIs actually returned.

Rate limits are real and were hit repeatedly while building this project: the unauthenticated Semantic
Scholar endpoint returns HTTP 429 under load, and arXiv throttles bursts of title queries. Each client
therefore has a minimum interval between calls and retries 429/5xx with exponential backoff, and a failure
of one source never aborts a run — the retriever merges whatever the other sources returned and the trace
records which source failed.

Privacy: no user identity is sent anywhere. OpenAlex asks callers for a contact address to get its polite
pool; that is opt-in through OPENALEX_MAILTO and left unset by default.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path

import requests

USER_AGENT = "agentic-literature-reviewer/0.1 (research prototype)"


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", strip_accents(t).lower())


def strip_accents(s: str) -> str:
    """"Gutiérrez" -> "Gutierrez". Accents must be folded, not deleted: deleting the character splits the
    surname and the author match then fails for every author with a non-ASCII name."""
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))


def norm_author(a: str) -> str:
    """Last name, lowercased, accents folded: enough to match "A. Vaswani" against "Ashish Vaswani"."""
    parts = re.sub(r"[^A-Za-z \-']", " ", strip_accents(a)).split()
    return parts[-1].lower() if parts else ""


@dataclass
class Paper:
    """One scholarly record, as returned by an API (never invented by a model)."""
    title: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    venue: str | None = None
    abstract: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    url: str | None = None
    citation_count: int | None = None
    source: str = ""
    external_ids: dict = field(default_factory=dict)
    paper_id: str | None = None

    @property
    def key(self) -> str:
        """A stable identity for deduplication: DOI, else arXiv id, else normalized title."""
        if self.doi:
            return "doi:" + self.doi.lower()
        if self.arxiv_id:
            return "arxiv:" + self.arxiv_id.split("v")[0]
        return "title:" + norm_title(self.title)

    def citation_key(self) -> str:
        last = norm_author(self.authors[0]) if self.authors else "anon"
        word = next((w for w in re.findall(r"[A-Za-z]{4,}", self.title or "")), "paper").lower()
        return f"{last}{self.year or 'nd'}{word}"

    def to_dict(self) -> dict:
        return asdict(self)


class _Client:
    """Shared disk cache, minimum call interval and retry policy."""
    name = "base"
    min_interval = 1.0

    # After this many consecutive failures the client stops trying for the rest of the run. Without it a
    # rate-limited source costs minutes of backoff on every query (4 retries x up to 60s), which across a
    # multi-topic evaluation is hours of dead time for a source that is not answering anyway.
    max_consecutive_failures = 3

    def __init__(self, cache_dir: str | Path, trace=None):
        self.dir = Path(cache_dir) / self.name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.trace = trace
        self._last = 0.0
        self._lock = threading.Lock()
        self._consecutive_failures = 0
        self.disabled_reason: str | None = None

    def _headers(self) -> dict:
        return {"User-Agent": USER_AGENT}

    def _get(self, url: str, kind: str, attempts: int = 4) -> str | None:
        """GET with disk cache. Returns None when the source could not be reached."""
        key = hashlib.sha1(url.encode()).hexdigest()[:20]
        path = self.dir / f"{kind}_{key}.txt"
        if path.exists():
            return path.read_text()          # the cache still serves even after the breaker opens
        if self.disabled_reason:
            return None
        last_error = ""
        for attempt in range(1, attempts + 1):
            with self._lock:
                wait = self.min_interval - (time.time() - self._last)
                if wait > 0:
                    time.sleep(wait)
                self._last = time.time()
            try:
                r = requests.get(url, headers=self._headers(), timeout=60)
                if r.status_code in (429, 500, 502, 503, 504):
                    last_error = f"HTTP {r.status_code}"
                    time.sleep(min(60, 3 * 2 ** (attempt - 1)))
                    continue
                r.raise_for_status()
                path.write_text(r.text)
                self._consecutive_failures = 0
                return r.text
            except requests.RequestException as e:
                last_error = str(e)[:200]
                time.sleep(min(60, 3 * 2 ** (attempt - 1)))
        self._consecutive_failures += 1
        if self._consecutive_failures >= self.max_consecutive_failures and not self.disabled_reason:
            self.disabled_reason = (f"{self._consecutive_failures} consecutive failures "
                                    f"(last: {last_error}); skipped for the rest of this run")
            if self.trace:
                self.trace.record(f"api:{self.name}", "disabled", {}, {}, error=self.disabled_reason)
        if self.trace:
            self.trace.record(f"api:{self.name}", "get_failed", {"url": url}, {}, error=last_error)
        return None


class SemanticScholar(_Client):
    name = "semanticscholar"
    min_interval = 3.0   # the unauthenticated endpoint 429s quickly; a key raises this limit
    FIELDS = "title,authors,year,venue,abstract,externalIds,citationCount,url,paperId"

    def _headers(self) -> dict:
        h = super()._headers()
        if os.environ.get("S2_API_KEY"):
            h["x-api-key"] = os.environ["S2_API_KEY"]
        return h

    def search(self, query: str, limit: int = 20) -> list[Paper]:
        url = ("https://api.semanticscholar.org/graph/v1/paper/search?query="
               + urllib.parse.quote(query[:400]) + f"&limit={limit}&fields={self.FIELDS}")
        text = self._get(url, "search")
        if not text:
            return []
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return []
        if "data" not in data:
            return []
        return [self._paper(d) for d in data["data"] if d.get("title")]

    def _paper(self, d: dict) -> Paper:
        ext = d.get("externalIds") or {}
        return Paper(title=d.get("title", ""),
                     authors=[a.get("name", "") for a in (d.get("authors") or [])],
                     year=d.get("year"), venue=d.get("venue") or None,
                     abstract=d.get("abstract"), doi=ext.get("DOI"), arxiv_id=ext.get("ArXiv"),
                     url=d.get("url"), citation_count=d.get("citationCount"),
                     source="semanticscholar", external_ids=ext, paper_id=d.get("paperId"))


class ArxivAPI(_Client):
    name = "arxiv"
    min_interval = 3.0   # arXiv asks for one request every 3 seconds
    NS = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}

    def search(self, query: str, limit: int = 20) -> list[Paper]:
        """Keyword search.

        The terms are AND-ed rather than sent as one quoted phrase: arXiv treats a quoted string as an
        exact phrase, and a multi-word research query almost never occurs verbatim, so phrase search
        silently returns nothing and removes arXiv from the result set altogether. Verified against the
        live API: the phrase form returned 0 entries for a query where the AND form returned 5.
        """
        terms = [t for t in re.split(r"[^A-Za-z0-9]+", query[:300]) if len(t) > 2][:12]
        if not terms:
            return []
        sq = "+AND+".join("all:" + urllib.parse.quote(t) for t in terms)
        return self._parse(self._get(f"https://export.arxiv.org/api/query?search_query={sq}"
                                     f"&max_results={limit}", "search"))

    def by_title(self, title: str, limit: int = 5) -> list[Paper]:
        clean = re.sub(r'[:"]', " ", title)
        url = ("https://export.arxiv.org/api/query?search_query=ti:"
               + urllib.parse.quote(f'"{clean[:300]}"') + f"&max_results={limit}")
        return self._parse(self._get(url, "title"))

    def _parse(self, text: str | None) -> list[Paper]:
        if not text:
            return []
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            return []
        out = []
        for e in root.findall("a:entry", self.NS):
            title = " ".join((e.findtext("a:title", default="", namespaces=self.NS) or "").split())
            if not title:
                continue
            aid = (e.findtext("a:id", default="", namespaces=self.NS) or "").split("/abs/")[-1]
            journal = e.findtext("x:journal_ref", default=None, namespaces=self.NS)
            comment = e.findtext("x:comment", default=None, namespaces=self.NS)
            published = e.findtext("a:published", default="", namespaces=self.NS) or ""
            out.append(Paper(
                title=title,
                authors=[a.findtext("a:name", default="", namespaces=self.NS)
                         for a in e.findall("a:author", self.NS)],
                year=int(published[:4]) if published[:4].isdigit() else None,
                venue=journal or (comment if comment and "accept" in comment.lower() else None),
                abstract=" ".join((e.findtext("a:summary", default="", namespaces=self.NS) or "").split()),
                arxiv_id=aid, url=f"https://arxiv.org/abs/{aid}", source="arxiv",
                external_ids={"ArXiv": aid.split("v")[0]}))
        return out

    def fulltext(self, arxiv_id: str) -> tuple[str | None, str]:
        """Best-effort full text from the arXiv HTML rendering. Returns (text, source_label)."""
        base = arxiv_id.split("v")[0]
        html = self._get(f"https://arxiv.org/html/{base}", "html")
        if not html or "<html" not in html.lower():
            return None, "none"
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = " ".join(text.replace("&nbsp;", " ").split())
        return (text, "arxiv_html") if len(text) > 2000 else (None, "none")


class OpenAlex(_Client):
    name = "openalex"
    min_interval = 1.0

    def _headers(self) -> dict:
        h = super()._headers()
        if os.environ.get("OPENALEX_MAILTO"):
            h["User-Agent"] = f"{USER_AGENT} mailto:{os.environ['OPENALEX_MAILTO']}"
        return h

    @staticmethod
    def _abstract(w: dict) -> str | None:
        """Rebuild the abstract from OpenAlex's inverted index.

        OpenAlex stores abstracts as {word: [positions]} rather than as text. Without this the records
        come back with no abstract, and the reader agent then has nothing to extract from and skips the
        paper silently, which quietly removes every OpenAlex-only paper from the review.
        """
        inv = w.get("abstract_inverted_index")
        if not inv:
            return None
        positions: list[tuple[int, str]] = []
        for word, idxs in inv.items():
            positions.extend((i, word) for i in idxs or [])
        if not positions:
            return None
        positions.sort()
        return " ".join(word for _, word in positions) or None

    def search(self, query: str, limit: int = 20) -> list[Paper]:
        url = ("https://api.openalex.org/works?search=" + urllib.parse.quote(query[:350])
               + f"&per-page={limit}"
               + "&select=id,doi,title,publication_year,authorships,primary_location,cited_by_count,ids,"
                 "abstract_inverted_index")
        text = self._get(url, "search")
        if not text:
            return []
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return []
        out = []
        for w in data.get("results", []):
            if not w.get("title"):
                continue
            loc = w.get("primary_location") or {}
            src = (loc.get("source") or {}).get("display_name")
            doi = (w.get("doi") or "").replace("https://doi.org/", "") or None
            out.append(Paper(title=w["title"],
                             authors=[(a.get("author") or {}).get("display_name", "")
                                      for a in (w.get("authorships") or [])],
                             year=w.get("publication_year"), venue=src, doi=doi,
                             abstract=self._abstract(w),
                             url=w.get("id"), citation_count=w.get("cited_by_count"),
                             source="openalex", external_ids=w.get("ids") or {}))
        return out


class Sources:
    """All three APIs together, with deduplication by DOI / arXiv id / normalized title."""

    def __init__(self, cache_dir: str | Path, trace=None, enable: tuple[str, ...] = ("semanticscholar", "arxiv", "openalex")):
        self.trace = trace
        self.clients: dict[str, _Client] = {}
        if "semanticscholar" in enable:
            self.clients["semanticscholar"] = SemanticScholar(cache_dir, trace)
        if "arxiv" in enable:
            self.clients["arxiv"] = ArxivAPI(cache_dir, trace)
        if "openalex" in enable:
            self.clients["openalex"] = OpenAlex(cache_dir, trace)

    def search(self, query: str, limit: int = 20) -> list[Paper]:
        found: list[Paper] = []
        per_source: dict[str, int] = {}
        for name, client in self.clients.items():
            hits = client.search(query, limit)
            per_source[name] = len(hits)
            found += hits
        if self.trace:
            self.trace.record("retriever", "search", {"query": query},
                              {"per_source": per_source, "total": len(found),
                               "disabled_sources": {n: c.disabled_reason for n, c in self.clients.items()
                                                    if c.disabled_reason}})
        return found

    def status(self) -> dict:
        """Which sources answered and which gave up, for the run summary."""
        return {n: (c.disabled_reason or "ok") for n, c in self.clients.items()}

    def verify_title(self, title: str, authors: list[str] | None = None) -> tuple[bool, Paper | None, str]:
        """Does a paper with this title exist in any source, and do its authors match?

        Returns (exists_and_matches, the matched record, a reason string). This is the external existence
        check the verifier agent uses; no model is involved in the decision.
        """
        target = norm_title(title)
        if len(target) < 10:
            return False, None, "title too short to verify"
        for name, client in self.clients.items():
            hits = client.by_title(title) if isinstance(client, ArxivAPI) else client.search(title, limit=5)
            for p in hits:
                cand = norm_title(p.title)
                if cand == target or (len(target) > 30 and (cand.startswith(target[:40])
                                                            or target.startswith(cand[:40]))):
                    if not authors:
                        return True, p, f"title found in {name}"
                    want = {norm_author(a) for a in authors if norm_author(a)}
                    have = {norm_author(a) for a in p.authors if norm_author(a)}
                    if want & have:
                        return True, p, f"title and author(s) matched in {name}"
                    return False, p, f"title found in {name} but no author overlap ({sorted(want)} vs {sorted(have)})"
        return False, None, "no source returned a matching title"


def dedupe(papers: list[Paper]) -> list[Paper]:
    """One record per work, preferring the entry with an abstract, then the richer metadata."""
    best: dict[str, Paper] = {}
    for p in papers:
        k = p.key
        cur = best.get(k)
        if cur is None:
            best[k] = p
            continue
        score = (bool(p.abstract), bool(p.venue), bool(p.doi), p.citation_count or 0)
        cur_score = (bool(cur.abstract), bool(cur.venue), bool(cur.doi), cur.citation_count or 0)
        if score > cur_score:
            merged = p
            merged.abstract = p.abstract or cur.abstract
            merged.venue = p.venue or cur.venue
            merged.doi = p.doi or cur.doi
            merged.arxiv_id = p.arxiv_id or cur.arxiv_id
            best[k] = merged
        else:
            cur.abstract = cur.abstract or p.abstract
            cur.venue = cur.venue or p.venue
            cur.doi = cur.doi or p.doi
            cur.arxiv_id = cur.arxiv_id or p.arxiv_id
    return list(best.values())
