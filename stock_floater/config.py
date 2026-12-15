import json
import os
import shutil
import sys
from datetime import datetime
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


APP_DIR = Path(__file__).resolve().parent.parent
APPDATA_CONFIG_PATH = Path(os.environ.get("APPDATA", APP_DIR)) / "AStockFloater" / "settings.json"
PROJECT_CONFIG_PATH = APP_DIR / "config" / "settings.json"
CONFIG_PATH = APPDATA_CONFIG_PATH if getattr(sys, "frozen", False) else PROJECT_CONFIG_PATH
DEFAULT_WINDOW_X = 80
DEFAULT_WINDOW_Y = 80


@dataclass
class StockItem:
    code: str = ""
    name: str = ""
    enabled: bool = True
    name_hidden: bool = False
    price_hidden: bool = False
    group: str = ""

    def has_content(self) -> bool:
        return bool(self.code or self.name)


@dataclass
class HoldingItem:
    code: str = ""
    name: str = ""
    amount: float = 0.0
    buy_price: float = 0.0
    enabled: bool = True
    group: str = ""

    def has_content(self) -> bool:
        return bool(self.code or self.name)


@dataclass
class BoardItem:
    code: str = ""
    name: str = ""
    enabled: bool = True
    name_hidden: bool = False
    price_hidden: bool = False
    group: str = ""

    def has_content(self) -> bool:
        return bool(self.code or self.name)


DEFAULT_MARKET_LABELS = {
    "gold": "黄金",
    "brent": "布伦特原油",
    "nasdaq": "纳指",
    "shanghai": "上证",
}
MARKET_KEY_ALIASES = {
    "黄金": "gold",
    "伦敦金": "gold",
    "现货黄金": "gold",
    "布伦特原油": "brent",
    "布油": "brent",
    "原油": "brent",
    "纳指": "nasdaq",
    "纳斯达克": "nasdaq",
    "纳斯达克指数": "nasdaq",
    "上证": "shanghai",
    "上证指数": "shanghai",
    "沪指": "shanghai",
    "深证成指": "sz399001",
    "深成指": "sz399001",
    "创业板指": "cyb",
    "创业板": "cyb",
    "科创50": "kc50",
    "北证50": "bj50",
}


@dataclass
class MarketItem:
    key: str = ""
    name: str = ""
    enabled: bool = True
    name_hidden: bool = False
    price_hidden: bool = False
    group: str = ""

    def has_content(self) -> bool:
        return bool(self.key or self.name)


def normalize_market_key(key: str) -> str:
    clean = key.strip().lower().replace(" ", "")
    return MARKET_KEY_ALIASES.get(clean, clean)


def default_market_items() -> list[MarketItem]:
    return [MarketItem(key=key, name=name) for key, name in DEFAULT_MARKET_LABELS.items()]


def _market_from_dict(raw: dict[str, Any]) -> MarketItem:
    return MarketItem(
        key=normalize_market_key(str(raw.get("key", ""))),
        name=str(raw.get("name", "")).strip(),
        enabled=bool(raw.get("enabled", True)),
        name_hidden=bool(raw.get("name_hidden", False)),
        price_hidden=bool(raw.get("price_hidden", False)),
        group=str(raw.get("group", "")).strip(),
    )


@dataclass
class AppSettings:
    stocks: list[StockItem] = field(default_factory=list)
    holdings: list[HoldingItem] = field(default_factory=list)
    boards: list[BoardItem] = field(default_factory=list)
    markets: list[MarketItem] = field(default_factory=default_market_items)
    show_gold: bool = True
    show_brent: bool = True
    show_nasdaq: bool = True
    show_shanghai: bool = True
    opacity: float = 1.0
    scale: float = 1.0
    always_on_top: bool = True
    refresh_seconds: int = 2
    window_x: int = 80
    window_y: int = 80
    window_width: int = 0
    window_height: int = 0
    chart_width: int = 360
    chart_height: int = 220
    mini_percent: bool = False
    mini_x: int | None = None
    mini_y: int | None = None
    cash_balance: float = 0.0
    last_view: str = "watchlist"
    start_with_windows: bool = False
    start_hidden: bool = False


