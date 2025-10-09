"""FastAPIアプリケーションの組み立てとエンドポイント定義。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status

from . import __version__
from .config import get_settings
from .models import ErrorResponse, ScrapeRequest, ScrapeResponse
from .scraper import (
    BrowserNotReadyError,
    NavigationTimeoutError,
    ScraperError,
    ScraperService,
    SelectorTimeoutError,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """アプリ全体のライフサイクル管理。"""

    settings = get_settings()
    scraper = ScraperService(settings=settings)
    await scraper.startup()
    app.state.scraper = scraper
    try:
        yield
    finally:
        await scraper.shutdown()


app = FastAPI(
    title="datadoggo v3 scraper",
    version=__version__,
    summary="汎用bot対策を考慮したスクレイピングAPI",
    lifespan=lifespan,
)


def get_scraper_service(request: Request) -> ScraperService:
    """FastAPIの依存性としてスクレイパーを取り出す。"""

    scraper: ScraperService = request.app.state.scraper
    return scraper


ScraperDep = Annotated[ScraperService, Depends(get_scraper_service)]


@app.get(
    "/health",
    response_model=dict[str, str],
    tags=["health"],
)
async def health() -> dict[str, str]:
    """稼働確認用のヘルスチェック。"""

    return {"status": "ok"}


@app.post(
    "/scrape",
    response_model=ScrapeResponse,
    responses={
        status.HTTP_408_REQUEST_TIMEOUT: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
        status.HTTP_504_GATEWAY_TIMEOUT: {"model": ErrorResponse},
    },
    tags=["scrape"],
)
async def scrape_endpoint(
    payload: ScrapeRequest,
    scraper: ScraperDep,
) -> ScrapeResponse:
    """指定URLをスクレイピングして結果を返す。"""

    try:
        return await scraper.scrape(payload)
    except SelectorTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail=str(exc),
        ) from exc
    except NavigationTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except BrowserNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ScraperError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
