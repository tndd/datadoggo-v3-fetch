"""スクレイピングAPIパッケージの公開インターフェース。"""

from importlib import metadata

try:
    __version__ = metadata.version("datadoggo-v3-scraper")
except metadata.PackageNotFoundError:  # pragma: no cover - 開発中は未インストールの場合がある
    __version__ = "0.0.0"

__all__ = ["__version__"]