def normalize_stock_code(code: str) -> str:
    clean = code.strip().lower().replace(".", "").replace("_", "")
    if not clean:
        return ""
    prefix = clean[:2] if clean[:2] in {"sh", "sz", "bj"} else ""
    raw_code = clean[2:] if prefix else clean
    if len(raw_code) == 6 and raw_code.isdigit():
        # These prefixes unambiguously identify the market, so a contradictory
        # explicit prefix can be corrected (e.g. sz512010 -> sh512010).
        if raw_code.startswith(("5", "6", "9")):
            return f"sh{raw_code}"
        if raw_code.startswith(("159", "16", "18")):
            return f"sz{raw_code}"
        if raw_code.startswith(("4", "8")):
            return f"bj{raw_code}"
        # 0/2/3 are ambiguous: they can be a Shenzhen stock or a Shanghai
        # index (sh000001, sh000688). Keep an explicit prefix in that case.
        if prefix:
            return f"{prefix}{raw_code}"
        if raw_code.startswith(("0", "2", "3")):
            return f"sz{raw_code}"
    if prefix:
        return f"{prefix}{raw_code}"
    return clean


def normalize_board_code(code: str) -> str:
    clean = code.strip().upper().replace(".", "").replace("_", "")
    if not clean:
        return ""
    if clean.startswith("BK"):
        return clean
    if clean.isdigit():
        return f"BK{clean}"
    return clean


def _stock_from_dict(raw: dict[str, Any]) -> StockItem:
    return StockItem(
        code=normalize_stock_code(str(raw.get("code", ""))),
        name=str(raw.get("name", "")).strip(),
        enabled=bool(raw.get("enabled", True)),
        name_hidden=bool(raw.get("name_hidden", False)),
        price_hidden=bool(raw.get("price_hidden", False)),
        group=str(raw.get("group", "")).strip(),
    )


def _safe_float(value: Any) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return 0.0


def _holding_from_dict(raw: dict[str, Any]) -> HoldingItem:
    return HoldingItem(
        code=normalize_stock_code(str(raw.get("code", ""))),
        name=str(raw.get("name", "")).strip(),
        amount=_safe_float(raw.get("amount", 0)),
        buy_price=_safe_float(raw.get("buy_price", 0)),
        enabled=bool(raw.get("enabled", True)),
        group=str(raw.get("group", "")).strip(),
    )


def _board_from_dict(raw: dict[str, Any]) -> BoardItem:
    return BoardItem(
        code=normalize_board_code(str(raw.get("code", ""))),
        name=str(raw.get("name", "")).strip(),
        enabled=bool(raw.get("enabled", True)),
        name_hidden=bool(raw.get("name_hidden", False)),
        price_hidden=bool(raw.get("price_hidden", False)),
        group=str(raw.get("group", "")).strip(),
    )


BACKUP_KEEP = 5


