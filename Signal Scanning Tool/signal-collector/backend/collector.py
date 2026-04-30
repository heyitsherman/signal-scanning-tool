import httpx
import feedparser
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin, urlparse
from backend.models import ConfigSource, ArticleData
from backend.logger import app_logger

# 10s timeout with realistic headers
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}
client = httpx.Client(timeout=10.0, follow_redirects=True, headers=headers)

def is_article_url(url: str) -> bool:
    parsed = urlparse(url)
    path = parsed.path
    if re.search(r'\d{4}/\d{2}/\d{2}', path) or re.search(r'\d{8}', path):
        return True
    parts = [p for p in path.split('/') if p]
    if len(parts) >= 2:
        return True
    return False

def get_same_domain_links(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, 'html.parser')
    links = []
    base_domain = urlparse(base_url).netloc
    for a in soup.find_all('a', href=True):
        href = a['href']
        full_url = urljoin(base_url, href)
        if urlparse(full_url).netloc == base_domain and full_url not in links:
            links.append(full_url)
    return links

def extract_article_text(html: str) -> str:
    soup = BeautifulSoup(html, 'html.parser')
    for tag in soup(['nav', 'footer', 'aside', 'script', 'style', 'header', 'form']):
        tag.decompose()
    return soup.get_text(separator=' ', strip=True)

def collect_from_source(source: ConfigSource, seen_urls: set[str]) -> list[ArticleData]:
    app_logger.add("info", f"Collecting from {source.name}...")
    urls_to_check = []
    rss_success = False
    
    # 1. RSS logic
    if source.rss:
        try:
            feed = feedparser.parse(source.rss)
            if feed.entries:
                rss_success = True
                for entry in feed.entries:
                    if hasattr(entry, 'link'):
                        urls_to_check.append(entry.link)
        except Exception as e:
            app_logger.add("error", f"RSS parse failed for {source.name}: {e}")
            
    # 2. Scrape logic if no RSS or failed
    if not source.rss or not rss_success:
        try:
            app_logger.add("info", f"Scraping homepage for {source.name}...")
            resp = client.get(source.url)
            resp.raise_for_status()
            links = get_same_domain_links(resp.text, source.url)
            article_links = [link for link in links if is_article_url(link)]
            urls_to_check.extend(article_links)
        except Exception as e:
            app_logger.add("error", f"Scrape failed for {source.url}: {e}")

    extracted_articles = []
    initial_queue = list(set(urls_to_check))
    processed = set()
    level_1_links = set()
    
    app_logger.add("info", f"Found {len(initial_queue)} initial links for {source.name}")
    
    def process_url(url: str, extract_sublinks: bool):
        if url in seen_urls or url in processed:
            return
            
        processed.add(url)
        
        try:
            resp = client.get(url)
            resp.raise_for_status()
            html = resp.text
            
            if extract_sublinks:
                sub_links = get_same_domain_links(html, url)
                sub_article_links = [l for l in sub_links if is_article_url(l)]
                for subl in sub_article_links:
                    if subl not in seen_urls and subl not in processed:
                        level_1_links.add(subl)
                        
            soup = BeautifulSoup(html, 'html.parser')
            title = soup.title.string.strip() if soup.title and soup.title.string else "Untitled"
            body_text = extract_article_text(html)
            
            pub_date = ""
            meta_date = soup.find('meta', {'property': 'article:published_time'})
            if meta_date and meta_date.get('content'):
                pub_date = meta_date['content']
                
            if len(body_text.split()) > 100:  # Ensure it really is an article (at least 100 words)
                article = ArticleData(
                    title=title,
                    source_name=source.name,
                    url=url,
                    pub_date=pub_date,
                    body_text=body_text
                )
                extracted_articles.append(article)
                app_logger.add("info", f"Extracted text for {url}")
                
        except httpx.TimeoutException:
            app_logger.add("error", f"Timeout fetching article {url}")
        except Exception as e:
            app_logger.add("error", f"Failed to fetch article {url}: {e}")

    # Process Level 0 Initial links
    for url in initial_queue:
        process_url(url, True)
        
    # Process Level 1 Sub links
    for url in list(level_1_links):
        process_url(url, False)
            
    return extracted_articles
