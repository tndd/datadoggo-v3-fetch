"""FastAPIアプリケーションの組み立てとエンドポイント定義。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status

from . import __version__
from .config import get_settings
from .fetcher import (
    BrowserNotReadyError,
    FetcherError,
    FetcherService,
    NavigationTimeoutError,
    SelectorTimeoutError,
)
from .logger import configure_logging, get_logger
from .logger.middleware import RequestLoggingMiddleware
from .models import ErrorResponse, FetchRequest, FetchResponse

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """アプリ全体のライフサイクル管理。"""

    settings = get_settings()

    # ロギング設定
    configure_logging(
        log_level=settings.log_level,
        log_format=settings.log_format,
        log_file_path=settings.log_file_path,
        webhook_urls=settings.webhook_urls if settings.webhook_urls else None,
        webhook_min_level=settings.webhook_min_level,
        webhook_timeout=settings.webhook_timeout,
    )
    logger.info("application_startup", version=__version__)

    if settings.webhook_urls:
        logger.info(
            "webhook_configured",
            webhook_count=len(settings.webhook_urls),
            min_level=settings.webhook_min_level,
        )

    # フェッチャー起動
    fetcher = FetcherService(settings=settings)
    await fetcher.startup()
    app.state.fetcher = fetcher
    try:
        yield
    finally:
        logger.info("application_shutdown")
        await fetcher.shutdown()


app = FastAPI(
    title="datadoggo-v3-fetch",
    version=__version__,
    summary="汎用bot対策を考慮したフェッチAPI",
    lifespan=lifespan,
)

# リクエストログミドルウェアを追加
app.add_middleware(RequestLoggingMiddleware)


def get_fetcher_service(request: Request) -> FetcherService:
    """FastAPIの依存性としてフェッチャーを取り出す。"""

    fetcher: FetcherService = request.app.state.fetcher
    return fetcher


FetcherDep = Annotated[FetcherService, Depends(get_fetcher_service)]


@app.get(
    "/health",
    response_model=dict[str, str],
    tags=["health"],
)
async def health() -> dict[str, str]:
    """稼働確認用のヘルスチェック。"""

    return {"status": "ok"}


@app.post(
    "/fetch",
    response_model=FetchResponse,
    responses={
        status.HTTP_408_REQUEST_TIMEOUT: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
        status.HTTP_504_GATEWAY_TIMEOUT: {"model": ErrorResponse},
    },
    tags=["fetch"],
)
async def fetch_endpoint(
    payload: FetchRequest,
    fetcher: FetcherDep,
) -> FetchResponse:
    """指定URLをフェッチして結果を返す。"""

    try:
        return await fetcher.fetch(payload)
    except SelectorTimeoutError as exc:
        logger.error(
            "fetch_endpoint_error",
            error_type="SelectorTimeoutError",
            url=str(payload.url),
            detail=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail=str(exc),
        ) from exc
    except NavigationTimeoutError as exc:
        logger.error(
            "fetch_endpoint_error",
            error_type="NavigationTimeoutError",
            url=str(payload.url),
            detail=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except BrowserNotReadyError as exc:
        logger.error(
            "fetch_endpoint_error",
            error_type="BrowserNotReadyError",
            url=str(payload.url),
            detail=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except FetcherError as exc:
        logger.error(
            "fetch_endpoint_error",
            error_type="FetcherError",
            url=str(payload.url),
            detail=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
