from __future__ import annotations

import argparse
import html
import re
import textwrap
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path


STOPWORDS = {
    "about",
    "after",
    "again",
    "also",
    "and",
    "are",
    "because",
    "been",
    "but",
    "can",
    "for",
    "from",
    "have",
    "into",
    "that",
    "the",
    "their",
    "then",
    "there",
    "these",
    "they",
    "this",
    "uses",
    "with",
    "you",
    "your",
    "것",
    "그리고",
    "대한",
    "에서",
    "으로",
    "하는",
}


@dataclass(frozen=True)
class Article:
    url: str
    title: str
    text: str


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str


class ArticleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title_parts: list[str] = []
        self.body_parts: list[str] = []
        self.stack: list[str] = []
        self.skip_depth = 0
        self.in_title = False
        self.content_score = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        self.stack.append(tag)
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header", "aside"}:
            self.skip_depth += 1
        if tag == "title":
            self.in_title = True
        if tag in {"article", "main"}:
            self.content_score += 2
        if tag in {"p", "li", "h1", "h2", "h3", "br"}:
            self.body_parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header", "aside"} and self.skip_depth:
            self.skip_depth -= 1
        if tag == "title":
            self.in_title = False
        if tag in {"article", "main"} and self.content_score:
            self.content_score -= 2
        if self.stack:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        cleaned = " ".join(html.unescape(data).split())
        if not cleaned:
            return
        if self.in_title:
            self.title_parts.append(cleaned)
            return
        if self.skip_depth:
            return
        current = self.stack[-1] if self.stack else ""
        if current in {"p", "li", "h1", "h2", "h3"} or self.content_score:
            self.body_parts.append(cleaned)


def extract_article_from_html(raw_html: str, url: str) -> Article:
    parser = ArticleParser()
    parser.feed(raw_html)
    title = clean_text(" ".join(parser.title_parts)) or urllib.parse.urlparse(url).netloc or "Untitled"
    text = clean_text(" ".join(parser.body_parts))
    return Article(url=url, title=title, text=text)


