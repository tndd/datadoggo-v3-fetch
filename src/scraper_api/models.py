"""リクエスト・レスポンスのPydanticモデル定義。"""

from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, Field, HttpUrl


class ScrapeRequest(BaseModel):
    """スクレイピングAPIへの入力。"""

    url: HttpUrl = Field(description="取得対象のURL")
    wait_for_selector: str | None = Field(
        default=None,
        description="表示を待つCSSセレクタ。未指定の場合はページロード完了を待つのみ",
    )
    timeout: float | None = Field(
        default=None,
        ge=1.0,
        le=180.0,
        description="個別リクエストのタイムアウト秒数。未指定なら設定値を利用",
    )


class ScrapeResponse(BaseModel):
    """スクレイプ結果。"""

    html: str = Field(description="取得したHTML全文")
    status_code: int = Field(description="メインドキュメントのHTTPステータスコード")
    title: str | None = Field(default=None, description="ページタイトル")
    final_url: AnyHttpUrl = Field(description="最終的に到達したURL")
    elapsed_ms: float = Field(description="処理全体に要した時間(ミリ秒)")
    timestamp: datetime = Field(description="サーバー側での完了時刻(UTC)")


class ErrorResponse(BaseModel):
    """異常系レスポンス。"""

    detail: str = Field(description="エラー内容")
