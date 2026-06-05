"""Replicate / Cog predictor that turns any public web page into clean text
or markdown using the Scrape.do scraping API.

This is an API-proxy model: it has no weights to load. Each prediction makes a
single request to https://api.scrape.do with the caller's own API token, so
billing and rate limits live on the caller's Scrape.do account.
"""

from cog import BasePredictor, Input, Secret
import requests


SCRAPEDO_ENDPOINT = "https://api.scrape.do/"


class Predictor(BasePredictor):
    def setup(self) -> None:
        # Nothing to load; reuse a single HTTP session across predictions.
        self.session = requests.Session()

    def predict(
        self,
        url: str = Input(
            description="Public web page URL to fetch (e.g. https://example.com/page).",
        ),
        api_token: Secret = Input(
            description="Your Scrape.do API token. Get a free one (1,000 credits) at scrape.do/register.",
        ),
        output_format: str = Input(
            description="Response format. 'markdown' is clean and LLM-friendly; 'raw' returns the original HTML.",
            choices=["markdown", "raw"],
            default="markdown",
        ),
        render_js: bool = Input(
            description="Render JavaScript with a headless browser. Enable for dynamic / JS-heavy sites.",
            default=False,
        ),
        super_proxy: bool = Input(
            description="Use residential & mobile proxies for higher success against strong anti-bot protection.",
            default=False,
        ),
        geo_code: str = Input(
            description="Two-letter proxy country code, e.g. 'us', 'uk', 'de'. Leave empty for default.",
            default="",
        ),
    ) -> str:
        """Fetch the page through Scrape.do and return the extracted content."""

        params = {
            "token": api_token.get_secret_value(),
            "url": url,
            "output": output_format,
        }
        if render_js:
            params["render"] = "true"
        if super_proxy:
            params["super"] = "true"
        if geo_code.strip():
            params["geoCode"] = geo_code.strip().lower()

        # `requests` URL-encodes the target url automatically when passed via params.
        resp = self.session.get(SCRAPEDO_ENDPOINT, params=params, timeout=120)

        if resp.status_code != 200:
            raise RuntimeError(
                f"Scrape.do returned HTTP {resp.status_code}. "
                "Try enabling render_js or super_proxy, pick a geo_code, "
                "or check your token / remaining credits. "
                f"Body (truncated): {resp.text[:500]}"
            )

        text = resp.text
        # Scrape.do treats <100 chars as a likely block / error page.
        if len(text.strip()) < 100:
            raise RuntimeError(
                "Got a suspiciously short response (likely blocked). "
                "Retry with super_proxy=true and/or render_js=true."
            )

        return text