def clean_text(value: str) -> str:
    value = re.sub(r"\s*\n\s*", "\n", value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def keyword_candidates(text: str, limit: int = 8) -> list[str]:
    words = re.findall(r"[A-Za-z가-힣][A-Za-z가-힣0-9_-]{2,}", text.lower())
    filtered = [word for word in words if word not in STOPWORDS]
    counts = Counter(filtered)
    positions: dict[str, list[int]] = {}
    for index, word in enumerate(filtered):
        positions.setdefault(word, []).append(index)

    def rank(item: tuple[str, int]) -> tuple[int, int, int, str]:
        word, count = item
        seen_at = positions[word]
        repeated_at = seen_at[1] if len(seen_at) > 1 else seen_at[0] + 1000
        return (-count, repeated_at, seen_at[0], word)

    ranked = sorted(counts.items(), key=rank)
    return [word for word, _ in ranked[:limit]]


def summarize_text(text: str, max_sentences: int = 3) -> str:
    sentences = split_sentences(text)
    selected = sentences[:max_sentences] if sentences else [text[:260]]
    return " ".join(selected).strip()


def split_sentences(text: str) -> list[str]:
    candidates = re.split(r"(?<=[.!?。！？])\s+|\n+", clean_text(text))
    return [candidate.strip() for candidate in candidates if len(candidate.strip()) > 20]


def bullet_points(text: str, limit: int = 5) -> list[str]:
    sentences = split_sentences(text)
    return sentences[:limit] or ([text[:180].strip()] if text.strip() else [])


def yaml_scalar(value: str) -> str:
    value = value.replace("\n", " ").strip()
    if not value:
        return '""'
    if re.search(r"(^[-?:]\s)|[#\[\]{},&*?!|>'\"%@`]", value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def yaml_list(values: list[str]) -> str:
    if not values:
        return "[]"
    return "[" + ", ".join(yaml_scalar(value) for value in values) + "]"


def build_saved_note(article: Article, saved_at: str | None = None) -> str:
    saved_at = saved_at or now_iso()
    keywords = keyword_candidates(article.text)
    summary = summarize_text(article.text)
    points = bullet_points(article.text)
    value = build_value_sentence(article, keywords)
    body_excerpt = article.text[:4000].strip()

    return "\n".join(
        [
            "---",
            f"title: {yaml_scalar(article.title)}",
            f"url: {yaml_scalar(article.url)}",
            f"saved_at: {yaml_scalar(saved_at)}",
            "type: saved_url",
            f"keywords: {yaml_list(keywords)}",
            "---",
            "",
            f"# {article.title}",
            "",
            "## 핵심 요약",
            "",
            summary or "본문을 충분히 추출하지 못했습니다. 원본 URL을 직접 확인하세요.",
            "",
            "## 핵심 포인트",
            "",
            *[f"- {point}" for point in points],
            "",
            "## 왜 볼 가치가 있는가",
            "",
            value,
            "",
            "## 원문 일부",
            "",
            body_excerpt,
            "",
            "## 원본",
            "",
            article.url,
            "",
        ]
    )


def build_value_sentence(article: Article, keywords: list[str]) -> str:
    if keywords:
        return f"{', '.join(keywords[:4])}와 관련된 핵심 내용을 빠르게 재검토할 수 있는 자료입니다."
    if article.text:
        return "나중에 다시 확인할 수 있도록 핵심 문맥을 보존해 둘 가치가 있는 자료입니다."
    return "본문 추출이 제한적이어서 원본 확인이 필요하지만, URL 자체를 보존할 가치가 있습니다."


def note_path(root: Path, category: str, title: str, saved_at: str | None = None) -> Path:
    saved_at = saved_at or now_iso()
    date = saved_at[:10]
    slug = slugify(title) or "untitled"
    return root / category / f"{date}-{slug}.md"


def slugify(value: str, max_length: int = 70) -> str:
    slug = re.sub(r"[^A-Za-z0-9가-힣]+", "-", value.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:max_length].strip("-")


def save_note(root: Path, category: str, title: str, content: str, saved_at: str | None = None) -> Path:
    path = note_path(root, category, title, saved_at)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        stem = path.stem
        suffix = path.suffix
        counter = 2
        while path.exists():
            path = path.with_name(f"{stem}-{counter}{suffix}")
            counter += 1
    path.write_text(content, encoding="utf-8")
    return path


def fetch_text(url: str, timeout: int = 15) -> str:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "research-box/0.1 (+https://local)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def extract_search_results(raw_html: str, limit: int = 5) -> list[SearchResult]:
    links = re.findall(r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', raw_html, re.I | re.S)
    results: list[SearchResult] = []
    seen: set[str] = set()
    for href, label in links:
        url = unwrap_duckduckgo_url(html.unescape(href))
        title = clean_text(re.sub(r"<[^>]+>", "", html.unescape(label)))
        if not url.startswith(("http://", "https://")) or url in seen:
            continue
        seen.add(url)
        results.append(SearchResult(title=title or url, url=url))
        if len(results) >= limit:
            break
    return results


def unwrap_duckduckgo_url(url: str) -> str:
    if url.startswith("//"):
        url = "https:" + url
    parsed = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qs(parsed.query)
    if "uddg" in query and query["uddg"]:
        return query["uddg"][0]
    return url


def search_web(topic: str, limit: int = 5) -> list[SearchResult]:
    query = urllib.parse.urlencode({"q": topic})
    raw_html = fetch_text(f"https://duckduckgo.com/html/?{query}")
    return extract_search_results(raw_html, limit=limit)


def build_research_note(
    topic: str,
    results: list[SearchResult],
    articles: list[Article],
    saved_at: str | None = None,
) -> str:
    saved_at = saved_at or now_iso()
    combined_text = " ".join(article.text for article in articles)
    keywords = keyword_candidates(topic + " " + combined_text)
    summary = summarize_text(combined_text, max_sentences=5)
    source_sections = []
    for article in articles:
        source_sections.extend(
            [
                f"### {article.title}",
                "",
                f"- URL: {article.url}",
                f"- 요약: {summarize_text(article.text, max_sentences=2) or '본문을 충분히 추출하지 못했습니다.'}",
                "",
            ]
        )
    if not source_sections:
        source_sections = ["검색 결과를 저장했지만 읽을 수 있는 본문을 가져오지 못했습니다.", ""]

    result_lines = [f"- [{result.title}]({result.url})" for result in results] or ["- 검색 결과 없음"]
    return "\n".join(
        [
            "---",
            f"title: {yaml_scalar(topic)}",
            f"topic: {yaml_scalar(topic)}",
            f"saved_at: {yaml_scalar(saved_at)}",
            "type: research_note",
            f"keywords: {yaml_list(keywords)}",
            "---",
            "",
            f"# {topic}",
            "",
            "## 종합 요약",
            "",
            summary or "검색 또는 본문 추출 결과가 부족합니다. 수동으로 좋은 URL을 찾아 `save`로 저장해보세요.",
            "",
            "## 참고한 검색 결과",
            "",
            *result_lines,
            "",
            "## 출처별 메모",
            "",
            *source_sections,
        ]
    )


def save_url(url: str, knowledge_root: Path) -> Path:
    raw_html = fetch_text(url)
    article = extract_article_from_html(raw_html, url)
    saved_at = now_iso()
    note = build_saved_note(article, saved_at=saved_at)
    return save_note(knowledge_root, "saved", article.title, note, saved_at=saved_at)


def research_topic(topic: str, knowledge_root: Path, limit: int = 3) -> Path:
    saved_at = now_iso()
    try:
        results = search_web(topic, limit=limit)
    except Exception as exc:  # noqa: BLE001 - CLI should save useful failure context.
        results = [SearchResult(title=f"검색 실패: {exc}", url="")]
    articles: list[Article] = []
    for result in results:
        if not result.url:
            continue
        try:
            articles.append(extract_article_from_html(fetch_text(result.url), result.url))
        except Exception:
            continue
    note = build_research_note(topic, results, articles, saved_at=saved_at)
    return save_note(knowledge_root, "research", topic, note, saved_at=saved_at)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="research-box",
        description="Save useful URLs and lightweight research notes into a local Markdown knowledge base.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(
            """
            Examples:
              python -m research_box save https://example.com/article
              python -m research_box research "AI agent evaluation 방법론"
            """
        ),
    )
    parser.add_argument("--knowledge-root", default="knowledge", help="Markdown knowledge base directory")
    subcommands = parser.add_subparsers(dest="command", required=True)

    save_parser = subcommands.add_parser("save", help="Save and summarize a URL")
    save_parser.add_argument("url")

    research_parser = subcommands.add_parser("research", help="Search the web and save a research note")
    research_parser.add_argument("topic")
    research_parser.add_argument("--limit", type=int, default=3, help="Number of search results to inspect")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.knowledge_root)
    if args.command == "save":
        path = save_url(args.url, root)
    elif args.command == "research":
        path = research_topic(args.topic, root, limit=args.limit)
    else:
        raise AssertionError(f"Unhandled command: {args.command}")
    print(f"Saved: {path}")
    return 0
