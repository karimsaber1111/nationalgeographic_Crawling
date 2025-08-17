import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from collections import Counter
import scrapy
from scrapy.crawler import CrawlerProcess
from scrapy.spiders import SitemapSpider


# ---------- Items ----------
class ArticleItem(scrapy.Item):
    page_url = scrapy.Field()
    title = scrapy.Field()
    category = scrapy.Field()
    content = scrapy.Field()
    keywords = scrapy.Field()


# ---------- Pipelines ----------
class MarkdownPipeline:
    """Writes a single Markdown file with all pages."""
    def open_spider(self, spider):
        self.file = open("output.md", "w", encoding="utf-8")
        self.file.write("# National Geographic Crawl\n\n---\n")

    def close_spider(self, spider):
        self.file.close()

    def process_item(self, item, spider):
        self.file.write(f"# {item.get('title') or 'Untitled'}\n\n")
        self.file.write(f"## Category: {item.get('category', 'Uncategorized')}\n\n")
        url = item.get("page_url", "")
        if url:
            self.file.write(f"URL: [{url}]({url})\n\n")
        content = (item.get("content") or "").strip()
        if content:
            self.file.write(content + "\n\n")
        self.file.write("---\n\n")
        return item


# ---------- Spider (Sitemap-driven) ----------
class NationalGeographicSpider(SitemapSpider):
    name = "national_geographic"
    allowed_domains = ["nationalgeographic.com", "www.nationalgeographic.com"]

    # Use the official sitemap index from robots.txt
    sitemap_urls = ["https://www.nationalgeographic.com/sitemaps/sitemap.xml"]

    # Follow all sub-sitemaps under /sitemaps/
    sitemap_follow = [r".*"]

    # Route ALL sitemap URLs to our parser
    sitemap_rules = [(r".*", "parse_page")]

    # Count processed pages
    page_count = 0

    # Stopwords for keyword extraction
    STOPWORDS = {
        "the","and","of","to","a","in","for","on","with","as","by","is","are","it",
        "this","that","from","at","an","be","or","was","were","but","if","into","their",
        "has","had","have","not","you","your","our","they","them","its","more","most",
        "can","will","would","about","over","also","than","which","when","who","what"
    }

    # Predefined categories + keywords
    CATEGORIES = {
        "Wildlife": ["animals", "wildlife", "nature", "zoo", "conservation"],
        "Science": ["science", "research", "experiment", "discovery", "astronomy", "physics", "biology"],
        "Culture": ["history", "culture", "society", "archaeology", "anthropology"],
        "Environment": ["climate", "environment", "earth", "planet", "sustainability"],
        "Events": ["tickets", "show", "event", "concert", "theater", "performance", "tickets for sale"],
        "Comedy": ["comedy", "stand-up", "humor", "funny", "mic drop", "comedy show"],
        "Music": ["concert", "music", "band", "performance", "album"],
    }

    # Crawl settings
    custom_settings = {
        "ROBOTSTXT_OBEY": True,
        "USER_AGENT": "Mozilla/5.0 (compatible; NatGeoResearchBot/1.0; +https://example.com/bot)",
        "CONCURRENT_REQUESTS": 8,
        "DOWNLOAD_DELAY": 0.5,
        "AUTOTHROTTLE_ENABLED": True,
        "AUTOTHROTTLE_START_DELAY": 1.0,
        "AUTOTHROTTLE_MAX_DELAY": 10.0,
        "LOG_LEVEL": "INFO",
        "LOGSTATS_INTERVAL": 30,
        # Outputs
        "FEEDS": {
            "items.json": {"format": "json", "encoding": "utf8", "overwrite": True, "indent": 2}
        },
        "ITEM_PIPELINES": {"__main__.MarkdownPipeline": 300},
        # >>> Runtime controls <<<
        "CLOSESPIDER_PAGECOUNT": 5000,          # stop after 5000 pages
        "DEPTH_LIMIT": 0,                       # unlimited depth (sitemaps mostly ignore depth)
        "JOBDIR": "crawls/natgeo_sitemap",      # NEW jobdir so it doesn't reuse old state
    }

    # Skip obvious non-HTML
    BAD_EXTENSIONS = (
        ".jpg",".jpeg",".png",".webp",".gif",".svg",
        ".css",".js",".pdf",".mp4",".zip",".mov",".webm",".avi",".mkv",".ico",
        ".woff",".woff2",".ttf",".eot"
    )

    # Common tracking params to drop (avoid dupes)
    DROP_QUERY_KEYS = {
        "utm_source","utm_medium","utm_campaign","utm_term","utm_content",
        "fbclid","gclid","ncid","cmpid","_hsmi","_hsenc","ref","share","rss"
    }

    def start_requests(self):
        # Extra logging so you can see the sitemap requests being scheduled
        for url in self.sitemap_urls:
            self.logger.info(f"Scheduling sitemap: {url}")
        return super().start_requests()

    def normalize_url(self, url: str) -> str:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https"):
            return url
        q = parse_qsl(parts.query, keep_blank_values=True)
        q = [(k, v) for (k, v) in q if k.lower() not in self.DROP_QUERY_KEYS]
        new_query = urlencode(q, doseq=True)
        return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, ""))

    def parse_page(self, response):
        # Ignore obvious non-HTML or weird responses
        ctype = response.headers.get("Content-Type", b"").decode().lower()
        if any(ext in response.url.lower() for ext in self.BAD_EXTENSIONS) or "text/html" not in ctype:
            return

        self.page_count += 1

        # -------- Title --------
        title = response.css("title::text").get()
        if title:
            title = title.strip()

        # -------- Content (try several selectors) --------
        content_selectors = [
            'article [data-testid="BodyText"]::text',
            "article p::text",
            "div.article-body p::text",
            "section.article-body p::text",
            "main p::text",
            "section p::text",
        ]
        content_chunks = []
        for sel in content_selectors:
            got = response.css(sel).getall()
            if got:
                content_chunks = got
                break
        content_text = " ".join([c.strip() for c in content_chunks if c.strip()]) or "No content available"

        # -------- Category + Keywords --------
        category = self.categorize_content(content_text)
        keywords = self.extract_keywords(content_text)

        # -------- Yield item --------
        yield ArticleItem(
            page_url=response.url,
            title=title,
            category=category,
            content=content_text,
            keywords=keywords,
        )

        # (Optional) Follow more internal links you encounter on article pages.
        for href in response.css("a::attr(href)").getall():
            url = self.normalize_url(response.urljoin(href))
            if url.startswith(("mailto:", "tel:")):
                continue
            if "nationalgeographic.com" not in url:
                continue
            if any(url.lower().endswith(ext) for ext in self.BAD_EXTENSIONS):
                continue
            yield response.follow(url, callback=self.parse_page)

    # ---- Helpers ----
    def categorize_content(self, content_text: str) -> str:
        text = content_text.lower()
        for cat, kws in self.CATEGORIES.items():
            if any(kw in text for kw in kws):
                return cat
        return "Uncategorized"

    def extract_keywords(self, content_text: str):
        words = re.findall(r"[a-zA-Z]+", content_text.lower())
        words = [w for w in words if w not in self.STOPWORDS and len(w) > 2]
        counts = Counter(words)
        return [w for w, _ in counts.most_common(5)]

    def closed(self, reason):
        msg = f"Scraping finished. Total pages crawled: {self.page_count}. Reason: {reason}"
        print(msg)
        self.logger.info(msg)


# ---------- Runner ----------
def run_spider():
    process = CrawlerProcess()
    process.crawl(NationalGeographicSpider)
    process.start()


if __name__ == "__main__":
    run_spider()
