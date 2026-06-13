"""Simple FastAPI service to query Google Images.

Google Custom Search is used when these environment variables are available:
- GOOGLE_API_KEY: Google API key with Custom Search API enabled
- GOOGLE_CX: Custom Search Engine ID (cx) configured to search images

Without those variables, the module tries the public Google Images page and
falls back to Bing Images when Google blocks automated requests.

Usage:
1. Set env vars in a `.env` or environment.
2. Run: `uvicorn google_images_api:app --reload --port 8001`
3. Request: `GET /search-image?q=ข้าวขาหมู&num=3`
"""
from __future__ import annotations

import os
import html
import re
from typing import List

import httpx
from fastapi import FastAPI, HTTPException, Query
from dotenv import load_dotenv

load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_CX = os.getenv("GOOGLE_CX")

app = FastAPI(title="Food Image Search API")

GOOGLE_IMAGES_URL = "https://www.google.com/search"
FALLBACK_IMAGES_URL = "https://www.bing.com/images/search"
GOOGLE_IMAGE_PATTERN = re.compile(
    r'https://encrypted-tbn\d+\.gstatic\.com/images\?q=tbn:[^"\'<>\\ ]+'
)
FALLBACK_IMAGE_PATTERN = re.compile(
    r'&quot;(murl|turl)&quot;:&quot;(.*?)&quot;'
)
GOOGLE_HEADERS = {
    "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    ),
}


def _ensure_configured() -> None:
    if not GOOGLE_API_KEY or not GOOGLE_CX:
        raise RuntimeError("GOOGLE_API_KEY and GOOGLE_CX must be set in environment")


async def _google_image_search(query: str, num: int = 1) -> List[dict]:
    """Call Google Custom Search JSON API to get image results.

    Returns a list of result dicts with keys: link, title, thumbnail
    """
    _ensure_configured()
    params = {
        "key": GOOGLE_API_KEY,
        "cx": GOOGLE_CX,
        "q": query,
        "searchType": "image",
        "num": max(1, min(num, 10)),
    }
    url = "https://www.googleapis.com/customsearch/v1"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, params=params, timeout=15.0)
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Google API error: {resp.status_code}")
    data = resp.json()
    items = []
    for it in data.get("items", []):
        image = {
            "link": it.get("link"),
            "title": it.get("title"),
            "contextLink": it.get("image", {}).get("contextLink"),
            "thumbnail": it.get("image", {}).get("thumbnailLink"),
        }
        items.append(image)
    return items


async def _google_images_page_search(query: str, num: int = 1) -> List[dict]:
    """Return direct Google-hosted thumbnail URLs without API credentials."""
    params = {
        "q": f"{query} อาหาร",
        "tbm": "isch",
        "safe": "active",
    }
    async with httpx.AsyncClient(headers=GOOGLE_HEADERS, follow_redirects=True) as client:
        response = await client.get(GOOGLE_IMAGES_URL, params=params, timeout=20.0)
        response.raise_for_status()

    decoded = html.unescape(response.text)
    links = list(dict.fromkeys(GOOGLE_IMAGE_PATTERN.findall(decoded)))
    return [
        {
            "link": link,
            "title": query,
            "contextLink": str(response.url),
            "thumbnail": link,
        }
        for link in links[: max(1, min(num, 10))]
    ]


async def _fallback_image_search(query: str, num: int = 1) -> List[dict]:
    """Return image results when Google requires JavaScript or an API key."""
    async with httpx.AsyncClient(headers=GOOGLE_HEADERS, follow_redirects=True) as client:
        responses = []
        for search_query in (f'"{query}" อาหาร', f"{query} อาหารไทย"):
            response = await client.get(
                FALLBACK_IMAGES_URL,
                params={"q": search_query},
                timeout=30.0,
            )
            response.raise_for_status()
            responses.append(response)

            if FALLBACK_IMAGE_PATTERN.search(response.text):
                break

    pairs = FALLBACK_IMAGE_PATTERN.findall(responses[-1].text)
    originals = [html.unescape(url) for kind, url in pairs if kind == "murl"]
    thumbnails = [html.unescape(url) for kind, url in pairs if kind == "turl"]
    # Search-result thumbnails are hosted on a CDN and are less likely to
    # reject Discord hotlinks than the original publisher URLs.
    links = list(dict.fromkeys(thumbnails + originals))
    return [
        {
            "link": link,
            "title": query,
            "contextLink": str(responses[-1].url),
            "thumbnail": link,
        }
        for link in links[: max(1, min(num, 10))]
    ]


async def search_google_images(query: str, num: int = 1) -> List[dict]:
    if GOOGLE_API_KEY and GOOGLE_CX:
        return await _google_image_search(query, num=num)
    results = await _google_images_page_search(query, num=num)
    if results:
        return results
    return await _fallback_image_search(query, num=num)


@app.get("/search-image")
async def search_image(q: str = Query(..., min_length=1), num: int = Query(1, ge=1, le=10)):
    """Search images for a query (Thai food names supported).

    Example: /search-image?q=ข้าวขาหมู&num=3
    """
    try:
        results = await search_google_images(q, num)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - network or unexpected
        raise HTTPException(status_code=502, detail=str(exc))

    return {"query": q, "count": len(results), "results": results}


async def fetch_first_image_url(query: str) -> str | None:
    """Helper for other parts of the app to fetch the first https image URL or None."""
    results = await search_google_images(query, num=1)
    if not results:
        return None
    link = results[0].get("link")
    if link and link.startswith("https://"):
        return link
    return None


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("google_images_api:app", host="127.0.0.1", port=8001, log_level="info")