def _backup_dir() -> Path:
    return CONFIG_PATH.parent / "backups"


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _write_settings_file(path: Path, settings: AppSettings) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + ".tmp")
    temp_path.write_text(
        json.dumps(settings_to_dict(settings), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(temp_path, path)


def _prune_backups() -> None:
    backup_dir = _backup_dir()
    if not backup_dir.exists():
        return
    backups = sorted(backup_dir.glob("settings-*.json"), key=lambda item: item.stat().st_mtime, reverse=True)
    for old in backups[BACKUP_KEEP:]:
        try:
            old.unlink()
        except OSError:
            pass


def _recover_from_backup() -> AppSettings | None:
    backup_dir = _backup_dir()
    if not backup_dir.exists():
        return None
    backups = sorted(backup_dir.glob("settings-*.json"), key=lambda item: item.stat().st_mtime, reverse=True)
    for backup in backups:
        try:
            raw = json.loads(backup.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return settings_from_dict(raw)
        except (OSError, ValueError, TypeError):
            continue
    return None


def _quarantine_corrupt_config() -> None:
    if not CONFIG_PATH.exists():
        return
    target = CONFIG_PATH.with_name(f"settings.corrupt-{_stamp()}.json")
    try:
        shutil.move(str(CONFIG_PATH), str(target))
    except OSError:
        pass


def load_settings() -> AppSettings:
    if not CONFIG_PATH.exists():
        return AppSettings()
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("配置根节点必须是对象")
        return settings_from_dict(raw)
    except (OSError, ValueError, TypeError):
        recovered = _recover_from_backup()
        _quarantine_corrupt_config()
        if recovered is not None:
            try:
                _write_settings_file(CONFIG_PATH, recovered)
            except OSError:
                pass
            return recovered
        return AppSettings()


def settings_from_dict(raw: dict[str, Any]) -> AppSettings:
    stocks = [_stock_from_dict(item) for item in raw.get("stocks", [])]
    holdings = [
        _holding_from_dict(item) for item in raw.get("holdings", []) if isinstance(item, dict)
    ]
    boards = [_board_from_dict(item) for item in raw.get("boards", [])]
    show_flags = {
        "gold": bool(raw.get("show_gold", True)),
        "brent": bool(raw.get("show_brent", True)),
        "nasdaq": bool(raw.get("show_nasdaq", True)),
        "shanghai": bool(raw.get("show_shanghai", True)),
    }
    markets_raw = raw.get("markets")
    if isinstance(markets_raw, list):
        markets = [
            _market_from_dict(item) for item in markets_raw if isinstance(item, dict)
        ]
    else:
        # 兼容旧配置：由四个市场开关生成默认自选指数
        markets = [
            MarketItem(key=key, name=name, enabled=show_flags[key])
            for key, name in DEFAULT_MARKET_LABELS.items()
        ]
    return AppSettings(
        stocks=stocks,
        holdings=holdings,
        boards=boards,
        markets=markets,
        show_gold=show_flags["gold"],
        show_brent=show_flags["brent"],
        show_nasdaq=show_flags["nasdaq"],
        show_shanghai=show_flags["shanghai"],
        opacity=max(0.0, min(1.0, float(raw.get("opacity", 1.0)))),
        scale=max(0.7, min(1.8, float(raw.get("scale", 1.0)))),
        always_on_top=bool(raw.get("always_on_top", True)),
        refresh_seconds=max(1, int(raw.get("refresh_seconds", 2))),
        window_x=_visible_position(raw.get("window_x"), DEFAULT_WINDOW_X),
        window_y=_visible_position(raw.get("window_y"), DEFAULT_WINDOW_Y),
        window_width=max(0, _visible_position(raw.get("window_width"), 0)),
        window_height=max(0, _visible_position(raw.get("window_height"), 0)),
        chart_width=max(240, min(900, _visible_position(raw.get("chart_width"), 360))),
        chart_height=max(147, min(550, _visible_position(raw.get("chart_height"), 220))),
        mini_percent=raw.get("mini_percent") is True,
        mini_x=raw.get("mini_x"), mini_y=raw.get("mini_y"),
        cash_balance=_safe_float(raw.get("cash_balance", 0)),
        last_view=normalize_view(raw.get("last_view", "watchlist")),
        start_with_windows=bool(raw.get("start_with_windows", False)),
        start_hidden=bool(raw.get("start_hidden", False)),
    )


def normalize_view(value: Any) -> str:
    view = str(value or "").strip().lower()
    return view if view in {"watchlist", "holdings"} else "watchlist"


def _visible_position(value: Any, fallback: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def save_settings(settings: AppSettings) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if CONFIG_PATH.exists():
        backup_dir = _backup_dir()
        backup_dir.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(CONFIG_PATH, backup_dir / f"settings-{_stamp()}.json")
            _prune_backups()
        except OSError:
            pass
    _write_settings_file(CONFIG_PATH, settings)


def settings_to_dict(settings: AppSettings) -> dict[str, Any]:
    data = asdict(settings)
    data["stocks"] = [asdict(item) for item in settings.stocks if item.has_content()]
    data["holdings"] = [asdict(item) for item in settings.holdings if item.has_content()]
    data["boards"] = [asdict(item) for item in settings.boards if item.has_content()]
    data["markets"] = [asdict(item) for item in settings.markets if item.has_content()]
    return data


def export_settings(settings: AppSettings, path: str | Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(settings_to_dict(settings), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def import_settings(path: str | Path) -> AppSettings:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("配置文件格式不正确")
    return settings_from_dict(raw)
