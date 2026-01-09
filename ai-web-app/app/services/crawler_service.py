import requests
from bs4 import BeautifulSoup
from flask import current_app
import json
import asyncio

def _headers(cookie):
    return {
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "accept-encoding": "gzip, deflate",
        "accept-language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
        "cache-control": "max-age=0",
        "connection": "keep-alive",
        "cookie": cookie,
        "host": "www.baidu.com",
        "referer": "https://cn.bing.com/",
        "sec-ch-ua": '"Microsoft Edge";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "same-origin",
        "sec-fetch-user": "?1",
        "upgrade-insecure-requests": "1",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0"
    }

def search_baidu(keyword, page=1, limit=10, cookie=None):
    pn = max(page, 1)
    offset = (pn - 1) * 10
    url = "https://www.baidu.com/s"
    params = {"wd": keyword, "pn": offset}
    ck = cookie if cookie is not None else current_app.config.get("BAIDU_COOKIE", "")
    # Clean cookie to avoid header injection errors (remove \r\n etc)
    if ck:
        ck = ck.strip()
    
    try:
        # Use headers with cookie and robust user-agent
        print(f"Crawling Baidu: {url} params={params}")
        resp = requests.get(url, headers=_headers(ck), params=params, timeout=10)
        resp.encoding = "utf-8"
        
        print(f"Response status: {resp.status_code}, URL: {resp.url}")
        
        # Check if redirected to captcha page
        if "wappass.baidu.com" in resp.url or "安全验证" in resp.text:
            print("Baidu captcha triggered")
            # Return a special item to indicate error to the user
            return [{
                "title": "需要安全验证",
                "abstract": "触发了百度安全验证，请在爬虫源配置有效Cookie后重试。",
                "source": "系统提示",
                "cover_url": None,
                "url": None
            }]
            
        if resp.status_code != 200:
            return []
            
        soup = BeautifulSoup(resp.text, "html.parser")
        items = soup.select(".c-container")
        print(f"Found {len(items)} items")
        results = []
        
        for item in items:
            # Title extraction
            title_tag = item.find("h3")
            if not title_tag:
                title_tag = item.select_one(".c-title")
            if not title_tag:
                continue
            
            title = title_tag.get_text().strip()
            a_tag = title_tag.find("a") if title_tag else None
            url_res = a_tag.get("href") if a_tag and a_tag.has_attr("href") else None
            
            # Abstract extraction
            abstract_tag = item.select_one(".c-abstract, .content-right_8Zs40, .c-span18, .c-font-normal")
            abstract = abstract_tag.get_text().strip() if abstract_tag else ""
            
            # Source extraction
            source_tag = item.select_one(".c-showurl, .c-source, .c-color-gray")
            source = source_tag.get_text().strip() if source_tag else "百度搜索"
            
            # Cover image extraction
            img_tag = item.find("img")
            cover = None
            if img_tag:
                s = img_tag.get("src", "")
                if s.startswith("http") and "pixel" not in s:
                    cover = s
            
            results.append({
                "title": title,
                "abstract": abstract,
                "source": source,
                "cover_url": cover,
                "url": url_res
            })
            if len(results) >= limit:
                break
        return results
    except Exception as e:
        print(f"Crawler error: {e}")
        return []

def _parse_config(cookie_str):
    pass

async def _crawl_async(url):
    try:
        from crawl4ai import AsyncWebCrawler
    except Exception:
        return None
    async with AsyncWebCrawler(verbose=True) as crawler:
        result = await crawler.arun(url=url)
        return getattr(result, "markdown", None)

def run_source(source, keyword, page=1, limit=10):
    """
    Dispatcher to run specific crawler based on source configuration.
    """
    if not source:
        return []
    
    if source.type == 'baidu':
        return search_baidu(keyword, page, limit, cookie=source.cookie)
    
    # Fallback or other types can be added here
    return []

def deep_crawl(url):
    """
    Perform deep crawling using Crawl4AI.
    Returns markdown content or None if failed.
    """
    try:
        # Check if running in a loop
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = None
            
        if loop and loop.is_running():
            # If already in a loop (unlikely in sync Flask but possible), use create_task
            # But we need the result.
            # Nest_asyncio would help here.
            import nest_asyncio
            nest_asyncio.apply()
            return loop.run_until_complete(_crawl_async(url))
        else:
            return asyncio.run(_crawl_async(url))
    except Exception as e:
        print(f"Deep crawl error: {e}")
        return None
