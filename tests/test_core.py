import tempfile
import unittest
from pathlib import Path

from research_box.core import (
    Article,
    SearchResult,
    build_research_note,
    build_saved_note,
    extract_article_from_html,
    extract_search_results,
    keyword_candidates,
    note_path,
)


class CoreTests(unittest.TestCase):
    def test_extract_article_from_html_keeps_title_and_main_text(self):
        html = """
        <html>
          <head><title>Useful AI Evaluation Guide</title></head>
          <body>
            <nav>Home Pricing Login</nav>
            <article>
              <h1>Useful AI Evaluation Guide</h1>
              <p>Agent evaluation needs task suites, clear rubrics, and reviewable traces.</p>
              <p>Teams should compare quality, latency, cost, and citation accuracy.</p>
            </article>
            <script>alert("noise")</script>
          </body>
        </html>
        """

        article = extract_article_from_html(html, "https://example.com/guide")

        self.assertEqual(article.title, "Useful AI Evaluation Guide")
        self.assertIn("Agent evaluation needs task suites", article.text)
        self.assertIn("citation accuracy", article.text)
        self.assertNotIn("alert", article.text)
        self.assertNotIn("Home Pricing Login", article.text)

    def test_keyword_candidates_prefers_repeated_meaningful_words(self):
        text = "Agent evaluation uses rubrics. Evaluation traces help agent teams compare quality."

        self.assertEqual(
            keyword_candidates(text, limit=4),
            ["evaluation", "agent", "rubrics", "traces"],
        )

    def test_build_saved_note_contains_metadata_and_sections(self):
        article = Article(
            url="https://example.com/guide",
            title="Useful AI Evaluation Guide",
            text=(
                "Agent evaluation needs task suites, clear rubrics, and reviewable traces. "
                "Teams should compare quality, latency, cost, and citation accuracy."
            ),
        )

        note = build_saved_note(article, saved_at="2026-08-19T05:00:00+09:00")

        self.assertIn("title: Useful AI Evaluation Guide", note)
        self.assertIn("url: https://example.com/guide", note)
        self.assertIn("type: saved_url", note)
        self.assertIn("## 핵심 요약", note)
        self.assertIn("## 왜 볼 가치가 있는가", note)

    def test_note_path_creates_date_prefixed_slug(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = note_path(Path(tmp), "saved", "Useful AI Evaluation Guide", "2026-08-19T05:00:00+09:00")

        self.assertEqual(path.name, "2026-08-19-useful-ai-evaluation-guide.md")
        self.assertEqual(path.parent.name, "saved")

    def test_extract_search_results_from_duckduckgo_html(self):
        html = """
        <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fone">First Result</a>
        <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Ftwo">Second Result</a>
        """

        results = extract_search_results(html, limit=2)

        self.assertEqual(
            results,
            [
                SearchResult(title="First Result", url="https://example.com/one"),
                SearchResult(title="Second Result", url="https://example.com/two"),
            ],
        )

    def test_build_research_note_tracks_sources(self):
        articles = [
            Article(
                url="https://example.com/one",
                title="First Result",
                text="AI agent evaluation uses scenario tests and human review rubrics.",
            ),
            Article(
                url="https://example.com/two",
                title="Second Result",
                text="Reliable evaluations compare success rate, latency, cost, and failures.",
            ),
        ]

        note = build_research_note(
            "AI agent evaluation 방법론",
            [
                SearchResult(title="First Result", url="https://example.com/one"),
                SearchResult(title="Second Result", url="https://example.com/two"),
            ],
            articles,
            saved_at="2026-08-19T05:00:00+09:00",
        )

        self.assertIn("topic: AI agent evaluation 방법론", note)
        self.assertIn("## 종합 요약", note)
        self.assertIn("https://example.com/one", note)
        self.assertIn("https://example.com/two", note)


if __name__ == "__main__":
    unittest.main()
