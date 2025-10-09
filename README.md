# datadoggo v3 scraper

汎用的に利用できるbot対策考慮済みのスクレイピングAPIサーバーです。FastAPIとpydollを用いてブラウザ操作を行い、HTMLとメタ情報を返します。

## 主なエンドポイント

- `POST /scrape`  
  指定URLをChromeヘッドレスで取得します。必要に応じてCSS/XPathセレクタの表示待機とタイムアウト秒数を指定できます。
- `GET /health`  
  コンテナやオーケストレーション用のヘルスチェック。

## 環境構築

```bash
uv sync
uv run uvicorn scraper_api.main:app --reload
```

- デフォルトではChromiumをヘッドレス起動します。必要に応じて環境変数 `SCRAPER_HEADLESS=false` で変更可能です。
- `SCRAPER_MAX_CONCURRENCY` で同時実行数を調整できます。

## コンテナ起動

```bash
docker compose up --build
```

## テスト

```bash
uv run ruff check
uv run pyright
uv run pytest
```

それぞれ警告・エラーを解消してから成果物とすることを推奨します。
