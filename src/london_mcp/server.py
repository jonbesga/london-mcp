import logging
import re
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from mcp.server.fastmcp import FastMCP
from starlette.exceptions import HTTPException

from london_mcp.settings import Settings

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)

settings = Settings()

mcp = FastMCP(
    "london-mcp",
    host=settings.host,
    port=settings.port,
)


@mcp.tool()
def ping() -> str:
    """Health-check tool: confirms the server is reachable."""
    return "pong"


LONDONIST_BASE_URL = "https://londonist.com"
LONDONIST_THINGS_TO_DO_URL = f"{LONDONIST_BASE_URL}/things-to-do"

# Londonist returns 403 to httpx's default User-Agent, so pretend to be a browser.
_SCRAPE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
}

_WEEKEND_LINK_RE = re.compile(r"^\s*things to do in london this weekend", re.IGNORECASE)
_WEEK_LINK_RE = re.compile(r"^\s*things to do in london this week\b", re.IGNORECASE)


async def _scrape_londonist_article(link_re: re.Pattern[str], default_title: str) -> str:
    async with httpx.AsyncClient(
        headers=_SCRAPE_HEADERS, timeout=15.0, follow_redirects=True
    ) as client:
        index_response = await client.get(LONDONIST_THINGS_TO_DO_URL)
        index_response.raise_for_status()
        index_soup = BeautifulSoup(index_response.text, "html.parser")

        link = index_soup.find("a", string=link_re)
        if link is None or not link.get("href"):
            logger.warning("Could not find %r link on %s", link_re.pattern, LONDONIST_THINGS_TO_DO_URL)
            raise HTTPException(502, f"Could not find the {default_title!r} link")

        article_url = urljoin(LONDONIST_BASE_URL, link["href"])

        article_response = await client.get(article_url)
        article_response.raise_for_status()
        article_soup = BeautifulSoup(article_response.text, "html.parser")

    title_tag = article_soup.find("h1")
    title = title_tag.get_text(strip=True) if title_tag else default_title

    body = article_soup.find(attrs={"itemprop": "articleBody"})
    if body is None:
        logger.warning("Could not find article body on %s", article_url)
        raise HTTPException(502, "Could not find the article content")

    lines = [title, f"Source: {article_url}", ""]
    for element in body.find_all(["h2", "p"]):
        text = element.get_text(" ", strip=True)
        if not text:
            continue
        lines.append(f"## {text}" if element.name == "h2" else f"- {text}")

    return "\n".join(lines)


@mcp.tool()
async def things_to_do_in_london_this_weekend() -> str:
    """Scrape londonist.com for the current "Things To Do In London This
    Weekend" article and return its events, grouped by section (e.g. "All
    weekend", "Saturday", "Sunday").
    """
    return await _scrape_londonist_article(_WEEKEND_LINK_RE, "Things To Do In London This Weekend")


@mcp.tool()
async def things_to_do_in_london_this_week() -> str:
    """Scrape londonist.com for the current "Things To Do In London This
    Week" article and return its events, grouped by section (e.g. "All
    week", "Today's events: Monday").
    """
    return await _scrape_londonist_article(_WEEK_LINK_RE, "Things To Do In London This Week")


TFL_STATUS_URL = "https://api.tfl.gov.uk/Line/Mode/tube,dlr,overground,elizabeth-line/Status"

_TFL_MODE_NAMES = {
    "tube": "Tube",
    "dlr": "DLR",
    "overground": "Overground",
    "elizabeth-line": "Elizabeth line",
}


@mcp.tool()
async def tfl_status() -> str:
    """Get the live status of every London Underground (Tube), DLR,
    Overground and Elizabeth line line from the TfL API. Lines with
    disruptions are listed first, with TfL's explanation; the rest are
    listed as having good service.
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(TFL_STATUS_URL)
        response.raise_for_status()
        lines_data = response.json()

    disrupted: list[str] = []
    good: list[str] = []
    for line in lines_data:
        statuses = line.get("lineStatuses", [])
        mode = _TFL_MODE_NAMES.get(line.get("modeName"), line.get("modeName", ""))
        label = line["name"] if line["name"].lower() == mode.lower() else f"{line['name']} ({mode})"

        if all(s.get("statusSeverity") == 10 for s in statuses):
            good.append(label)
            continue

        descriptions = list(dict.fromkeys(s["statusSeverityDescription"] for s in statuses))
        # A line with several statuses usually repeats one combined reason on each.
        reasons = list(dict.fromkeys(s["reason"].strip() for s in statuses if s.get("reason")))
        disrupted.append(f"- {label}: {', '.join(descriptions)}")
        disrupted.extend(f"  {reason}" for reason in reasons)

    output = ["TfL line status", f"Source: {TFL_STATUS_URL}", ""]
    if disrupted:
        output += ["## Disruptions", *disrupted, ""]
    else:
        output += ["No disruptions reported.", ""]
    if good:
        output += ["## Good service", ", ".join(good)]
    return "\n".join(output)


def main() -> None:
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
