# AGENTS

- 2025-10-09: プロジェクト初期セットアップ（pyproject.toml、uv.lock、.gitignoreを追加）
- 2025-10-09: フェッチAPI実装（config・models・scraper・mainを追加）
- 2025-10-09: テスト群と補助ユーティリティを追加（scraper_service/scrape_endpointテストを整備）
- 2025-10-09: READMEにAPI利用手順と具体的なリクエスト・レスポンス例を追記
- 2025-10-09: Dockerfileで依存同期前に必要ファイル（design.md / src）をコピーするよう修正
- 2025-10-09: docker-composeにChromiumパスを指定し、READMEに補足を追記
- 2025-10-10: structlogを使用した構造化ロギング機能を実装
  - logger/モジュール追加（config.py, formatters.py, middleware.py, handlers.py）
  - JSON/テキスト形式でのログ出力に対応
  - リクエストIDトラッキング機能を持つFastAPIミドルウェア追加
  - config.pyにlog_level, log_format, log_file_path設定を追加
  - fetcher.py, main.pyにロガーを統合（起動/終了、フェッチ処理、エラーログ）
  - 汎用Webhook通知ハンドラ実装（Slack/Discord/Teams等に対応）
  - webhook_urls, webhook_min_level, webhook_timeout設定を追加
  - 非同期HTTP送信でメインスレッドをブロックしない設計
  - httpxを本番依存に追加、respxをdev依存に追加
  - Webhook統合テスト実装（実際のHTTP送信を検証）
  - README.mdにログ・Webhook機能の詳細な使用方法を追記
