from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus, urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from app.config.settings import Settings
from app.models.project import ContentProject

USER_AGENT = "ShortFormContentEngine/1.0 (+https://127.0.0.1)"
STOPWORDS = {
    "the",
    "and",
    "that",
    "this",
    "with",
    "from",
    "into",
    "your",
    "about",
    "what",
    "when",
    "then",
    "them",
    "they",
    "for",
    "have",
    "want",
    "will",
    "just",
    "make",
    "making",
    "create",
    "created",
    "project",
    "projects",
    "ready",
    "review",
    "publishing",
    "auto",
    "video",
    "videos",
    "short",
    "shorts",
    "content",
    "studio",
    "mode",
}


class TrendResearchService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def refresh_project_research(self, project: ContentProject) -> dict[str, Any]:
        queries = self._derive_queries(project)
        collected = self._collect_public_signals(queries)
        if isinstance(collected, tuple) and len(collected) == 2:
            signals, provider_metadata = collected
        else:
            signals = collected if isinstance(collected, list) else []
            provider_metadata = {
                "provider": "fallback_direct",
                "status": "ready" if signals else "empty",
                "base_url": None,
            }
        payload = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "queries": queries,
            "signal_count": len(signals),
            "sources": sorted({str(item.get("source") or "web") for item in signals}) if signals else [],
            "signals": signals,
            "provider": provider_metadata.get("provider"),
            "provider_status": provider_metadata.get("status"),
            "provider_url": provider_metadata.get("base_url"),
            "summary": self._summarize_signals(project, signals, provider_metadata),
            "status": "ready" if signals else "empty",
        }
        project.recipe_profile.model_defaults["trend_research"] = payload
        return payload

    def _derive_queries(self, project: ContentProject) -> list[str]:
        trend_focus = getattr(project.config, "trend_focus", None)
        seed_parts: list[str] = []
        if isinstance(trend_focus, str) and trend_focus.strip():
            seed_parts.append(trend_focus)
        seed_parts.append(project.recipe_profile.master_brief)
        seed_parts.extend(project.recipe_profile.reference_urls)
        seed_parts.append(project.name)
        seed_text = " ".join(part for part in seed_parts if isinstance(part, str) and part.strip())
        tokens = []
        for raw in seed_text.replace("\n", " ").split(" "):
            token = "".join(character for character in raw.lower() if character.isalnum() or character in {"-", "_"})
            if len(token) < 3 or token in STOPWORDS:
                continue
            tokens.append(token)

        unique_tokens: list[str] = []
        for token in tokens:
            if token not in unique_tokens:
                unique_tokens.append(token)

        queries: list[str] = []
        if unique_tokens:
            queries.append(" ".join(unique_tokens[:4]))
        if len(unique_tokens) >= 8:
            queries.append(" ".join(unique_tokens[4:8]))
        project_name = " ".join(part for part in project.name.strip().split() if part).strip()
        if project_name:
            queries.append(project_name)

        compacted: list[str] = []
        for query in queries:
            normalized = " ".join(part for part in str(query).split() if part).strip()
            if normalized and normalized not in compacted:
                compacted.append(normalized)
        return compacted[:3] or [project.name.strip() or "short form trends"]

    def _collect_public_signals(self, queries: list[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        if self.settings.searxng_base_url:
            searxng_signals, searxng_meta = self._collect_searxng_signals(queries)
            if searxng_signals:
                return searxng_signals, searxng_meta

        signals: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        collectors = (
            self._fetch_reddit_signals,
            self._fetch_google_news_signals,
            self._fetch_hacker_news_signals,
        )
        for query in queries:
            for collector in collectors:
                for item in collector(query):
                    key = f"{item.get('source')}::{item.get('url') or item.get('title')}"
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    signals.append(item)
        return signals[:12], {
            "provider": "fallback_direct",
            "status": "fallback_direct",
            "base_url": None,
        }

    def _collect_searxng_signals(self, queries: list[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        base_url = str(self.settings.searxng_base_url or "").rstrip("/")
        if not base_url:
            return [], {"provider": "searxng", "status": "disabled", "base_url": None}

        signals: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        for query in queries[:3]:
            for searx_query in self._build_searxng_queries(query):
                for item in self._fetch_searxng_signals(searx_query, query):
                    key = f"{item.get('source')}::{item.get('url') or item.get('title')}"
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    signals.append(item)
                    if len(signals) >= 12:
                        return signals[:12], {
                            "provider": "searxng",
                            "status": "ready",
                            "base_url": base_url,
                        }
        return signals[:12], {
            "provider": "searxng",
            "status": "ready" if signals else "unavailable",
            "base_url": base_url,
        }

    def _build_searxng_queries(self, query: str) -> list[str]:
        variants = [
            query,
            f"{query} creator trends",
            f"{query} viral clips",
            f"{query} reddit discussion",
            f"{query} youtube",
        ]
        deduped: list[str] = []
        for variant in variants:
            normalized = " ".join(str(variant).split()).strip()
            if normalized and normalized not in deduped:
                deduped.append(normalized)
        return deduped[:3]

    def _fetch_searxng_signals(self, search_query: str, original_query: str) -> list[dict[str, Any]]:
        base_url = str(self.settings.searxng_base_url or "").rstrip("/")
        endpoint = f"{base_url}/search?q={quote_plus(search_query)}&format=json&safesearch=0"
        payload = self._fetch_json(endpoint, timeout=self.settings.searxng_timeout_seconds)
        results = payload.get("results", []) if isinstance(payload, dict) else []
        signals: list[dict[str, Any]] = []
        for result in results[:6]:
            if not isinstance(result, dict):
                continue
            title = str(result.get("title") or "").strip()
            url = str(result.get("url") or "").strip()
            if not title or not url:
                continue
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            source = self._source_for_domain(domain)
            engines = result.get("engines")
            engine_label = ",".join(engines) if isinstance(engines, list) else str(result.get("engine") or "")
            published_at = result.get("publishedDate") or result.get("published_date")
            signals.append(
                {
                    "source": source,
                    "query": original_query,
                    "search_query": search_query,
                    "title": title,
                    "url": url,
                    "snippet": str(result.get("content") or result.get("snippet") or "").strip()[:280],
                    "score": int(result.get("score") or 0),
                    "engine": engine_label,
                    "domain": domain,
                    "published_at": published_at,
                }
            )
        return signals

    def _source_for_domain(self, domain: str) -> str:
        if "reddit." in domain:
            return "reddit"
        if "news.ycombinator.com" in domain or "ycombinator.com" in domain:
            return "hacker_news"
        if "youtube.com" in domain or "youtu.be" in domain:
            return "youtube"
        if "news.google.com" in domain:
            return "google_news"
        if "x.com" in domain or "twitter.com" in domain:
            return "x"
        if "tiktok.com" in domain:
            return "tiktok"
        return "web"

    def _fetch_reddit_signals(self, query: str) -> list[dict[str, Any]]:
        endpoint = f"https://www.reddit.com/search.json?q={quote_plus(query)}&sort=top&t=week&limit=4"
        payload = self._fetch_json(endpoint)
        children = payload.get("data", {}).get("children", []) if isinstance(payload, dict) else []
        signals: list[dict[str, Any]] = []
        for child in children:
            data = child.get("data") if isinstance(child, dict) else None
            if not isinstance(data, dict):
                continue
            title = str(data.get("title") or "").strip()
            permalink = str(data.get("permalink") or "").strip()
            if not title or not permalink:
                continue
            signals.append(
                {
                    "source": "reddit",
                    "query": query,
                    "title": title,
                    "url": f"https://www.reddit.com{permalink}",
                    "snippet": str(data.get("selftext") or "").strip()[:280],
                    "score": int(data.get("score") or 0),
                    "community": str(data.get("subreddit_name_prefixed") or "").strip(),
                }
            )
        return signals

    def _fetch_google_news_signals(self, query: str) -> list[dict[str, Any]]:
        endpoint = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
        xml_text = self._fetch_text(endpoint)
        if not xml_text:
            return []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []
        signals: list[dict[str, Any]] = []
        for item in root.findall(".//item")[:4]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            description = (item.findtext("description") or "").strip()
            if not title or not link:
                continue
            signals.append(
                {
                    "source": "google_news",
                    "query": query,
                    "title": title,
                    "url": link,
                    "snippet": description[:280],
                    "score": 0,
                }
            )
        return signals

    def _fetch_hacker_news_signals(self, query: str) -> list[dict[str, Any]]:
        endpoint = f"https://hn.algolia.com/api/v1/search?query={quote_plus(query)}&tags=story&hitsPerPage=4"
        payload = self._fetch_json(endpoint)
        hits = payload.get("hits", []) if isinstance(payload, dict) else []
        signals: list[dict[str, Any]] = []
        for hit in hits:
            if not isinstance(hit, dict):
                continue
            title = str(hit.get("title") or "").strip()
            url = str(hit.get("url") or "").strip()
            if not title or not url:
                continue
            signals.append(
                {
                    "source": "hacker_news",
                    "query": query,
                    "title": title,
                    "url": url,
                    "snippet": str(hit.get("story_text") or "").strip()[:280],
                    "score": int(hit.get("points") or 0),
                }
            )
        return signals

    def _fetch_json(self, url: str, *, timeout: int = 5) -> dict[str, Any]:
        text = self._fetch_text(url, timeout=timeout)
        if not text:
            return {}
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _fetch_text(self, url: str, *, timeout: int = 5) -> str:
        request = Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read().decode("utf-8", errors="ignore")
        except (HTTPError, URLError, TimeoutError, OSError):
            return ""

    def _summarize_signals(
        self,
        project: ContentProject,
        signals: list[dict[str, Any]],
        provider_metadata: dict[str, Any],
    ) -> str:
        provider = provider_metadata.get("provider") or "research"
        if not signals:
            if provider == "searxng":
                return (
                    f"No SearXNG research results were available for {project.name} right now. "
                    "Check that the local SearXNG instance is running and JSON search is enabled."
                )
            return (
                f"No live trend signals were available for {project.name} right now. "
                "Use the brief as the fallback until a trend scan succeeds."
            )
        lead_titles = [str(signal.get("title") or "").strip() for signal in signals[:3] if str(signal.get("title") or "").strip()]
        if not lead_titles:
            return f"Trend scan ran for {project.name}, but the returned signals were too thin to summarize cleanly."
        if provider == "searxng":
            return (
                f"SearXNG found {len(signals)} research signals across web, Reddit, news, and creator surfaces. "
                f"Top angles: {' | '.join(lead_titles)}"
            )
        return (
            f"Trend scan found {len(signals)} public signals across Reddit, Google News, and Hacker News. "
            f"Top angles: {' | '.join(lead_titles)}"
        )
