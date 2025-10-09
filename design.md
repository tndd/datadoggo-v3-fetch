# datadoggo-v3-scraper
汎用的に使えるbot対策をすり抜けるクローリングapiサーバー
コンテナ化して使いまわせるようにする


# エンドポイント
POST /scrape
  Request:  {"url": "https://example.com", "wait_for_selector":
"article", "timeout": 30}
  Response: {"html": "...", "status_code": 200, "title": "..."}

GET /health
  Response: {"status": "ok"}

# プロジェクト構造 (srcレイアウト)
```
datadoggo-v3-scraper/
├── src/
│   └── scraper_api/
│       ├── __init__.py
│       ├── main.py              # FastAPIアプリケーション
│       ├── scraper.py           # pydollラッパー
│       ├── models.py            # Pydanticモデル(Request/Response)
│       └── config.py            # 設定
├── tests/
│   ├── __init__.py
│   └── test_scraper.py
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .dockerignore
├── .gitignore
└── design.md
```

# 技術スタック

- FastAPI: 非同期対応、自動ドキュメント生成
- pydoll-python: スクレイピング
- uvicorn: ASGIサーバー
- pydantic: バリデーション
- pytest + pytest-asyncio: テスト

# 実装の注意点

1. ブラウザインスタンス管理: 起動コストが高いため、lifespanイベントで管理
2. タイムアウト: デフォルト30秒、カスタマイズ可能
3. エラーハンドリング: bot検出、タイムアウト、404など
4. ヘルスチェック: コンテナ用にGET /health