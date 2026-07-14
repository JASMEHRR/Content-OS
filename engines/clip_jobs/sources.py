"""Campaign sources for clip_jobs.

Source contract: fetch() returns a list of campaign dicts:
  {"id", "title", "rate", "budget", "url", "source"}

ContentRewardsSource scrapes contentrewards.com/discover (server-rendered,
verified in plan mode). The parser is heuristic — it anchors on the
"$X / 1K" rate strings — so markup drift degrades to an empty list, which the
engine reports as a broken source and falls back to clearly-marked mock data
(allowed by the build's exit criteria, logged in DECISIONS.md).

Whop and other marketplaces are future Source implementations (Whop needs a
headless browser; deliberately skipped, see plan Q9).
"""

from __future__ import annotations

import hashlib
import logging
import re

import httpx
from bs4 import BeautifulSoup

log = logging.getLogger("engine.clip_jobs")

RATE_RE = re.compile(r"\$[\d.,]+\s*/\s*1[Kk]|\$[\d.,]+\s*CPM", re.I)
MONEY_RE = re.compile(r"\$[\d,]+(?:\.\d+)?")


def _campaign_id(title: str, url: str) -> str:
    return hashlib.sha256(f"{title}|{url}".encode()).hexdigest()[:16]


class ContentRewardsSource:
    name = "contentrewards"
    url = "https://contentrewards.com/discover"

    def fetch(self) -> list[dict]:
        response = httpx.get(self.url, timeout=30, follow_redirects=True,
                             headers={"User-Agent": "Mozilla/5.0 (ContentOS clip-jobs)"})
        response.raise_for_status()
        return self.parse(response.text)

    # Campaign objects live in Next.js RSC flight payloads as escaped JSON:
    # \"title\":\"...\",\"totalBudget\":\"$$30,000\" ... \"whopProductRoute\":\"slug\"
    RSC_RE = re.compile(
        r'\\"title\\":\\"(?P<title>(?:[^"\\]|\\\\.)*?)\\",\\"totalBudget\\":\\"(?P<budget>[^"\\]*)\\"'
        r'(?:.{0,200}?\\"whopProductRoute\\":\\"(?P<route>[^"\\]*)\\")?'
    )

    def parse(self, html: str) -> list[dict]:
        return self.parse_rsc(html) or self.parse_dom(html)

    def parse_rsc(self, html: str) -> list[dict]:
        campaigns: list[dict] = []
        seen: set[str] = set()
        for m in self.RSC_RE.finditer(html):
            title = m.group("title").encode().decode("unicode_escape", errors="ignore")[:120]
            route = m.group("route") or ""
            url = f"https://whop.com/{route}" if route else self.url
            cid = _campaign_id(title, url)
            if cid in seen or not title:
                continue
            seen.add(cid)
            rate = RATE_RE.search(title)
            budget = m.group("budget").replace("$$", "$")
            campaigns.append({
                "id": cid, "title": title, "rate": rate.group(0) if rate else "",
                "budget": budget, "url": url, "source": self.name,
            })
        return campaigns

    def parse_dom(self, html: str) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        campaigns: list[dict] = []
        seen: set[str] = set()
        for rate_node in soup.find_all(string=RATE_RE):
            card = rate_node.find_parent("a") or rate_node.find_parent(
                lambda t: t.name in ("div", "li", "article") and len(t.get_text()) < 600
            )
            if card is None:
                continue
            text = " ".join(card.get_text(" ", strip=True).split())
            rate = RATE_RE.search(text).group(0)
            # title: longest line that isn't money/percent noise
            title = ""
            for candidate in card.stripped_strings:
                if not MONEY_RE.search(candidate) and "%" not in candidate \
                        and len(candidate) > len(title):
                    title = candidate
            if not title:
                continue
            budgets = [m for m in MONEY_RE.findall(text) if m not in rate]
            link = card.get("href") if card.name == "a" else None
            if not link:
                a = card.find("a", href=True)
                link = a["href"] if a else self.url
            if link.startswith("/"):
                link = "https://contentrewards.com" + link
            cid = _campaign_id(title, link)
            if cid in seen:
                continue
            seen.add(cid)
            campaigns.append({
                "id": cid, "title": title[:120], "rate": rate,
                "budget": max(budgets, key=lambda m: float(m.replace("$", "").replace(",", "")), default=""),
                "url": link, "source": self.name,
            })
        return campaigns


MOCK_CAMPAIGNS = [
    {"id": "mock-1", "title": "[MOCK] Streamer clipping campaign", "rate": "$2 / 1K",
     "budget": "$30,000", "url": "https://example.com/mock-1", "source": "mock"},
    {"id": "mock-2", "title": "[MOCK] Podcast highlights UGC", "rate": "$1.50 / 1K",
     "budget": "$250,000", "url": "https://example.com/mock-2", "source": "mock"},
]
