"""
Web scraping tools using Playwright (for JS-heavy sites) and
Apify actors for large-scale crawling.
"""

from __future__ import annotations

import asyncio
import re
import structlog
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings

log = structlog.get_logger()


class WebScraper:
    """Lightweight async HTTP scraper with BeautifulSoup parsing."""

    def __init__(self):
        self._client = httpx.AsyncClient(
            timeout=30,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (compatible; GTMBot/1.0; "
                    "+https://gtm-machine.io/bot)"
                )
            },
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def fetch_html(self, url: str) -> str:
        """Fetch raw HTML from a URL."""
        resp = await self._client.get(url)
        resp.raise_for_status()
        return resp.text

    async def fetch_text(self, url: str) -> str:
        """Fetch and extract clean text from a URL."""
        html = await self.fetch_html(url)
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return soup.get_text(separator="\n", strip=True)

    async def fetch_meta(self, url: str) -> dict[str, str]:
        """Extract title, description, and OG tags."""
        html = await self.fetch_html(url)
        soup = BeautifulSoup(html, "html.parser")
        meta: dict[str, str] = {}

        if soup.title:
            meta["title"] = soup.title.string or ""

        for tag in soup.find_all("meta"):
            name = tag.get("name") or tag.get("property") or ""
            content = tag.get("content") or ""
            if name in ("description", "og:description", "og:title", "twitter:description"):
                meta[name] = content

        return meta

    async def find_links(self, url: str, same_domain: bool = True) -> list[str]:
        """Return all links on a page, optionally filtered to same domain."""
        html = await self.fetch_html(url)
        soup = BeautifulSoup(html, "html.parser")
        base_domain = urlparse(url).netloc
        links = []
        for a in soup.find_all("a", href=True):
            href = urljoin(url, a["href"])
            if not same_domain or urlparse(href).netloc == base_domain:
                links.append(href)
        return list(set(links))

    async def close(self):
        await self._client.aclose()


class ApifyClient:
    """
    Wrapper for Apify actors used in large-scale scraping:
    - LinkedIn profile/company scraping
    - Google News scraping
    - G2 review scraping
    - Job posting scraping
    """

    BASE_URL = "https://api.apify.com/v2"

    def __init__(self):
        self.token = settings.apify.api_token
        self._client = httpx.AsyncClient(timeout=120)

    async def _run_actor(
        self, actor_id: str, input_data: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Start an actor run and poll until completion, returning results."""
        # Start run
        resp = await self._client.post(
            f"{self.BASE_URL}/acts/{actor_id}/runs",
            params={"token": self.token},
            json=input_data,
        )
        resp.raise_for_status()
        run_id = resp.json()["data"]["id"]
        dataset_id = resp.json()["data"]["defaultDatasetId"]

        # Poll for completion
        for _ in range(60):
            await asyncio.sleep(5)
            status_resp = await self._client.get(
                f"{self.BASE_URL}/actor-runs/{run_id}",
                params={"token": self.token},
            )
            status = status_resp.json()["data"]["status"]
            if status == "SUCCEEDED":
                break
            if status in ("FAILED", "ABORTED", "TIMED-OUT"):
                raise RuntimeError(f"Apify actor {actor_id} failed: {status}")

        # Fetch results
        items_resp = await self._client.get(
            f"{self.BASE_URL}/datasets/{dataset_id}/items",
            params={"token": self.token, "format": "json"},
        )
        items_resp.raise_for_status()
        return items_resp.json()

    async def scrape_linkedin_company(self, company_url: str) -> dict[str, Any]:
        """Use Apify LinkedIn company scraper."""
        results = await self._run_actor(
            "curious_coder/linkedin-company-scraper",
            {"startUrls": [{"url": company_url}]},
        )
        return results[0] if results else {}

    async def scrape_linkedin_jobs(
        self, company_name: str, keywords: list[str]
    ) -> list[dict[str, Any]]:
        """Scrape job postings to detect buying signals."""
        return await self._run_actor(
            "curious_coder/linkedin-jobs-scraper",
            {
                "queries": [f"{company_name} {' '.join(keywords)}"],
                "maxResults": 20,
            },
        )

    async def scrape_g2_reviews(self, product_slug: str) -> list[dict[str, Any]]:
        """Scrape G2 reviews for competitor intelligence."""
        return await self._run_actor(
            "apify/web-scraper",
            {
                "startUrls": [
                    {"url": f"https://www.g2.com/products/{product_slug}/reviews"}
                ],
                "pageFunction": """
                async function pageFunction(context) {
                    const reviews = document.querySelectorAll('[data-test="review-card"]');
                    return Array.from(reviews).map(r => ({
                        rating: r.querySelector('[data-test="rating"]')?.textContent,
                        title: r.querySelector('[data-test="review-title"]')?.textContent,
                        body: r.querySelector('[data-test="review-body"]')?.textContent,
                        pros: r.querySelector('[data-test="pros"]')?.textContent,
                        cons: r.querySelector('[data-test="cons"]')?.textContent,
                    }));
                }
                """,
            },
        )

    async def scrape_news(self, query: str, max_results: int = 10) -> list[dict[str, Any]]:
        """Search Google News for a query."""
        return await self._run_actor(
            "apify/google-news-scraper",
            {"queries": [query], "maxResultsPerQuery": max_results},
        )

    async def close(self):
        await self._client.aclose()


class RSSFeedReader:
    """Read RSS/Atom feeds for news and blog monitoring."""

    async def fetch_feed(self, feed_url: str) -> list[dict[str, Any]]:
        import feedparser
        import asyncio

        loop = asyncio.get_event_loop()
        feed = await loop.run_in_executor(None, feedparser.parse, feed_url)
        entries = []
        for entry in feed.entries[:20]:
            entries.append({
                "title": entry.get("title", ""),
                "summary": entry.get("summary", ""),
                "link": entry.get("link", ""),
                "published": entry.get("published", ""),
            })
        return entries


# Singletons
scraper = WebScraper()
apify = ApifyClient()
rss = RSSFeedReader()
