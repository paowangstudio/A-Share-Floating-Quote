import queue
import sys
import threading
import webbrowser
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, simpledialog, ttk

from .chart_data import (
    ChartTarget,
    board_chart_target,
    market_chart_target,
    stock_chart_target,
)
from .chart_popup import ChartPopup
from . import share_card
from .config import (
    AppSettings,
    BoardItem,
    HoldingItem,
    MarketItem,
    StockItem,
    export_settings,
    import_settings,
    load_settings,
    normalize_board_code,
    normalize_market_key,
    normalize_stock_code,
    normalize_view,
    save_settings,
)
from .diagnostics import LOG_PATH, log_exception
from .market_data import (
    BoardQuote,
    MARKET_INDICATORS,
    MarketIndicator,
    StockQuote,
    fetch_board_quotes,
    fetch_market_indicators,
    fetch_stock_quotes,
)
from .quote_cache import merge_quotes_with_cache
from .windowing import (
    apply_background_blur,
    clamp_window_position,
    clear_background_blur,
    close_wake_event,
    consume_wake_request,
    create_wake_event,
    desktop_luma_near,
    is_startup_enabled,
    place_window_behind,
    set_startup_enabled,
    snap_window_position,
    startup_command,
    virtual_screen_bounds,
    window_handle,
)
from .tray import TrayIcon


APP_VERSION = "v1.5.0"
REPO_URL = "https://github.com/1187574340yangping-hash/A-Share-Floating-Quote"
MIN_MAIN_SCALE = 0.5
MAX_MAIN_SCALE = 1.8
MAIN_RESIZE_HANDLE = 14
HIDDEN_DIALOG_X = -32000
HIDDEN_DIALOG_Y = -32000

BACKDROP_BG = "#0b0d0f"
TRANSPARENT_KEY = "#010203"
# Desktop tone used to blend panel backgrounds when opacity < 100%.
TINT_TARGET = (0x2B, 0x31, 0x38)
TITLE_BAND_BG = "#15181d"

# ---- 自适应毛玻璃 (v1.1.8) -------------------------------------------------
# 低于 100% 时窗口变成一块「毛玻璃」：背景色只取纯白或近黑，不再用中间灰
# （中间灰会同时压低文字与背景的对比，看起来像一片糊掉的灰板）。到底用白还是
# 黑，由窗口四周桌面的平均亮度决定；玻璃的浓度也会自动加厚，保证文字始终清楚。
FROST_LIGHT = (0xFF, 0xFF, 0xFF)
FROST_DARK = (0x0D, 0x11, 0x17)
DESKTOP_LUMA_UNKNOWN = 210.0
LUMA_SPLIT = 128.0
LUMA_HYSTERESIS = 12.0
# 文字与玻璃底之间至少保留的亮度差（对比度 ≈ 4.5:1）。
LUMA_TEXT_TARGET = 150.0
FROST_ALPHA_MIN = 0.0
FROST_ALPHA_MAX = 1.0
# 多久巡检一次桌面亮度（毫秒）。一次采样只是几十个 GetPixel，成本极低，
# 800ms 足够让面板「跟着桌面走」，又不至于太吵。
LUMA_SAMPLE_INTERVAL_MS = 800
# 拖动/缩放窗口时 Configure 事件很密集，停手 120ms 后立刻补一次采样，
# 这样把窗口拖到深色/浅色区域时几乎是即时反应，不用等下一次巡检。
LUMA_DEBOUNCE_MS = 120
# 亮度变化超过这个值才重绘，避免桌面轻微渐变导致面板一直闪。
LUMA_CHANGE_EPSILON = 3.0

# 微信风格标题栏配色。v1.2.0 起标题栏与列表是「同一块表面」：浅色时是一条
# 极浅的标题带（几乎和列表同色），半透明时和整窗一起变毛玻璃，不再是压在
# 上面的深色实条 —— 无边框窗口里那种深色条看起来会很割裂。
TITLE_BAND_BG = "#edf0f5"
TITLE_BG = TITLE_BAND_BG
TITLE_FG = "#1f2329"
TITLE_MUTED_FG = "#5b636b"
TITLE_BUTTON_TEXT = "#3c4043"
TITLE_BUTTON_HOVER = "#d5dbe2"
TITLE_BUTTON_HOVER_DARK = "#2b313a"
CLOSE_HOVER = "#e81123"
PIN_ACTIVE_FG = "#2f7ce0"
PIN_ACTIVE_FG_DARK = "#4ea1ff"
TAB_BG = "#e3e8ee"
TAB_FG = "#4b5563"
TAB_ACTIVE_BG = "#ffffff"
TAB_ACTIVE_FG = "#e84d2a"
DEFAULT_MAX_BODY_HEIGHT = 420
MAXIMIZED_BODY_MARGIN = 56
RESIZE_EDGE = 8
RESIZE_CURSORS = {
    "w": "sb_h_double_arrow",
    "e": "sb_h_double_arrow",
    "n": "sb_v_double_arrow",
    "s": "sb_v_double_arrow",
    "nw": "size_nw_se",
    "se": "size_nw_se",
    "ne": "size_ne_sw",
    "sw": "size_ne_sw",
    "wn": "size_nw_se",
    "ws": "size_ne_sw",
}
RESIZE_CURSOR_VALUES = frozenset(RESIZE_CURSORS.values()) | {"sizing"}
OPACITY_LEVELS = (1.0, 0.8, 0.6, 0.4, 0.2, 0.0)
GROUP_PALETTE = (
    "#4ea1ff",
    "#f5a623",
    "#7ed321",
    "#c07af4",
    "#ff6b81",
    "#2dd4bf",
    "#ffb74d",
    "#82aaff",
)
DEFAULT_GROUP_NAME = "个股"
STOCK_GROUP_NAME = "自选"
HOLDING_GROUP_NAME = "我的持仓"
MARKET_GROUP_NAME = "指数"
BOARD_GROUP_NAME = "板块"
CHIP_BG = "#e8eaed"
CHIP_FG = "#3c4043"
CHIP_BG_DARK = "#26313d"
CHIP_FG_INVERTED = "#eef2f7"
ROW_BG_A = "#ffffff"
ROW_BG_B = "#f1f4f8"
ROW_FG = "#1f2329"
ROW_MUTED_FG = "#6b7280"
# Text color used once the panel background has been tinted dark by the
# opacity slider, so labels stay readable instead of turning black-on-gray.
ROW_FG_INVERTED = "#eef2f7"
ROW_MUTED_FG_INVERTED = "#aab4c0"
# Brighter variants used once the background is dark, so the up/down colors
# stay readable instead of sinking into the tinted panel.
UP_COLOR = "#d44d4d"
DOWN_COLOR = "#29985b"
UP_COLOR_INVERTED = "#ff6b6b"
DOWN_COLOR_INVERTED = "#3ddc84"
NEUTRAL_COLOR = "#9fa5a9"
NEUTRAL_COLOR_INVERTED = "#c2c7cc"

# base fg -> (颜色在浅色玻璃上, 颜色在深色玻璃上). Every text widget is
# registered with its *base* colour; the adaptive frost picks the matching
# variant so contrast survives whatever desktop sits behind the window.
FG_PAIRS: dict[str, tuple[str, str]] = {
    ROW_FG: (ROW_FG, ROW_FG_INVERTED),
    ROW_MUTED_FG: (ROW_MUTED_FG, ROW_MUTED_FG_INVERTED),
    UP_COLOR: (UP_COLOR, UP_COLOR_INVERTED),
    DOWN_COLOR: (DOWN_COLOR, DOWN_COLOR_INVERTED),
    NEUTRAL_COLOR: (NEUTRAL_COLOR, NEUTRAL_COLOR_INVERTED),
    TITLE_FG: (TITLE_FG, ROW_FG_INVERTED),
    TITLE_MUTED_FG: (TITLE_MUTED_FG, ROW_MUTED_FG_INVERTED),
    TITLE_BUTTON_TEXT: (TITLE_BUTTON_TEXT, "#e6ebf0"),
    TAB_FG: (TAB_FG, "#c9d1d8"),
    TAB_ACTIVE_FG: (TAB_ACTIVE_FG, "#ff8a5c"),
}
# Backgrounds that become see-through (the transparent colour key) below 100%,
# so the frosted backdrop shows through instead of a solid rectangle.
PUNCHED_BACKGROUNDS = frozenset(
    {ROW_BG_A, ROW_BG_B, CHIP_BG, TITLE_BG, TAB_BG, TAB_ACTIVE_BG}
)


def opacity_from_middle_drag(start_opacity: float, dy: int) -> float:
    return round(max(0.0, min(1.0, start_opacity - dy * 0.003)), 2)


def scale_from_corner_drag(
    start_scale: float,
    start_width: int,
    start_height: int,
    dx: int,
    dy: int,
    corner: str,
) -> float:
    width_delta = dx if "e" in corner else -dx
    height_delta = dy if "s" in corner else -dy
    width_ratio = width_delta / max(1, start_width)
    height_ratio = height_delta / max(1, start_height)
    ratio = width_ratio if abs(width_ratio) >= abs(height_ratio) else height_ratio
    return round(max(MIN_MAIN_SCALE, min(MAX_MAIN_SCALE, start_scale * (1 + ratio))), 2)


def prepare_dialog_for_hidden_layout(dialog: tk.Toplevel, width: int, height: int) -> None:
    dialog.withdraw()
    try:
        dialog.attributes("-alpha", 0.0)
    except tk.TclError:
        pass
    dialog.geometry(f"{width}x{height}+{HIDDEN_DIALOG_X}+{HIDDEN_DIALOG_Y}")


def reveal_prepared_dialog(dialog: tk.Toplevel) -> None:
    try:
        dialog.attributes("-alpha", 1.0)
    except tk.TclError:
        pass


def focus_existing_panel(window: tk.Toplevel | None) -> bool:
    """Bring an already open panel forward instead of opening a duplicate.

    Deliberately avoids focus_force: stealing keyboard focus from whatever the
    user is typing in is exactly the "popup in front of me" annoyance.
    """
    if not isinstance(window, tk.Toplevel):
        return False
    try:
        if not window.winfo_exists():
            return False
        reveal_prepared_dialog(window)
        if window.state() == "iconic":
            window.deiconify()
        window.lift()
        return True
    except tk.TclError:
        return False


class StockFloaterApp:
    def __init__(self) -> None:
        self.settings = load_settings()
        self.icon_path = self._resource_path("assets/app_icon.ico")
        self.root = tk.Tk()
        self.root.report_callback_exception = self.report_callback_exception
        self._closing = False
        self._hidden = False
        self._tray = None
        self._tray_job = None
        self._wake_job = None
        self._clock_job = None
        self._backdrop_geometry = None
        self._backdrop_band_height = None
        self._desktop_luma: float | None = None
        self._desktop_spread: float | None = None
        self._frost_is_light: bool | None = None
        self._sampling_luma = False
        self._luma_job: str | None = None
        self._luma_debounce_job: str | None = None
        self._active_view = normalize_view(getattr(self.settings, "last_view", "watchlist"))
        self._last_quote_update: datetime | None = None
        self._quote_failed = False
        self._drag_job: str | None = None
        self._pending_drag_position: tuple[int, int] | None = None
        self.root.title("小窗")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", self.settings.always_on_top)
        self.root.attributes("-transparentcolor", TRANSPARENT_KEY)
        self.root.attributes("-alpha", 1.0)
        self.root.configure(bg=TRANSPARENT_KEY)
        if self.settings.window_width > 0 and self.settings.window_height > 0:
            self.root.geometry(
                f"{self.settings.window_width}x{self.settings.window_height}"
                f"+{self.settings.window_x}+{self.settings.window_y}"
            )
        else:
            self.root.geometry(f"+{self.settings.window_x}+{self.settings.window_y}")
        self._compact = True
        self._peek = False
        self._mini_xy = (getattr(self.settings,'mini_x',None),getattr(self.settings,'mini_y',None))
        if None in self._mini_xy:
            self._mini_xy = (max(0,self.root.winfo_screenwidth()-252), 90)
        self.root.geometry("224x28+%d+%d" % self._mini_xy)
        self._apply_window_icon(self.root)

        # Background-only translucency: text stays fully opaque on root, while
        # this separate backdrop carries the adjustable alpha.
        self.backdrop = tk.Toplevel(self.root)
        self.backdrop.overrideredirect(True)
        self.backdrop.attributes("-topmost", self.settings.always_on_top)
        # 不禁用背景窗：主文字层被透明色抠除的区域会把鼠标事件交给它。
        # 背景窗随后把右键/滚轮转回主窗口逻辑，否则半透明空白处右键会丢失。
        self.backdrop.configure(bg=self._frost_color())
        self.backdrop.geometry(self.root.geometry())
        self._stack_backdrop()

        self.quote_queue: queue.Queue[
            tuple[dict[str, StockQuote], dict[str, BoardQuote], dict[str, MarketIndicator]]
        ] = queue.Queue()
        self.row_widgets: list[dict[str, object]] = []
        self.drag_start: tuple[int, int, int, int] | None = None
        self.drag_moved = False
        self.opacity_drag_start: tuple[int, float] | None = None
        self.scale_drag_start: tuple[int, int, float, int, int, int, int, str] | None = None
        self._title_drag_start: tuple[int, int, int, int] | None = None
        self._window_resize_start: tuple[int, int, int, int, int, int, str] | None = None
        self._maximized = False
        self._restore_geometry: str | None = None
        self._scroll_updating = False
        self._resize_cursor_widgets: set[tk.Widget] = set()
        self._current_resize_cursor = ""
        self.refresh_job: str | None = None
        self.refresh_inflight = False
        self.refresh_pending = False
        self.last_stock_quotes: dict[str, StockQuote] = {}
        self.last_board_quotes: dict[str, BoardQuote] = {}
        self.last_market_quotes: dict[str, MarketIndicator] = {}
        self.row_layout_signature: tuple | None = None
        self.panels: dict[str, tk.Toplevel] = {}
        self.chart_popup = ChartPopup(self.root, self.settings, save_settings)
        # Widgets whose background / foreground must follow the opacity slider.
        # Declared before any widget is built because the title bar and the
        # view tabs register themselves as they are created.
        self._tint_widgets: list[tuple[tk.Widget, str]] = []
        self._fg_widgets: list[tuple[tk.Widget, str, str]] = []
        # Widgets that must stay clickable while the panel is see-through.
        # A transparent colour key is click-through on Windows, so these get the
        # glass colour itself as an opaque tile: invisible, but hittable.
        self._opaque_fill: set[tk.Widget] = set()
        self._native_blur = False
        self._line_height_cache: dict[tuple[int, float], int] = {}

        # 内容整体让开 RESIZE_EDGE 的缩放边框，否则顶部边框会盖住标题栏第一行
        # 字的上半截（用户反馈的「抬头看不见了」）。可视面积不变：之前那 8px
        # 本来也是被边框压住的。
        shell = tk.Frame(self.root, bg=TRANSPARENT_KEY)
        shell.pack(
            fill="both",
            expand=True,
            padx=RESIZE_EDGE,
            pady=RESIZE_EDGE,
        )

        self.title_bar = tk.Frame(shell, bg=TITLE_BG, height=self._title_bar_height())
        self.title_bar.pack(side="top", fill="x")
        self.title_bar.pack_propagate(False)

        self.drag_handle = tk.Label(
            self.title_bar,
            text="⠿",
            bg=TITLE_BG,
            fg=TITLE_MUTED_FG,
            font=self._font(16, weight="bold"),
            padx=max(10, self._scaled(10)),
            cursor="fleur",
        )
        self.drag_handle.pack(side="left", fill="y")
        self._bind_title_drag(self.drag_handle)

        self.title_label = tk.Label(
            self.title_bar,
            text="A股盯盘",
            bg=TITLE_BG,
            fg=TITLE_FG,
            font=self._font(10),
            padx=self._scaled(6),
        )
        self.title_label.pack(side="left", fill="y")
        self._bind_title_drag(self.title_label)
        self.status_label = tk.Label(
            self.title_bar,
            text="行情 --:--",
            bg=TITLE_BG,
            fg="#9aa4ad",
            font=self._font(9),
            padx=self._scaled(8),
        )
        self.status_label.pack(side="left", fill="y")
        self._bind_title_drag(self.status_label)

        title_buttons = tk.Frame(self.title_bar, bg=TITLE_BG)
        self.title_buttons = title_buttons
        title_buttons.pack(side="right", fill="y")
        self.close_button = self._create_title_button(title_buttons, "×", self.close, danger=True)
        self.opacity_button = self._create_title_button(title_buttons, "◐", self.cycle_opacity)
        self.max_button = self._create_title_button(title_buttons, "□", self.toggle_maximize)
        self.min_button = self._create_title_button(title_buttons, "—", self.minimize_window)
        self.pin_button = self._create_title_button(
            title_buttons, "📌", self.toggle_topmost, active=self.settings.always_on_top
        )
        self.help_button = self._create_title_button(title_buttons, "?", self.open_help)
        self._bind_title_drag(self.title_bar)

        self.info_bar = tk.Frame(shell, bg=TITLE_BG, height=self._info_bar_height())
        self.info_bar.pack(side="top", fill="x")
        self.info_bar.pack_propagate(False)
        self.clock_label = tk.Label(
            self.info_bar,
            text="",
            bg=TITLE_BG,
            fg="#9aa4ad",
            font=self._font(7),
            anchor="w",
        )
        self.clock_label.pack(side="left", fill="y", padx=self._scaled(8))
        self.session_label = tk.Label(
            self.info_bar,
            text="",
            bg=TITLE_BG,
            fg="#9aa4ad",
            font=self._font(7),
            anchor="e",
        )
        self.session_label.pack(side="right", fill="y", padx=self._scaled(8))
        for widget in (self.info_bar, self.clock_label, self.session_label):
            self._bind_title_drag(widget)

        body = tk.Frame(shell, bg=TRANSPARENT_KEY)
        self.body_frame = body
        body.pack(side="top", fill="both", expand=True)

        self.view_tabs = tk.Frame(body, bg=TRANSPARENT_KEY, height=self._tab_bar_height())
        self.view_tabs.pack(side="top", fill="x", padx=self._scaled(6), pady=(self._scaled(3), 0))
        self.view_tabs.pack_propagate(False)
        self.watchlist_tab = self._create_view_tab(self.view_tabs, "自选", "watchlist")
        self.holdings_tab = self._create_view_tab(self.view_tabs, "我的持仓", "holdings")
        self._update_view_tabs()

        self.canvas = tk.Canvas(body, bg=ROW_BG_B, highlightthickness=0, bd=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        try:
            scroll_style = ttk.Style(self.root)
            scroll_style.configure(
                "Vertical.TScrollbar",
                background="#8a94a0",
                troughcolor="#e9edf2",
                bordercolor="#e9edf2",
                arrowcolor="#4b5563",
            )
        except tk.TclError:
            pass
        self.canvas.configure(yscrollcommand=self._on_scrollbar)

        self.container = tk.Frame(
            self.canvas,
            bg=ROW_BG_B,
            padx=self._scaled(6),
            pady=self._scaled(4),
        )
        # Backgrounds that must follow the opacity slider (text colors never do).
        self._tint_bg_widget(self.container, ROW_BG_B)
        self._tint_bg_widget(self.canvas, ROW_BG_B)
        # 标题栏、信息条、页签也一起半透明（v1.1.8）：边框不再是一条死板实色，
        # 而是和行情列表同一块毛玻璃，整窗浑然一体。
        for frame in (self.title_bar, self.info_bar, self.title_buttons):
            self._tint_bg_widget(frame, TITLE_BG)
        for label, base_fg in (
            (self.drag_handle, TITLE_MUTED_FG),
            (self.title_label, TITLE_FG),
            (self.status_label, TITLE_MUTED_FG),
            (self.clock_label, TITLE_MUTED_FG),
            (self.session_label, TITLE_MUTED_FG),
        ):
            self._tint_fg_widget(label, TITLE_BG, base_fg)
            self._opaque_fill.add(label)
        for button in (
            self.close_button,
            self.opacity_button,
            self.max_button,
            self.min_button,
            self.pin_button,
            self.help_button,
        ):
            self._tint_fg_widget(button, TITLE_BG, TITLE_BUTTON_TEXT)
            self._opaque_fill.add(button)
        # 顶部两行必须是一整块连续色带。若只给文字和按钮保留命中底，
        # 半透明时就会出现一块有色、一块透空的碎片感。
        self._header_band_widgets = (
            self.title_bar,
            self.title_buttons,
            self.drag_handle,
            self.title_label,
            self.status_label,
            self.help_button,
            self.pin_button,
            self.min_button,
            self.max_button,
            self.opacity_button,
            self.close_button,
            self.info_bar,
            self.clock_label,
            self.session_label,
        )
        self.canvas_window = self.canvas.create_window(
            (0, 0), window=self.container, anchor="nw"
        )
        self.container.bind("<Configure>", self._on_container_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.container.bind("<MouseWheel>", self._on_mousewheel, add="+")
        self.view_tabs.bind("<MouseWheel>", self._on_mousewheel, add="+")
        self._bind_middle_opacity(self.container)
        self._bind_main_resize(self.container)

        self.startup_var = tk.BooleanVar(value=is_startup_enabled())
        self.start_hidden_var = tk.BooleanVar(value=self.settings.start_hidden)
        self.menu = tk.Menu(self.root, tearoff=False)
        self.menu.add_command(label="分享收益图片…",command=self._open_share)
        self.menu.add_command(label="截图导入持仓…",command=self._import_picture)
        self.menu.add_command(label="快速添加持仓...", command=self.open_holding_editor)
        self.menu.add_command(label="设置", command=self.open_settings)
        self.menu.add_command(label="缩放", command=self.open_scale)
        self.menu.add_command(label="透明度", command=self.open_opacity)
        self.menu.add_separator()
        self.menu.add_command(label="立即刷新", command=self.request_refresh)
        self.menu.add_command(label="回到屏幕内", command=self.reset_window_position)
        self.menu.add_command(label="置顶/取消置顶", command=self.toggle_topmost)
        self.menu.add_separator()
        self.menu.add_checkbutton(label="开机启动", variable=self.startup_var, command=self.toggle_startup)
        self.menu.add_checkbutton(
            label="启动后隐藏到托盘", variable=self.start_hidden_var, command=self.toggle_start_hidden
        )
        self.menu.add_command(label="查看异常日志", command=self.open_error_log)
        self.menu.add_separator()
        self.menu.add_command(label="退出", command=self.close)

        self.root.bind("<ButtonPress-3>", self.start_right_drag)
        self.root.bind("<B3-Motion>", self.on_right_drag)
        self.root.bind("<ButtonRelease-3>", self.finish_right_drag)
        self.backdrop.bind("<ButtonPress-3>", self.start_right_drag)
        self.backdrop.bind("<B3-Motion>", self.on_right_drag)
        self.backdrop.bind("<ButtonRelease-3>", self.finish_right_drag)
        self.backdrop.bind("<MouseWheel>", self._on_mousewheel)
        self._bind_middle_opacity(self.root)
        self._bind_main_resize(self.root)
        self.root.bind("<Configure>", self._sync_backdrop, add="+")
        self.root.bind("<Map>", self._on_root_map, add="+")
        self.root.bind("<F1>", lambda _event: self.open_help())
        self.root.bind("<Control-comma>", lambda _event: self.open_settings())
        self.root.bind("<Control-r>", lambda _event: self.request_refresh())
        self.root.bind("<Control-Tab>", self._toggle_active_view)
        self.root.bind("<Control-h>", lambda _event: self.minimize_window())
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        # Solid hit targets avoid transparent-color click-through at the edges.
        # 无边框（v1.2.0）：这圈热区不再画成黑框，而是取「紧挨着它的内容颜色」，
        # 100% 时和标题栏/列表同色，半透明时和玻璃同色 —— 看上去就是没有边框。
        self._edge_frames = []
        for edge, placement, base in (
            ('w', dict(x=0, y=0, width=RESIZE_EDGE, relheight=1), ROW_BG_B),
            ('e', dict(relx=1, x=-RESIZE_EDGE, y=0, width=RESIZE_EDGE, relheight=1), ROW_BG_B),
            ('n', dict(x=0, y=0, relwidth=1, height=RESIZE_EDGE), TITLE_BG),
            ('s', dict(x=0, rely=1, y=-RESIZE_EDGE, relwidth=1, height=RESIZE_EDGE), ROW_BG_B),
        ):
            frame = tk.Frame(self.root, bg=base, cursor=RESIZE_CURSORS[edge])
            frame._edge_base = base
            frame.place(**placement)
            self._bind_main_resize(frame)
            self._edge_frames.append(frame)
        try:
            self._tray = TrayIcon(self.icon_path)
        except OSError as exc:
            self._tray_error = str(exc)
        self.mini = tk.Canvas(self.root,highlightthickness=0,bd=0,bg="#f2f4f6")
        self._share=None
        self.mini.bind("<Control-Button-1>",lambda e:self._open_share() or "break")
        self.mini.bind("<Enter>",lambda e:self._peek_mode(True))
        self.mini.bind("<Leave>",lambda e:self._peek_mode(False))
        self.mini.bind("<ButtonPress-1>",self.start_title_drag)
        self.mini.bind("<B1-Motion>",self.on_title_drag)
        self.mini.bind("<ButtonRelease-1>",self._mini_release)
        self.mini.bind("<Double-Button-1>",self._full_mode)
        self._mini_menu=tk.Menu(self.root,tearoff=False)
        self._mini_menu.add_command(label="复制遮敏图",command=self._quick_copy)
        self._mini_menu.add_command(label="分享预览…",command=self._open_share)
        self._mini_menu.add_command(label="截图导入持仓…",command=self._import_picture)
        self._mini_menu.add_separator()
        self._percent_choice=tk.BooleanVar(self.root,value=self.settings.mini_percent)
        for caption,mode in (("金额模式",False),("百分比模式",True)):
            self._mini_menu.add_radiobutton(label=caption,variable=self._percent_choice,
                                            value=mode,command=self._change_mini_unit)
        self._mini_menu.add_separator()
        self._mini_menu.add_command(label="隐藏小窗",command=self.minimize_window)
        self._mini_menu.add_cascade(label="更多",menu=self.menu)
        self.mini.bind("<ButtonPress-3>",lambda e:"break")
        self.mini.bind("<Shift-ButtonPress-3>",self._quick_hide)
        self.mini.bind("<ButtonRelease-3>",self._mini_popup)
        self.mini.bind("<Shift-ButtonRelease-3>",lambda e:"break")
        self.mini.bind("<B3-Motion>",lambda e:"break")
        self.root.bind("<Escape>",lambda e:self._quick_hide(e) if self._compact else self._small_mode())
        self.title_label.bind("<Double-Button-1>",lambda e:self._small_mode())
        self._small_mode()
        self._tray_job = self.root.after(100, self._poll_tray)
        create_wake_event()
        self._wake_job = self.root.after(250, self._poll_wake)
        self._apply_opacity()
        self._sync_backdrop()
        # 首次量一次标题栏高度，保证缩放再小也装得下文字（抬头不会被切）。
        self.root.update_idletasks()
        self._fit_chrome_heights()
        # Register the native blur once the window is mapped, then start the
        # adaptive desktop-luma sampling loop (自适应半透明).
        self.root.after(120, self._apply_opacity)
        self.root.after(200, self._poll_desktop_luma)

    def run(self) -> None:
        self._update_clock()
        self.render_rows({})
        self._ensure_root_visible(save=True)
        # Never auto-open the settings panel: a popup stealing focus while the
        # user is working is worse than an empty list showing a hint row.
        if self.settings.start_hidden:
            self._hide_on_startup()
        self.refresh_quotes()
        self.root.mainloop()

    def _hide_on_startup(self) -> None:
        """Hide to tray on launch when configured; never pop up an error."""
        try:
            tray = self._tray
            if tray is None:
                tray = TrayIcon(self.icon_path)
                self._tray = tray
            if not tray.ensure():
                return
            self._hidden = True
            self.root.withdraw()
            backdrop = getattr(self, "backdrop", None)
            if backdrop is not None:
                backdrop.withdraw()
        except (OSError, tk.TclError):
            pass

    def report_callback_exception(self, exc, val, tb) -> None:
        """Log Tk callback errors to file instead of popping up dialogs."""
        try:
            log_exception(exc if exc is not None else type(val), val, tb, "tk")
        except Exception:
            pass

    def toggle_startup(self) -> None:
        enabled = bool(self.startup_var.get())
        if not set_startup_enabled(enabled, startup_command()):
            self.startup_var.set(not enabled)
            messagebox.showerror(
                "开机启动",
                "无法修改开机启动设置，请检查系统权限或安全软件限制。",
                parent=self.root,
            )
            return
        self.settings.start_with_windows = enabled
        save_settings(self.settings)

    def toggle_start_hidden(self) -> None:
        self.settings.start_hidden = bool(self.start_hidden_var.get())
        save_settings(self.settings)

    def open_error_log(self) -> None:
        path = Path(LOG_PATH)
        if not path.exists():
            messagebox.showinfo("异常日志", "暂无异常记录。", parent=self.root)
            return
        try:
            webbrowser.open(path.as_uri())
        except (OSError, ValueError):
            messagebox.showinfo("异常日志", f"日志位置：{path}", parent=self.root)

    def render_rows(self, quotes: dict[str, StockQuote]) -> None:
        self.render_all_rows(quotes or self.last_stock_quotes, self.last_board_quotes, self.last_market_quotes)

    def render_all_rows(
        self,
        quotes: dict[str, StockQuote],
        board_quotes: dict[str, BoardQuote],
        market_quotes: dict[str, MarketIndicator],
    ) -> None:
        stocks = self._visible_items()
        holdings = self._visible_holdings()
        boards = self._visible_boards()
        market_items = self._visible_market_items()
        rows = self._build_render_rows(
            stocks, boards, market_items, quotes, board_quotes, market_quotes, holdings, self._active_view
        )
        layout_signature = self._row_layout_signature(rows)
        if layout_signature != self.row_layout_signature:
            self._rebuild_render_rows(rows)
            self.row_layout_signature = layout_signature
        else:
            self._update_render_rows(rows)
        self.root.update_idletasks()
        self._update_scroll_region()
        if self._compact:
            self._draw_mini(quotes)

    def _dismiss_share(self):
        if self._share:
            self._share.destroy()
            self._share=None

    def _open_share(self):
        if self._hidden: return
        if self._share:
            self._share.lift()
            return
        from tkinter import filedialog
        from PIL import ImageTk
        self._peek_mode(False)
        w=self._share=tk.Toplevel(self.root)
        w.title("分享预览")
        w.resizable(False,False)
        w.attributes("-topmost",True)
        w.configure(bg="#eef1f6")
        w.protocol("WM_DELETE_WINDOW",self._dismiss_share)
        w.bind("<Escape>",lambda e:self._dismiss_share())
        w.bind("<Button-3>",self._quick_hide)
        hs=self._visible_holdings()
        rows=[self._position(h,self.last_stock_quotes.get(self._holding_key(h))) for h in hs]
        when=(self._last_quote_update or datetime.now()).strftime("%Y.%m.%d   %H:%M")
        cached=getattr(self,"_holding_cache",False) or self._quote_failed
        bar=tk.Frame(w,bg="#eef1f6")
        bar.pack(fill="x",padx=12,pady=(12,0))
        preview=tk.Label(w,bg="#eef1f6",bd=0)
        preview.pack()
        status=tk.Label(w,bg="#eef1f6",fg="#495970",font=("Microsoft YaHei UI",9))
        status.pack()
        actions=tk.Frame(w,bg="#eef1f6")
        actions.pack(pady=12)
        def copy():
            try:
                share_card.clipboard(preview.source,w.winfo_id())
                status.configure(text="已复制图片，可直接粘贴")
            except OSError:
                status.configure(text="剪贴板正忙，请重试或保存图片")
        def save():
            path=filedialog.asksaveasfilename(parent=w,defaultextension=".png",initialfile="收益记录.png",filetypes=[("PNG","*.png")])
            if path:
                try:
                    preview.source.save(path,"PNG")
                    status.configure(text="图片已保存")
                except OSError:
                    status.configure(text="保存失败，请换一个位置")
        def btn(parent,title,fn):
            b=tk.Button(parent,text=title,command=fn,relief="flat",bd=0,bg="white",fg="#293d59",font=("Microsoft YaHei UI",10),padx=13,pady=6,cursor="hand2")
            b.pack(side="left",padx=3)
            return b
        opts=tk.Frame(w,bg="#eef1f6")
        opts.pack(before=preview,pady=6)
        flags=[tk.BooleanVar(w,value=False) for _ in range(3)]
        def paint(mode):
            for i,b in enumerate(tabs):
                b.configure(bg="#304969" if i==mode else "white",fg="white" if i==mode else "#293d59")
            for check in checks: check.configure(state="normal" if mode==0 else "disabled")
            vals=share_card.metrics(hs,rows,mode==1)
            if mode==0:
                preview.source=share_card.table(hs,rows,when,cached,*(v.get() for v in flags))
            else:
                preview.source=share_card.card(vals,mode==1,when,cached)
            img=preview.source.copy()
            img.thumbnail((450,max(250,w.winfo_screenheight()-300)))
            preview.photo=ImageTk.PhotoImage(img,master=w)
            preview.configure(image=preview.photo)
            ready=None not in vals
            for b in (cp,sv): b.configure(state="normal" if ready else "disabled")
            info="已显示："+"、".join(t for t,v in zip(labels,flags) if v.get()) if any(v.get() for v in flags) else "已隐藏名称、市值和盈亏金额"
            status.configure(text=([info,"仅分享整体收益率","仅分享整体盈亏金额"][mode] if ready else "行情不完整，请刷新后重新打开"))
            w.update_idletasks()
            w.geometry("+%d+%d"%(max(0,min(self.root.winfo_x(),w.winfo_screenwidth()-w.winfo_width()-15)),max(30,min(self.root.winfo_y()+34,w.winfo_screenheight()-w.winfo_height()-75))))
        tabs=[btn(bar,t,lambda i=i:paint(i)) for i,t in enumerate(["持仓明细","只晒收益率","只晒金额"])]
        labels=["名称","盈亏金额","持仓市值"]
        checks=[]
        for name,var in zip(labels,flags):
            check=tk.Checkbutton(opts,text="显示"+name,variable=var,command=lambda:paint(0),bg="#eef1f6",font=("Microsoft YaHei UI",10))
            check.pack(side="left",padx=4)
            checks.append(check)
        cp=btn(actions,"复制图片",copy)
        sv=btn(actions,"保存 PNG",save)
        btn(actions,"关闭",self._dismiss_share)
        paint(0)
        w.update_idletasks()
        x=max(0,min(self.root.winfo_x(),w.winfo_screenwidth()-w.winfo_width()-14))
        y=max(30,min(self.root.winfo_y()+34,w.winfo_screenheight()-w.winfo_height()-70))
        w.geometry(f"+{x}+{y}")
        w.focus_set()

    def _import_picture(self):
        from .ocr_import import open_import
        open_import(self)

    def _mini_popup(self,event):
        try:
            self._mini_menu.tk_popup(event.x_root,event.y_root)
        finally:
            self._mini_menu.grab_release()
        return "break"

    def _quick_copy(self):
        hs=self._visible_holdings()
        rows=[self._position(h,self.last_stock_quotes.get(self._holding_key(h))) for h in hs]
        if None in share_card.metrics(hs,rows,True):
            msg="行情不全 · 未复制"
        else:
            stamp=(self._last_quote_update or datetime.now()).strftime("%Y.%m.%d   %H:%M")
            try:
                image=share_card.table(hs,rows,stamp,self._quote_failed,
                                       names=False,amounts=False,assets=False)
                share_card.clipboard(image,self.root.winfo_id())
                msg="已复制遮敏图"
            except OSError:
                msg="复制失败 · 请重试"
        c=self.mini
        c.delete("copy_notice")
        box=c.create_rectangle(0,0,224,28,fill="#f2f4f6",outline="",tags="copy_notice")
        line=c.create_text(112,14,text=msg,fill="#425062",font=("Microsoft YaHei UI",-14),tags="copy_notice")
        c.after(1150,lambda:c.delete(box,line))
        return "break"

    def _quick_hide(self,e):
        self._peek_mode(False)
        self.minimize_window()
        return "break"

    def _mini_release(self,e):
        self._title_drag_start=None
        if self._drag_job is not None:
            self.root.after_cancel(self._drag_job)
            self._flush_title_drag()
        self._mini_xy=(self.root.winfo_x(),self.root.winfo_y())
        self.settings.mini_x,self.settings.mini_y=self._mini_xy
        save_settings(self.settings)
        return "break"

    def _small_mode(self):
        if not self._compact:
            if self._maximized:
                self.toggle_maximize()
            self._save_window_geometry()
        self._compact=True
        self._peek=False
        self.mini.place(x=0,y=0,relwidth=1,relheight=1)
        self.mini.tk.call("raise",self.mini._w)
        self.root.geometry("224x28+%d+%d" % self._mini_xy)
        self._draw_mini(self.last_stock_quotes)
        self._ensure_root_visible()
        return "break"

    def _full_mode(self,e):
        self._title_drag_start=None
        self._compact=False
        self._peek=False
        self.mini.place_forget()
        s=self.settings
        self.root.geometry("%dx%d+%d+%d"%(s.window_width or 730,s.window_height or 780,s.window_x,s.window_y))
        self.root.focus_set()
        self._ensure_root_visible()
        return "break"

    def _peek_mode(self,on):
        if not self._compact or self._peek==on or (on and self._title_drag_start):
            return
        self._peek=on
        self._draw_mini(self.last_stock_quotes)

    def _change_mini_unit(self):
        self.settings.mini_percent=self._percent_choice.get()
        self._draw_mini(self.last_stock_quotes)
        save_settings(self.settings)

    def _draw_mini(self,quotes):
        c=self.mini
        c.delete("all")
        hs=self._visible_holdings()
        rows=[self._position(h,quotes.get(self._holding_key(h))) for h in hs]
        def label(x,y,t,anchor="w",fg="#425062"):
            c.create_text(x,y,text=t,fill=fg,font=("Microsoft YaHei UI",-14),anchor=anchor)
        def tone(value):
            if value is None or round(value, 2) == 0:
                return "#425062"
            return "#b83d44" if value > 0 else "#107654"
        percent=self.settings.mini_percent
        values=share_card.metrics(hs,rows,percent)
        for (x,right,title),value in zip(((9,99,"今"),(117,215,"持")),values):
            label(x,14,title,fg="#697586")
            t=share_card.number(value,percent)
            item=c.create_text(right,14,text=t,anchor="e",fill=tone(value),font=("Microsoft YaHei UI",-14))
            for size in range(13,7,-1):
                if c.bbox(item)[0]>=x+16:break
                c.itemconfigure(item,font=("Microsoft YaHei UI",-size))
        height=28
        if self._peek:
            for h,r in zip(hs,rows):
                c.create_line(8,height,216,height,fill="#e0e5ea")
                name=h.name.split("ETF")[0][:5] or h.code[-6:]
                label(9,height+13,name)
                label(135,height+13,f"{r[1]:.3f}" if r[1] else "—","e",tone(r[4]))
                change=r[4] if percent else r[5]
                item=c.create_text(215,height+13,text=share_card.number(change,percent),
                                   anchor="e",fill=tone(change),font=("Microsoft YaHei UI",-14))
                for size in range(13,7,-1):
                    if c.bbox(item)[0]>=139:break
                    c.itemconfigure(item,font=("Microsoft YaHei UI",-size))
                height+=26
        self.root.geometry(f"224x{height}")

    def _build_render_rows(
        self,
        stocks: list[StockItem],
        boards: list[BoardItem],
        market_items: list[MarketItem],
        quotes: dict[str, StockQuote],
        board_quotes: dict[str, BoardQuote],
        market_quotes: dict[str, MarketIndicator],
        holdings: list[HoldingItem] | None = None,
        view: str | None = None,
    ) -> list[dict[str, object]]:
        holdings = holdings if holdings is not None else self._visible_holdings()
        show_holdings = view in {None, "holdings"}
        show_watchlist = view in {None, "watchlist"}
        rows: list[dict[str, object]] = []
        row_index = 0
        color_index = 0

        def next_color() -> str:
            nonlocal color_index
            color = GROUP_PALETTE[color_index % len(GROUP_PALETTE)]
            color_index += 1
            return color

        def group_items(items: list, default_name: str) -> list[tuple[str, list]]:
            grouped: dict[str, list] = {}
            for position, item in enumerate(items, start=1):
                name = (getattr(item, "group", "") or default_name).strip() or default_name
                if isinstance(item, StockItem) and name in {"自选股", DEFAULT_GROUP_NAME}:
                    name = STOCK_GROUP_NAME
                grouped.setdefault(name, []).append((position, item))
            return list(grouped.items())

        if show_holdings:
            accent = next_color()
        if show_holdings and not holdings:
            rows.append(
                {"kind": "section", "key": "section:holdings", "text": "我的持仓", "accent": accent}
            )
        if show_holdings and holdings:
            base_text, profit_text, profit_fg = self._holdings_summary(holdings, quotes)
            rows.append(
                {
                    "kind": "summary",
                    "key": "summary:holdings", "positions": [self._position(h, quotes.get(self._holding_key(h))) for h in holdings],
                    "text": f"{base_text} | {profit_text}",
                    "base_text": base_text,
                    "profit_text": profit_text,
                    "profit_fg": profit_fg,
                }
            )
            holding_groups = group_items(holdings, HOLDING_GROUP_NAME)
            holding_index = 0
            for group_name, members in holding_groups:
                if group_name != HOLDING_GROUP_NAME:
                    rows.append(
                        {
                            "kind": "section",
                            "key": f"section:holding:{group_name}",
                            "text": group_name,
                            "accent": accent,
                        }
                    )
                for position, holding in members:
                    row_index += 1
                    holding_index += 1
                    holding_key = self._holding_key(holding)
                    quote = quotes.get(holding_key)
                    profit_text, profit_fg, detail_text = self._holding_display(holding, quote)
                    rows.append(
                        {
                            "kind": "holding", "position": self._position(holding,quote),
                            "key": f"holding:{position}:{holding_key}",
                            "index": row_index,
                            "accent": accent,
                            "name": holding.name or (quote.name if quote else "") or holding.code,
                            "price_text": self._holding_price_display(quote),
                            "percent_text": profit_text,
                            "percent_fg": profit_fg,
                            "detail_text": detail_text,
                            "item": holding,
                            "chart_target": stock_chart_target(StockItem(holding.code, holding.name), quote),
                        }
                    )
        elif show_holdings:
            rows.append({"kind": "empty", "key": "empty:holdings", "text": "右键设置 → 添加持仓"})

        stock_groups = group_items(stocks, STOCK_GROUP_NAME)
        if show_watchlist and not stock_groups:
            accent = next_color()
            rows.append({"kind": "section", "key": "section:stock:自选", "text": "自选", "accent": accent})
            rows.append({"kind": "empty", "key": "empty:stocks", "text": "右键设置 → 添加自选"})
        for group_name, members in (stock_groups if show_watchlist else []):
            accent = next_color()
            rows.append(
                {"kind": "section", "key": f"section:stock:{group_name}", "text": group_name, "accent": accent}
            )
            for position, stock in members:
                row_index += 1
                stock_key = self._stock_key(stock)
                quote = quotes.get(stock_key)
                percent_text, fg = self._percent_display(quote)
                rows.append(
                    {
                        "kind": "quote",
                        "key": f"stock:{position}:{stock_key}",
                        "index": row_index,
                        "accent": accent,
                        "name": self._display_name(position, stock, quote),
                        "price_text": self._price_display(quote, stock),
                        "percent_text": percent_text,
                        "percent_fg": fg,
                        "item": stock,
                        "chart_target": stock_chart_target(stock, quote),
                    }
                )

        for group_name, members in group_items(market_items if show_watchlist else [], MARKET_GROUP_NAME):
            accent = next_color()
            rows.append(
                {
                    "kind": "section",
                    "key": f"section:market:{group_name}",
                    "text": group_name,
                    "accent": accent,
                }
            )
            for _position, item in members:
                row_index += 1
                key = item.key
                quote = market_quotes.get(key)
                resolved_name = self._market_display_name(key, quote)
                name = str(row_index) if item.name_hidden else (item.name or resolved_name)
                percent_text, fg = self._percent_display(quote)
                rows.append(
                    {
                        "kind": "market",
                        "key": f"market:{row_index}:{key}",
                        "index": row_index,
                        "accent": accent,
                        "name": name,
                        "price_text": "" if item.price_hidden else self._market_price_display(quote),
                        "percent_text": percent_text,
                        "percent_fg": fg,
                        "item": item,
                        "chart_target": market_chart_target(key, resolved_name),
                    }
                )

        for group_name, members in group_items(boards if show_watchlist else [], BOARD_GROUP_NAME):
            accent = next_color()
            rows.append(
                {"kind": "section", "key": f"section:board:{group_name}", "text": group_name, "accent": accent}
            )
            for position, board in members:
                row_index += 1
                board_key = self._board_key(board)
                quote = board_quotes.get(board_key)
                percent_text, fg = self._percent_display(quote)
                rows.append(
                    {
                        "kind": "quote",
                        "key": f"board:{position}:{board_key}",
                        "index": row_index,
                        "accent": accent,
                        "name": self._display_board_name(position, board, quote),
                        "price_text": self._price_display(quote, board),
                        "percent_text": percent_text,
                        "percent_fg": fg,
                        "item": board,
                        "chart_target": board_chart_target(board, quote),
                    }
                )
        return rows

    def _row_layout_signature(self, rows: list[dict[str, object]]) -> tuple:
        return tuple((row["kind"], row["key"], bool(row.get("price_text")), bool(row.get("detail_text"))) for row in rows)

    def _rebuild_render_rows(self, rows: list[dict[str, object]]) -> None:
        for widgets in self.row_widgets:
            root = widgets.get("root")
            if isinstance(root, tk.Widget):
                root.destroy()
        self.row_widgets.clear()

        for row_data in rows:
            kind = row_data["kind"]
            if kind in ("summary", "holding"):
                self.row_widgets.append(self._portfolio_row(row_data))
            elif kind == "section":
                self.row_widgets.append(self._create_section_row(row_data))
            elif kind == "summary":
                self.row_widgets.append(self._create_summary_row(row_data))
            elif kind == "empty":
                self.row_widgets.append(self._create_empty_row(row_data))
            elif kind == "market":
                self.row_widgets.append(self._create_market_row(row_data))
            else:
                self.row_widgets.append(self._create_quote_row(row_data))
        self._update_render_rows(rows)
        # Rows are rebuilt from scratch, so the opacity tint has to be
        # reapplied; otherwise a refreshed list is always painted light-theme.
        self._reapply_text_tint()

    def _reapply_text_tint(self) -> None:
        """Recompute text colors for the current opacity, dropping dead widgets."""
        alive_bg: list[tuple[tk.Widget, str]] = []
        for widget, base in self._tint_widgets:
            try:
                if not widget.winfo_exists():
                    continue
                widget.configure(bg=self._tint_color(base))
            except (tk.TclError, AttributeError):
                continue
            alive_bg.append((widget, base))
        self._tint_widgets = alive_bg

        # 页头使用统一底色，避免透明抠色把标题、状态、按钮之间切成多个色块。
        header_bg = self._solid_bg(TITLE_BG)
        for widget in getattr(self, "_header_band_widgets", ()):
            try:
                if widget.winfo_exists():
                    widget.configure(bg=header_bg)
            except (tk.TclError, AttributeError):
                continue

        # 缩放热区：半透明时和玻璃同色，100% 时和相邻内容同色 —— 无边框观感。
        for frame in getattr(self, "_edge_frames", ()):
            try:
                if not frame.winfo_exists():
                    continue
                frame.configure(
                    bg=self._solid_bg(getattr(frame, "_edge_base", ROW_BG_B))
                )
            except (tk.TclError, AttributeError):
                continue

        # Canvas items do not inherit the Canvas background. Redraw section
        # chips as well, otherwise the old light chip remains after changing
        # opacity until the next full list refresh.
        for widgets in self.row_widgets:
            chip = widgets.get("chip")
            if isinstance(chip, tk.Canvas) and chip.winfo_exists():
                self._draw_section_chip(chip, chip._chip_text, chip._chip_accent)

        alive: list[tuple[tk.Widget, str, str]] = []
        for widget, base_bg, base_fg in self._fg_widgets:
            try:
                if not widget.winfo_exists():
                    continue
                base_paint = (
                    self._solid_bg(base_bg)
                    if widget in self._opaque_fill
                    else self._tint_color(base_bg)
                )
                widget.configure(bg=base_paint)
                # The pin button keeps its blue accent while it is enabled.
                if getattr(widget, "_title_active", False):
                    widget.configure(fg=self._pin_fg())
                else:
                    widget.configure(fg=self._fg_for(base_fg, base_bg))
            except (tk.TclError, AttributeError):
                continue
            alive.append((widget, base_bg, base_fg))
        self._fg_widgets = alive

    def _update_render_rows(self, rows: list[dict[str, object]]) -> None:
        for widgets, row_data in zip(self.row_widgets, rows):
            for widget in widgets.values():
                if isinstance(widget, tk.Widget):
                    setattr(widget, "_stock_row_data", row_data)
            kind = row_data["kind"]
            if "cells" in widgets:
                self._paint_portfolio(widgets, row_data)
                continue
            if kind == "summary":
                base_label = widgets.get("base_label")
                if isinstance(base_label, tk.Label):
                    self._configure_label(base_label, text=str(row_data.get("base_text", "")))
                profit_label = widgets.get("profit_label")
                if isinstance(profit_label, tk.Label):
                    self._configure_label(
                        profit_label,
                        text=str(row_data.get("profit_text", "")),
                        fg=str(row_data.get("profit_fg", "#9fa5a9")),
                    )
                continue
            if kind in {"section", "empty"}:
                chip = widgets.get("chip")
                if isinstance(chip, tk.Canvas):
                    chip._chip_text = str(row_data["text"])
                    chip._chip_accent = str(row_data.get("accent", "#8f8f8f"))
                    self._draw_section_chip(chip, chip._chip_text, chip._chip_accent)
                else:
                    label = widgets.get("label")
                    if isinstance(label, tk.Label):
                        self._configure_label(label, text=str(row_data["text"]))
                continue

            index_label = widgets.get("index_label")
            if isinstance(index_label, tk.Label):
                self._configure_label(index_label, text=str(row_data.get("index", "")))

            name_label = widgets.get("name_label")
            if isinstance(name_label, tk.Label):
                self._configure_label(
                    name_label,
                    text=str(row_data["name"]),
                    fg=ROW_FG,
                )
                target = row_data.get("chart_target")
                if isinstance(target, ChartTarget):
                    name_label.bind(
                        "<Button-1>",
                        lambda _event, current=target: self.show_chart(current, "daily"),
                    )

            detail_label = widgets.get("detail_label")
            if isinstance(detail_label, tk.Label):
                self._configure_label(detail_label, text=str(row_data.get("detail_text", "")))

            price_label = widgets.get("price_label")
            if isinstance(price_label, tk.Label):
                self._configure_label(price_label, text=str(row_data["price_text"]))

            percent_label = widgets.get("percent_label")
            if isinstance(percent_label, tk.Label):
                percent_fg = str(row_data.get("percent_fg", NEUTRAL_COLOR))
                self._configure_label(
                    percent_label,
                    text=str(row_data["percent_text"]),
                    fg=percent_fg,
                )
                # Keep the tint registry in sync with the new base color.
                self._tint_fg_widget(
                    percent_label,
                    self._row_bg(row_data.get("index", 0)),
                    percent_fg,
                )

            target = row_data.get("chart_target")
            if isinstance(target, ChartTarget):
                self._bind_chart_labels(widgets, target)

        # The loop above resets neutral labels to the light-theme color, so the
        # opacity tint has to be put back or a live refresh undoes it.
        self._reapply_text_tint()
    def _configure_label(self, label: tk.Label, **options: object) -> None:
        changed = {key: value for key, value in options.items() if str(label.cget(key)) != str(value)}
        if changed:
            label.configure(**changed)

    def _bind_row_drag(self, widget: tk.Widget) -> None:
        widget.bind("<ButtonPress-3>", self.start_right_drag)
        widget.bind("<B3-Motion>", self.on_right_drag)
        widget.bind("<ButtonRelease-3>", self.finish_right_drag)
        widget.bind("<MouseWheel>", self._on_mousewheel, add="+")
        self._bind_middle_opacity(widget)
        self._bind_main_resize(widget)

    # ---------------- 微信风格标题栏 ----------------
    def _create_view_tab(self, parent: tk.Widget, text: str, view: str) -> tk.Label:
        tab = tk.Label(
            parent,
            text=text,
            bg=TAB_BG,
            fg=TAB_FG,
            font=self._font(9, weight="bold"),
            padx=self._scaled(14),
            pady=self._scaled(4),
            cursor="hand2",
        )
        tab.pack(side="left", fill="y", padx=(0, self._scaled(2)))
        tab.bind("<Button-1>", lambda _event: self._set_active_view(view))
        self._tint_fg_widget(tab, TAB_BG, TAB_FG)
        self._opaque_fill.add(tab)
        self._bind_main_resize(tab)
        return tab

    def _set_active_view(self, view: str) -> str:
        if view not in {"watchlist", "holdings"} or view == self._active_view:
            return "break"
        self._active_view = view
        self.settings.last_view = view
        save_settings(self.settings)
        self._update_view_tabs()
        self.row_layout_signature = None
        self.canvas.yview_moveto(0)
        self.render_all_rows(self.last_stock_quotes, self.last_board_quotes, self.last_market_quotes)
        return "break"

    def _toggle_active_view(self, _event: tk.Event | None = None) -> str:
        target = "holdings" if self._active_view == "watchlist" else "watchlist"
        return self._set_active_view(target)

    def _update_view_tabs(self) -> None:
        if not hasattr(self, "watchlist_tab"):
            return
        for view, tab in (("watchlist", self.watchlist_tab), ("holdings", self.holdings_tab)):
            active = view == self._active_view
            base_bg = TAB_ACTIVE_BG if active else TAB_BG
            base_fg = TAB_ACTIVE_FG if active else TAB_FG
            self._tint_fg_widget(tab, base_bg, base_fg)
            tab.configure(bg=self._solid_bg(base_bg), fg=self._fg_for(base_fg, base_bg))

    def _create_title_button(
        self,
        parent: tk.Widget,
        text: str,
        command,
        active: bool = False,
        danger: bool = False,
    ) -> tk.Label:
        label = tk.Label(
            parent,
            text=text,
            bg=TITLE_BG,
            fg=(PIN_ACTIVE_FG if active else TITLE_BUTTON_TEXT),
            font=self._font(9),
            width=3,
            cursor="hand2",
        )
        label.pack(side="right", fill="y")
        label._title_active = active
        label._title_danger = danger

        def invoke(_event: tk.Event) -> str:
            command()
            return "break"

        def on_enter(_event: tk.Event) -> None:
            # Hover stays an opaque block so the pointer always has feedback,
            # even when the title bar itself is see-through.
            label.configure(
                bg=self._title_hover_bg(label._title_danger),
                fg=self._title_hover_fg(label._title_danger),
            )

        def on_leave(_event: tk.Event) -> None:
            label.configure(
                bg=self._solid_bg(TITLE_BG),
                fg=(
                    self._pin_fg()
                    if label._title_active
                    else self._fg_for(TITLE_BUTTON_TEXT, TITLE_BG)
                ),
            )

        label.bind("<Button-1>", invoke)
        label.bind("<Enter>", on_enter)
        label.bind("<Leave>", on_leave)
        return label

    def _bind_title_drag(self, widget: tk.Widget) -> None:
        widget.bind("<ButtonPress-1>", self.start_title_drag)
        widget.bind("<Double-Button-1>", self._toggle_from_title_double_click)
        widget.bind("<B1-Motion>", self.on_title_drag)
        widget.bind("<ButtonRelease-1>", self.finish_title_drag)
        widget.bind("<ButtonPress-3>", self.start_right_drag)
        widget.bind("<B3-Motion>", self.on_right_drag)
        widget.bind("<ButtonRelease-3>", self.finish_right_drag)
        self._bind_middle_opacity(widget)

    def _toggle_from_title_double_click(self, _event: tk.Event) -> str:
        """双击标题栏 = 最大化/还原（Windows 通用手势）。

        v1.2.0 及更早这里是「退出程序」，和所有 Windows 窗口的习惯相反，
        顺手双击一下就把程序关了，风险远大于便利。退出交给 × 按钮和右键菜单。
        """
        self._title_drag_start = None
        self._pending_drag_position = None
        if self._drag_job is not None:
            self.root.after_cancel(self._drag_job)
            self._drag_job = None
        self.toggle_maximize()
        return "break"

    def start_title_drag(self, event: tk.Event) -> str:
        self._pending_drag_position = None
        self._title_drag_start = (
            event.x_root,
            event.y_root,
            self.root.winfo_x(),
            self.root.winfo_y(),
        )
        return "break"

    def on_title_drag(self, event: tk.Event) -> str:
        if not self._title_drag_start:
            return "break"
        start_x, start_y, window_x, window_y = self._title_drag_start
        self._pending_drag_position = (
            window_x + event.x_root - start_x,
            window_y + event.y_root - start_y,
        )
        if self._drag_job is None:
            self._drag_job = self.root.after(16, self._flush_title_drag)
        return "break"

    def _flush_title_drag(self) -> None:
        self._drag_job = None
        if self._pending_drag_position is None or self._closing:
            return
        x, y = self._pending_drag_position
        self._pending_drag_position = None
        self._move_root(x, y)

    def finish_title_drag(self, _event: tk.Event) -> str:
        if self._title_drag_start:
            if self._drag_job is not None:
                self.root.after_cancel(self._drag_job)
                self._drag_job = None
            self._flush_title_drag()
            self._title_drag_start = None
            self._snap_root_to_edges()
            self._ensure_root_visible()
            self.chart_popup.snap_to_root()
            self.settings.window_x = self.root.winfo_x()
            self.settings.window_y = self.root.winfo_y()
            save_settings(self.settings)
        return "break"

    # ---------------- 自适应半透明（毛玻璃，文字始终清晰） ----------------
    def _window_alpha(self) -> float:
        return 1.0

    def _frost_bright(self) -> bool:
        """桌面偏亮就用白色毛玻璃，偏暗就用近黑毛玻璃（带回差防抖）。"""
        luma = self._desktop_luma
        if luma is None:
            luma = DESKTOP_LUMA_UNKNOWN
        if self._frost_is_light is None:
            self._frost_is_light = luma >= LUMA_SPLIT
        elif self._frost_is_light and luma < LUMA_SPLIT - LUMA_HYSTERESIS:
            self._frost_is_light = False
        elif not self._frost_is_light and luma > LUMA_SPLIT + LUMA_HYSTERESIS:
            self._frost_is_light = True
        return self._frost_is_light

    def _frost_rgb(self) -> tuple[int, int, int]:
        return FROST_LIGHT if self._frost_bright() else FROST_DARK

    def _frost_color(self) -> str:
        red, green, blue = self._frost_rgb()
        return "#{:02x}{:02x}{:02x}".format(red, green, blue)

    def _frost_luma(self) -> float:
        red, green, blue = self._frost_rgb()
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    def _frost_alpha(self, opacity: float) -> float:
        """玻璃浓度自适应。

        透明度越低玻璃越薄，但「薄」是有下限的。基准浓度先按用户设定的透明度
        算出来，再叠加两层自适应：
          1. 桌面越花（亮度方差大），玻璃越厚，否则文字压在花纹上看不清；
          2. 再补到刚好让文字有 4.5:1 的对比度。
        所以桌面很亮、很暗或很花的时候都不会糊成一片看不见字。
        """
        opacity = max(0.0, min(1.0, opacity))
        if opacity >= 1.0:
            return 1.0
        # 背景透明度严格服从用户设置。旧逻辑会为了文字对比度自动把玻璃
        # 加厚，因此即使用户选了很低的透明度，仍会看到一整块浅色矩形。
        # 文字在独立的主窗口层保持 100% 不透明，不需要再强制抬高背景浓度。
        return round(opacity, 2)

    def _visible_luma(self) -> float:
        """毛玻璃压在桌面上之后，肉眼看到的背景亮度。"""
        frost = self._frost_luma()
        desktop = self._desktop_luma
        if desktop is None:
            return frost
        alpha = self._frost_alpha(self.settings.opacity)
        return alpha * frost + (1.0 - alpha) * desktop

    def _tint_color(self, base: str) -> str:
        """Background color painted on the MAIN window (where text lives).

        100% -> the original solid light theme. Below 100% every panel/row/
        title background becomes the transparent color key, so the main window
        shows only fully opaque text while the frosted backdrop layer behind it
        supplies the translucent background — title bar and border included.
        """
        opacity = max(0.0, min(1.0, self.settings.opacity))
        if opacity >= 1.0:
            return base
        if base in PUNCHED_BACKGROUNDS:
            return TRANSPARENT_KEY
        return base

    def _solid_bg(self, base_bg: str) -> str:
        """Background for widgets that must stay clickable while see-through.

        Windows makes colour-keyed pixels click-through, so a title button
        painted with the transparent key would only be hittable on its glyphs.
        These widgets are painted with the glass colour itself instead: it looks
        like a hole, but the whole tile still receives clicks.
        """
        opacity = max(0.0, min(1.0, self.settings.opacity))
        if opacity >= 1.0:
            return base_bg
        return self._frost_color()

    def _fg_for(self, base_fg: str, base_bg: str = "") -> str:
        """Pick a fully opaque text color for what the eye actually sees.

        Text is decided by the *composited* frost-over-desktop luma, so it
        flips exactly once as the panel turns from light glass to dark glass.
        Text itself never gets any alpha.
        """
        opacity = max(0.0, min(1.0, self.settings.opacity))
        if opacity >= 1.0:
            return base_fg
        pair = FG_PAIRS.get(base_fg)
        if pair is None:
            pair = (base_fg, ROW_FG_INVERTED)
        return pair[0] if self._visible_luma() >= LUMA_TEXT_TARGET else pair[1]

    def _pin_fg(self) -> str:
        """置顶按钮的高亮蓝：深色玻璃上用更亮的蓝，否则会沉进背景。"""
        opacity = max(0.0, min(1.0, self.settings.opacity))
        if opacity >= 1.0 or self._frost_bright():
            return PIN_ACTIVE_FG
        return PIN_ACTIVE_FG_DARK

    def _title_hover_bg(self, danger: bool) -> str:
        if danger:
            return CLOSE_HOVER
        opacity = max(0.0, min(1.0, self.settings.opacity))
        if opacity >= 1.0:
            return TITLE_BUTTON_HOVER
        return TITLE_BUTTON_HOVER if self._frost_bright() else TITLE_BUTTON_HOVER_DARK

    def _title_hover_fg(self, danger: bool) -> str:
        if danger:
            return "#ffffff"
        opacity = max(0.0, min(1.0, self.settings.opacity))
        if opacity >= 1.0:
            return TITLE_BUTTON_TEXT
        return TITLE_BUTTON_TEXT if self._frost_bright() else "#e6ebf0"

    def _tint_bg_widget(self, widget: tk.Widget, base_bg: str) -> None:
        """Register a container whose background must follow the opacity setting."""
        for position, (known, _bg) in enumerate(self._tint_widgets):
            if known is widget:
                self._tint_widgets[position] = (widget, base_bg)
                return
        self._tint_widgets.append((widget, base_bg))

    def _tint_fg_widget(self, widget: tk.Widget, base_bg: str, base_fg: str) -> None:
        """Register a text widget whose color must follow the opacity setting."""
        for position, (known, _bg, _fg) in enumerate(self._fg_widgets):
            if known is widget:
                self._fg_widgets[position] = (widget, base_bg, base_fg)
                return
        self._fg_widgets.append((widget, base_bg, base_fg))

    def _stack_backdrop(self) -> None:
        """Keep the translucent layer strictly *below* the text layer.

        Without this the backdrop can drift above the main window after any
        restack, and the whole panel turns into a grey sheet with no text.
        """
        backdrop = getattr(self, "backdrop", None)
        if backdrop is None or self._closing:
            return
        try:
            if not backdrop.winfo_exists():
                return
        except tk.TclError:
            return
        root_hwnd = window_handle(self.root)
        backdrop_hwnd = window_handle(backdrop)
        if root_hwnd and backdrop_hwnd:
            if place_window_behind(backdrop_hwnd, root_hwnd):
                return
        try:
            backdrop.lower(self.root)
        except tk.TclError:
            pass

    def _sample_desktop_luma(self, force: bool = False, settle: bool = True) -> None:
        """Measure the desktop brightness around the window (自适应).

        ``settle`` runs a pending-idle pass first so the geometry is final; the
        debounced path (fired right after a drag) skips it, because calling it
        from inside an event storm is what makes dragging feel sticky.
        """
        if self._closing or self._hidden or self._sampling_luma:
            return
        self._sampling_luma = True
        try:
            if settle:
                self.root.update_idletasks()
            sample = desktop_luma_near(
                self.root.winfo_rootx(),
                self.root.winfo_rooty(),
                max(1, self.root.winfo_width()),
                max(1, self.root.winfo_height()),
            )
        except (tk.TclError, AttributeError):
            sample = None
        finally:
            self._sampling_luma = False
        if sample is None:
            return
        luma, spread = sample
        previous = self._desktop_luma
        was_light = self._frost_is_light
        self._desktop_luma = luma
        self._desktop_spread = spread
        self._frost_bright()
        changed = was_light != self._frost_is_light
        if (
            changed
            or force
            or previous is None
            or abs(luma - previous) >= LUMA_CHANGE_EPSILON
        ):
            self._apply_opacity()

    def _schedule_luma_sample(self) -> None:
        """把「刚动过窗口」的那一次采样推迟一点点，避免拖拽时狂采样。"""
        if self._closing:
            return
        if self._luma_debounce_job is not None:
            try:
                self.root.after_cancel(self._luma_debounce_job)
            except (tk.TclError, ValueError):
                pass
        self._luma_debounce_job = self.root.after(
            LUMA_DEBOUNCE_MS, self._run_debounced_luma_sample
        )

    def _run_debounced_luma_sample(self) -> None:
        self._luma_debounce_job = None
        self._sample_desktop_luma(settle=False)

    def _poll_desktop_luma(self) -> None:
        if self._closing:
            return
        self._sample_desktop_luma()
        self._luma_job = self.root.after(LUMA_SAMPLE_INTERVAL_MS, self._poll_desktop_luma)

    def _apply_opacity(self) -> None:
        opacity = max(0.0, min(1.0, self.settings.opacity))
        # 1) main window keeps alpha 1.0: text drawn here is ALWAYS fully opaque.
        #    Below 100% its panel/row/title backgrounds are punched out with the
        #    transparent color key, so only text and colored accents remain.
        try:
            self.root.attributes("-alpha", 1.0)
            self.canvas.configure(bg=self._tint_color(ROW_BG_B))
        except tk.TclError:
            pass
        self._reapply_text_tint()
        # 2) the separate backdrop window carries the translucency: a pure white
        #    or near-black frost, whose density adapts to the desktop behind it.
        try:
            self.backdrop.configure(bg=self._frost_color())
            self.backdrop.attributes("-alpha", self._frost_alpha(opacity))
        except (tk.TclError, AttributeError):
            pass
        # 3) z-order: text layer on top, frosted layer right below it.
        self._stack_backdrop()
        # 4) native acrylic behind the backdrop (Win11 DWM, Win10 accent).
        hwnd = window_handle(self.backdrop)
        if hwnd:
            self._native_blur = apply_background_blur(hwnd, opacity)

    def _sync_backdrop(self, _event: tk.Event | None = None) -> None:
        backdrop = getattr(self, "backdrop", None)
        if backdrop is None or self._closing:
            return
        if self._hidden:
            try:
                backdrop.withdraw()
            except tk.TclError:
                pass
            return
        geometry = self.root.geometry()
        try:
            if backdrop.geometry() != geometry:
                backdrop.geometry(geometry)
        except tk.TclError:
            pass
        self._stack_backdrop()
        # 窗口动过 -> 桌面背景可能换了，停手后马上重测一次（不等巡检）。
        self._schedule_luma_sample()

    def _on_root_map(self, _event: tk.Event | None = None) -> None:
        if _event is not None and _event.widget is not self.root:
            return
        if self._hidden or self._closing:
            return
        self._sync_backdrop()

    def toggle_topmost(self) -> None:
        self.settings.always_on_top = not self.settings.always_on_top
        self.root.attributes("-topmost", self.settings.always_on_top)
        backdrop = getattr(self, "backdrop", None)
        if backdrop is not None:
            try:
                backdrop.attributes("-topmost", self.settings.always_on_top)
            except tk.TclError:
                pass
        self.pin_button._title_active = self.settings.always_on_top
        self.pin_button.configure(
            fg=(
                self._pin_fg()
                if self.settings.always_on_top
                else self._fg_for(TITLE_BUTTON_TEXT, TITLE_BG)
            )
        )
        self._stack_backdrop()
        save_settings(self.settings)

    def minimize_window(self) -> None:
        self._dismiss_share()
        if self._tray is None:
            try:
                self._tray = TrayIcon(self.icon_path)
            except OSError as exc:
                messagebox.showerror('无法隐藏窗口', f'托盘图标创建失败，窗口将保持显示。\n{exc}', parent=self.root)
                return
        if not self._tray.ensure():
            messagebox.showerror('无法隐藏窗口', '托盘不可用，窗口将保持显示。', parent=self.root)
            return
        self._hidden = True
        self.root.withdraw()
        backdrop = getattr(self, "backdrop", None)
        if backdrop is not None:
            backdrop.withdraw()

    def show_window(self) -> None:
        if self._closing:
            return
        self._hidden = False
        self.root.deiconify()
        self._ensure_root_visible()
        self.root.lift()
        # No focus_force: restoring the window must not pull the caret out of
        # whatever the user is currently editing.
        self._sync_backdrop()
        self._sample_desktop_luma(force=True)
        self._stack_backdrop()

    def _poll_tray(self) -> None:
        if self._closing:
            return
        if self._tray is not None:
            while self._tray.events:
                action = self._tray.events.popleft()
                if action == 'exit':
                    self.close()
                    return
                if action == 'show':
                    self.show_window()
                elif action == 'hide':
                    self.minimize_window()
        self._tray_job = self.root.after(100, self._poll_tray)

    def _poll_wake(self) -> None:
        if self._closing:
            return
        if consume_wake_request():
            self.show_window()
        self._wake_job = self.root.after(250, self._poll_wake)

    def _update_clock(self) -> None:
        if self._closing:
            return
        now = datetime.now()
        self._configure_label(self.clock_label, text=now.strftime("%Y-%m-%d %H:%M:%S"))
        state, next_time, color = self._market_session(now)
        self._configure_label(self.session_label, text=f"{state} · {next_time}", fg=color)
        self._clock_job = self.root.after(1000, self._update_clock)

    @staticmethod
    def _market_session(now: datetime) -> tuple[str, str, str]:
        closed_color = "#9aa4ad"
        open_color = "#4ea1ff"
        if now.weekday() >= 5:
            return "休市", "周一 09:30 开盘", closed_color
        current = now.time()
        if current < time(9, 15):
            return "休市", "09:30 开盘", closed_color
        if current < time(9, 30):
            return "集合竞价", "09:30 开盘", "#f5a623"
        if current < time(11, 30):
            return "交易中", "11:30 休市", open_color
        if current < time(13, 0):
            return "午休", "13:00 开盘", closed_color
        if current < time(15, 0):
            return "交易中", "15:00 收盘", open_color
        return "已收盘", "次日 09:30 开盘", closed_color

    def cycle_opacity(self) -> None:
        current = self.settings.opacity
        next_level = OPACITY_LEVELS[0]
        for level in OPACITY_LEVELS:
            if level < current - 0.02:
                next_level = level
                break
        else:
            next_level = OPACITY_LEVELS[0]
        self.settings.opacity = next_level
        self._apply_opacity()
        save_settings(self.settings)

    def toggle_maximize(self) -> None:
        self.root.update_idletasks()
        if self._maximized:
            self._maximized = False
            self.max_button.configure(text="□")
            geometry = self._restore_geometry
            self._restore_geometry = None
            if geometry:
                self.root.geometry(geometry)
        else:
            self._restore_geometry = (
                f"{max(1, self.root.winfo_width())}x{max(1, self.root.winfo_height())}"
                f"+{self.root.winfo_x()}+{self.root.winfo_y()}"
            )
            self._maximized = True
            self.max_button.configure(text="❐")
            bounds = virtual_screen_bounds(self.root)
            width = max(320, bounds.width - 16)
            height = max(240, bounds.height - 60)
            self.root.geometry(f"{width}x{height}+{bounds.x + 8}+{bounds.y + 8}")
        self.root.update_idletasks()
        self._update_scroll_region()
        self._sync_backdrop()
        self.chart_popup.snap_to_root()

    # ---------------- 内容滚动 ----------------
    def _on_scrollbar(self, first: str, last: str) -> None:
        self.scrollbar.set(first, last)

    def _on_container_configure(self, _event: tk.Event | None = None) -> None:
        self._update_scroll_region()

    def _on_canvas_configure(self, _event: tk.Event | None = None) -> None:
        width = self.canvas.winfo_width()
        if width > 1:
            self.canvas.itemconfig(self.canvas_window, width=width)
        self._update_scroll_region()

    def _max_body_height(self) -> int:
        window_height = max(1, self.root.winfo_height())
        if self._maximized:
            chrome = (
                max(1, self.title_bar.winfo_height())
                + max(1, self.info_bar.winfo_height())
                + MAXIMIZED_BODY_MARGIN
                + 2 * RESIZE_EDGE
            )
            return max(self._scaled(200), window_height - chrome)
        chrome = (
            max(1, self.title_bar.winfo_height())
            + max(1, self.info_bar.winfo_height())
            + max(1, self.view_tabs.winfo_height())
            + 18
            + 2 * RESIZE_EDGE
        )
        if window_height >= 120:
            return max(self._scaled(120), window_height - chrome)
        return self._scaled(DEFAULT_MAX_BODY_HEIGHT)

    def _update_scroll_region(self) -> None:
        if self._scroll_updating:
            return
        self._scroll_updating = True
        try:
            bbox = self.canvas.bbox("all")
            if not bbox:
                return
            content_height = max(1, bbox[3] - bbox[1])
            view_height = min(content_height, self._max_body_height())
            if abs(int(self.canvas.cget("height")) - view_height) > 1:
                self.canvas.configure(height=view_height)
            self.canvas.configure(scrollregion=(0, 0, max(1, bbox[2]), content_height))
            width = self.canvas.winfo_width()
            if width > 1:
                self.canvas.itemconfig(self.canvas_window, width=width)
            if content_height > view_height + 1:
                if not self.scrollbar.winfo_manager():
                    self.scrollbar.pack(side="right", fill="y")
            elif self.scrollbar.winfo_manager():
                self.scrollbar.pack_forget()
        finally:
            self._scroll_updating = False

    def _on_mousewheel(self, event: tk.Event) -> str:
        if not self.scrollbar.winfo_manager():
            return "break"
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        return "break"

    def _bind_middle_opacity(self, widget: tk.Widget) -> None:
        widget.bind("<ButtonPress-2>", self.start_middle_opacity)
        widget.bind("<B2-Motion>", self.on_middle_opacity)
        widget.bind("<ButtonRelease-2>", self.finish_middle_opacity)

    def _bind_main_resize(self, widget: tk.Widget) -> None:
        if not hasattr(widget, "_stock_default_cursor"):
            setattr(widget, "_stock_default_cursor", str(widget.cget("cursor")))
        widget.bind("<ButtonPress-1>", self.start_main_resize, add="+")
        widget.bind("<B1-Motion>", self.on_main_resize, add="+")
        widget.bind("<ButtonRelease-1>", self.finish_main_resize, add="+")
        widget.bind("<Motion>", self.update_main_resize_cursor, add="+")
        widget.bind("<Leave>", self.clear_main_resize_cursor, add="+")

    def _bind_chart_labels(self, widgets: dict[str, object], target: ChartTarget) -> None:
        price_label = widgets.get("price_label")
        if isinstance(price_label, tk.Label):
            price_label.configure(cursor="hand2")
            setattr(price_label, "_stock_default_cursor", "hand2")
            price_label.bind("<Button-1>", lambda _event, current=target: self.show_chart(current, "daily"))

        percent_label = widgets.get("percent_label")
        if isinstance(percent_label, tk.Label):
            percent_label.configure(cursor="hand2")
            setattr(percent_label, "_stock_default_cursor", "hand2")
            percent_label.bind("<Button-1>", lambda _event, current=target: self.show_chart(current, "intraday"))

    def show_chart(self, target: ChartTarget, mode: str) -> None:
        self.chart_popup.show(target, mode)

    def _rounded_rect(self, canvas: tk.Canvas, x1: int, y1: int, x2: int, y2: int, radius: int, **kwargs) -> int:
        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1,
        ]
        return canvas.create_polygon(points, smooth=True, **kwargs)

    def _chip_background(self) -> str:
        """Chip fill follows the frosted backdrop, always a solid readable pill."""
        opacity = max(0.0, min(1.0, self.settings.opacity))
        if opacity >= 1.0:
            return CHIP_BG
        red, green, blue = self._frost_rgb()
        if self._frost_bright():
            # 浅色玻璃上用一点冷灰，和纯白背景分开。
            return "#e8eaed"
        # 深色玻璃上把药丸提亮一点，让它浮起来。
        lift = 26
        return "#{:02x}{:02x}{:02x}".format(
            min(255, red + lift), min(255, green + lift), min(255, blue + lift)
        )

    def _chip_foreground(self, chip_bg: str) -> str:
        try:
            r, g, b = (int(chip_bg[i : i + 2], 16) for i in (1, 3, 5))
        except (ValueError, IndexError):
            return CHIP_FG
        luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
        return CHIP_FG if luma >= 170 else CHIP_FG_INVERTED

    def _draw_section_chip(self, canvas: tk.Canvas, text: str, accent: str) -> None:
        canvas.delete("all")
        width = max(40, canvas.winfo_width())
        height = max(16, canvas.winfo_height())
        radius = min(9, height // 2)
        bar_width = self._scaled(6)
        # The chip has to stay readable on a transparent (dark) background.
        chip_bg = self._chip_background()
        chip_fg = self._chip_foreground(chip_bg)
        self._rounded_rect(canvas, 2, 2, width - 2, height - 2, radius, fill=chip_bg, outline="")
        self._rounded_rect(canvas, 2, 2, bar_width, height - 2, radius, fill=accent, outline="")
        canvas.create_text(
            bar_width + self._scaled(4),
            height // 2,
            text=text,
            anchor="w",
            fill=chip_fg,
            font=self._font(8, "Microsoft YaHei UI", "bold"),
        )

    def _create_section_row(self, row_data: dict[str, object]) -> dict[str, object]:
        text = str(row_data["text"])
        accent = str(row_data.get("accent", "#8f8f8f"))
        canvas = tk.Canvas(
            self.container,
            bg=ROW_BG_B,
            highlightthickness=0,
            bd=0,
            height=self._scaled(20),
        )
        canvas.pack(anchor="w", fill="x", pady=(self._scaled(4), self._scaled(1)))
        self._tint_bg_widget(canvas, ROW_BG_B)
        canvas._chip_text = text
        canvas._chip_accent = accent
        self._draw_section_chip(canvas, text, accent)
        canvas.bind(
            "<Configure>",
            lambda _event, c=canvas: self._draw_section_chip(c, c._chip_text, c._chip_accent),
        )
        self._bind_row_drag(canvas)
        return {"root": canvas, "chip": canvas, "chip_text": text, "chip_accent": accent}

    def _create_quote_row(self, row_data: dict[str, object]) -> dict[str, object]:
        price_text = str(row_data["price_text"])
        row_bg = self._row_bg(row_data.get("index", 0))
        row = tk.Frame(self.container, bg=row_bg)
        self._tint_bg_widget(row, row_bg)
        row.pack(anchor="w", fill="x", pady=self._scaled(1))
        accent = str(row_data.get("accent", "#4ea1ff"))
        accent_bar = tk.Frame(row, bg=accent, width=self._scaled(4))
        accent_bar.grid(row=0, column=0, sticky="ns", padx=(0, self._scaled(4)))
        index_label = tk.Label(
            row,
            text=str(row_data.get("index", "")),
            fg=ROW_MUTED_FG,
            bg=row_bg,
            font=self._font(8, "Consolas"),
            width=2,
            anchor="e",
        )
        index_label.grid(row=0, column=1, sticky="e", padx=(0, self._scaled(4)))
        self._bind_row_drag(index_label)
        row.columnconfigure(3, minsize=self._scaled(52 if price_text else 56))
        if price_text:
            row.columnconfigure(4, minsize=self._scaled(56))
        self._bind_row_drag(row)

        name_label = tk.Label(
            row,
            text=str(row_data["name"]),
            fg=ROW_FG,
            bg=row_bg,
            font=self._font(9),
            cursor="hand2",
        )
        name_label.grid(row=0, column=2, sticky="w", padx=(0, self._scaled(8)))
        item = row_data.get("item")
        if isinstance(item, (StockItem, BoardItem)):
            name_label.bind("<Button-1>", lambda _event, current=item: self.toggle_name(current))
        self._bind_row_drag(name_label)

        percent_column = 3
        widgets: dict[str, object] = {
            "root": row,
            "name_label": name_label,
            "index_label": index_label,
        }
        detail_text = str(row_data.get("detail_text", ""))
        if detail_text:
            detail_label = tk.Label(
                row,
                text=detail_text,
                fg=ROW_MUTED_FG,
                bg=row_bg,
                font=self._font(9, "Consolas"),
                anchor="w",
            )
            detail_label.grid(row=1, column=2, columnspan=3, sticky="w", pady=(0, self._scaled(2)))
            self._bind_row_drag(detail_label)
            self._tint_fg_widget(detail_label, row_bg, ROW_MUTED_FG)
            widgets["detail_label"] = detail_label
        if price_text:
            price_label = tk.Label(
                row,
                text=price_text,
                fg=ROW_FG,
                bg=row_bg,
                font=self._font(8, "Consolas"),
                width=7,
                anchor="e",
                cursor="hand2",
            )
            price_label.grid(row=0, column=3, sticky="e", padx=(0, self._scaled(6)))
            self._bind_row_drag(price_label)
            widgets["price_label"] = price_label
            percent_column = 4

        percent_label = tk.Label(
            row,
            text=str(row_data["percent_text"]),
            fg=str(row_data["percent_fg"]),
            bg=row_bg,
            font=self._font(9, "Consolas", "bold"),
            width=20 if row_data.get("kind") == "holding" else 8,
            anchor="e",
            cursor="hand2",
        )
        percent_label.grid(row=0, column=percent_column, sticky="e")
        self._bind_row_drag(percent_label)
        widgets["percent_label"] = percent_label
        # Percent keeps its up/down color, so only the neutral labels flip.
        self._tint_fg_widget(index_label, row_bg, ROW_MUTED_FG)
        self._tint_fg_widget(name_label, row_bg, ROW_FG)
        if price_text:
            self._tint_fg_widget(widgets["price_label"], row_bg, ROW_FG)
        # The percent label keeps its red/green meaning but gets a brighter
        # variant once the background turns dark.
        self._tint_fg_widget(percent_label, row_bg, str(row_data.get("percent_fg", NEUTRAL_COLOR)))
        return widgets

    def _create_market_row(self, row_data: dict[str, object]) -> dict[str, object]:
        price_text = str(row_data["price_text"])
        row_bg = self._row_bg(row_data.get("index", 0))
        row = tk.Frame(self.container, bg=row_bg)
        self._tint_bg_widget(row, row_bg)
        row.pack(anchor="w", fill="x", pady=self._scaled(1))
        accent = str(row_data.get("accent", "#f5a623"))
        accent_bar = tk.Frame(row, bg=accent, width=self._scaled(4))
        accent_bar.grid(row=0, column=0, sticky="ns", padx=(0, self._scaled(4)))
        index_label = tk.Label(
            row,
            text=str(row_data.get("index", "")),
            fg=ROW_MUTED_FG,
            bg=row_bg,
            font=self._font(8, "Consolas"),
            width=2,
            anchor="e",
        )
        index_label.grid(row=0, column=1, sticky="e", padx=(0, self._scaled(4)))
        self._bind_row_drag(index_label)
        row.columnconfigure(3, minsize=self._scaled(52 if price_text else 56))
        if price_text:
            row.columnconfigure(4, minsize=self._scaled(56))
        self._bind_row_drag(row)

        name_label = tk.Label(
            row,
            text=str(row_data["name"]),
            fg=ROW_FG,
            bg=row_bg,
            font=self._font(9),
        )
        name_label.grid(row=0, column=2, sticky="w", padx=(0, self._scaled(8)))
        self._bind_row_drag(name_label)

        percent_column = 3
        widgets: dict[str, object] = {
            "root": row,
            "name_label": name_label,
            "index_label": index_label,
        }
        if price_text:
            price_label = tk.Label(
                row,
                text=price_text,
                fg=ROW_FG,
                bg=row_bg,
                font=self._font(8, "Consolas"),
                width=7,
                anchor="e",
                cursor="hand2",
            )
            price_label.grid(row=0, column=3, sticky="e", padx=(0, self._scaled(6)))
            self._bind_row_drag(price_label)
            widgets["price_label"] = price_label
            percent_column = 4

        percent_label = tk.Label(
            row,
            text=str(row_data["percent_text"]),
            fg=str(row_data["percent_fg"]),
            bg=row_bg,
            font=self._font(9, "Consolas", "bold"),
            width=20 if row_data.get("kind") == "holding" else 8,
            anchor="e",
            cursor="hand2",
        )
        percent_label.grid(row=0, column=percent_column, sticky="e")
        self._bind_row_drag(percent_label)
        widgets["percent_label"] = percent_label
        self._tint_fg_widget(index_label, row_bg, ROW_MUTED_FG)
        self._tint_fg_widget(name_label, row_bg, ROW_FG)
        if price_text:
            self._tint_fg_widget(widgets["price_label"], row_bg, ROW_FG)
        # The percent label keeps its red/green meaning but gets a brighter
        # variant once the background turns dark.
        self._tint_fg_widget(percent_label, row_bg, str(row_data.get("percent_fg", NEUTRAL_COLOR)))
        return widgets

    @staticmethod
    def _position(h, q):
        qty = h.amount / h.buy_price if h.buy_price > 0 else 0
        price = q.price if q and q.price and q.price > 0 and qty else None
        pct = q.percent if q and price else None
        value = qty * price if price else None
        gain = value - h.amount if value is not None else None
        day = None
        if pct is not None and pct > -100:
            digits = 3 if h.code.lower().lstrip("shz").startswith(("5","15","16")) else 2
            previous = round(price / (1 + pct / 100), digits)
            day = round(qty * (price - previous), 2)
        return qty, price, value, gain, pct, day

    def _edit_cash(self, event):
        from tkinter.simpledialog import askfloat
        value = askfloat("可用资金", "手动填写可用资金（元），交易后请同步更新", parent=self.root,
                         initialvalue=self.settings.cash_balance, minvalue=0)
        if value is not None:
            self.settings.cash_balance = round(value, 2)
            self._refresh_rows()

    def _portfolio_row(self, data):
        summary = data["kind"] == "summary"
        bg = "#ffffff"
        root = tk.Frame(self.container, bg=bg)
        root.pack(fill="x", pady=(0,2))
        self._tint_bg_widget(root,bg)
        self._bind_row_drag(root)
        w = {"root":root, "cells":[]}
        def grid(weights):
            f = tk.Frame(root,bg=bg)
            f.pack(fill="x",padx=self._scaled(10))
            self._tint_bg_widget(f,bg)
            for j,weight in enumerate(weights):
                f.columnconfigure(j,weight=weight,uniform="col")
            return f
        def label(f,r,c,text,size,anchor="w",bold=False,span=1,action=None):
            x = tk.Label(f,text=text,anchor=anchor,bg=bg,fg="#59677b",width=1,
                         font=self._font(size,weight="bold" if bold else "normal"),bd=0,padx=0,pady=0)
            x.grid(row=r,column=c,columnspan=span,sticky="ew",pady=(self._scaled(7 if r%2==0 else 2),self._scaled(6 if r%2 else 1)))
            if action:
                x.configure(cursor="hand2")
                x.bind("<Button-1>",action)
            self._bind_row_drag(x)
            self._tint_fg_widget(x,bg,"#59677b")
            w["widget"+str(len(w))]=x
            if not text:
                w["cells"].append(x)
        if summary:
            f=grid([1,1,1])
            label(f,0,0,"总资产（元）",10)
            label(f,0,1,"手动更新资金  ›",9,"e",span=2,action=self._edit_cash)
            label(f,1,0,"",21,bold=True,span=3)
            for j,title in enumerate(["今日盈亏（估）","持仓收益","总市值","可用资金（手动）","持仓成本","总仓位"]):
                r=2+j//3*2
                action=self._edit_cash if j==3 else None
                label(f,r,j%3,title,9,action=action)
                label(f,r+1,j%3,"",12,bold=True,action=action)
        f=grid([30,20,13,17,20])
        for j,title in enumerate(["名称 / 市值","持仓盈亏","持仓","现价 / 成本","今日盈亏"]):
            anchor="e" if j else "w"
            if summary:
                label(f,1,j,title,9,anchor)
            else:
                action=lambda e,d=data: self.show_chart(d["chart_target"],"intraday")
                label(f,0,j,"",10 if j==0 else 11,anchor,True,action=action)
                label(f,1,j,"",9,anchor,action=action)
        return w

    def _paint_portfolio(self,w,d):
        ink,muted="#192537","#54657a"
        def color(n):
            return "#c82c39" if n and n>0 else "#008455" if n and n<0 else ink
        def fmt(n,spec=",.2f"):
            return format(n,spec) if n is not None else "—"
        def total(idx):
            nums=[x[idx] for x in d["positions"]]
            return sum(nums) if None not in nums else None
        if d["kind"]=="summary":
            cash=self.settings.cash_balance
            value,gain,day=total(2),total(3),total(5)
            assets=value+cash if value is not None else None
            cells=[(fmt(assets),ink),(fmt(day,"+,.2f"),color(day)),(fmt(gain,"+,.2f"),color(gain)),
                   (fmt(value),ink),(fmt(cash),ink),(fmt(value-gain if value is not None else None),ink),
                   (fmt(value/assets if assets else None,".2%"),ink)]
        else:
            qty,price,value,gain,pct,day=d["position"]
            h=d["item"]
            cells=[(d["name"],ink),(fmt(value),muted),(fmt(gain,"+,.2f"),color(gain)),
                   (fmt(gain/h.amount if gain is not None and h.amount else None,"+.2%"),color(gain)),
                   (fmt(qty,",.0f"),ink),(h.code[-6:],muted),(fmt(price,".3f"),ink),(fmt(h.buy_price,".3f"),muted),
                   (fmt(day,"+,.2f"),color(day)),(fmt(pct/100 if pct is not None else None,"+.2%"),color(pct))]
        for x,(text,fg) in zip(w["cells"],cells):
            x.configure(text=text,fg=self._fg_for(fg,"#ffffff"))
            self._tint_fg_widget(x,"#ffffff",fg)

    def _create_summary_row(self, row_data: dict[str, object]) -> dict[str, object]:
        row_bg = self._row_bg(row_data.get("index", 1))
        row = tk.Frame(self.container, bg=row_bg)
        self._tint_bg_widget(row, row_bg)
        row.pack(anchor="w", fill="x", pady=self._scaled(2))
        base_label = tk.Label(
            row,
            text=str(row_data.get("base_text", "")),
            fg=ROW_MUTED_FG,
            bg=row_bg,
            font=self._font(9, "Consolas"),
            anchor="w",
        )
        base_label.pack(anchor="w")
        profit_label = tk.Label(
            row,
            text=str(row_data.get("profit_text", "")),
            fg=str(row_data.get("profit_fg", "#9fa5a9")),
            bg=row_bg,
            font=self._font(9, "Consolas", "bold"),
            anchor="w",
        )
        profit_label.pack(anchor="w")
        self._bind_row_drag(row)
        self._bind_row_drag(base_label)
        self._bind_row_drag(profit_label)
        self._tint_fg_widget(base_label, row_bg, ROW_MUTED_FG)
        return {"root": row, "base_label": base_label, "profit_label": profit_label}

    def _create_empty_row(self, row_data: dict[str, object]) -> dict[str, object]:
        label = tk.Label(
            self.container,
            text=str(row_data["text"]),
            fg=ROW_FG,
            bg=ROW_BG_A,
            font=self._font(9),
            padx=self._scaled(10),
            pady=self._scaled(6),
        )
        label.pack(anchor="w")
        self._bind_row_drag(label)
        self._tint_fg_widget(label, ROW_BG_A, ROW_FG)
        return {"root": label, "label": label}

    def _visible_items(self) -> list[StockItem]:
        return [stock for stock in self.settings.stocks if stock.enabled and stock.has_content()]

    def _visible_holdings(self) -> list[HoldingItem]:
        return [holding for holding in self.settings.holdings if holding.enabled and holding.has_content()]

    def _visible_boards(self) -> list[BoardItem]:
        return [board for board in self.settings.boards if board.enabled and board.has_content()]

    def _visible_market_items(self) -> list[MarketItem]:
        return [
            item
            for item in self.settings.markets
            if item.enabled and item.has_content() and item.key in MARKET_INDICATORS
        ]

    def _visible_market_keys(self) -> list[str]:
        return [item.key for item in self._visible_market_items()]

    def _display_name(self, index: int, stock: StockItem, quote: StockQuote | None) -> str:
        if stock.name_hidden:
            return f"{index}"
        return stock.name or (quote.name if quote else "") or stock.code or f"{index}"

    def _display_board_name(self, index: int, board: BoardItem, quote: BoardQuote | None) -> str:
        if board.name_hidden:
            return f"{index}"
        return board.name or (quote.name if quote else "") or board.code or f"{index}"

    def _percent_display(self, quote: StockQuote | BoardQuote | MarketIndicator | None) -> tuple[str, str]:
        if not quote or quote.percent is None:
            return "--", "#bdbdbd"
        if quote.percent > 0:
            return f"+{quote.percent:.2f}%", "#d44d4d"
        if quote.percent < 0:
            return f"{quote.percent:.2f}%", "#29985b"
        return "0.00%", "#9fa5a9"

    def _price_display(self, quote: StockQuote | BoardQuote | None, item: StockItem | BoardItem) -> str:
        if item.price_hidden:
            return ""
        if not quote or quote.price is None:
            return "--"
        if quote.price >= 1000:
            return f"{quote.price:.0f}"
        if quote.price >= 100:
            return f"{quote.price:.1f}"
        return f"{quote.price:.2f}"

    def _holding_price_display(self, quote: StockQuote | None) -> str:
        if not quote or quote.price is None:
            return "--"
        return f"{quote.price:.3f}"

    def _holding_display(self, holding: HoldingItem, quote: StockQuote | None) -> tuple[str, str, str]:
        amount = max(0.0, holding.amount)
        buy_price = max(0.0, holding.buy_price)
        detail = f"持仓 {amount / buy_price if buy_price else 0:,.0f}  成本 {buy_price:.3f}"
        if not quote or quote.price is None or buy_price <= 0 or amount <= 0:
            return "--", "#bdbdbd", detail
        shares = amount / buy_price
        market_value = shares * quote.price
        profit = market_value - amount
        rate = (quote.price / buy_price - 1.0) * 100
        color = "#d44d4d" if profit > 0 else "#29985b" if profit < 0 else "#9fa5a9"
        sign = "+" if profit > 0 else "-" if profit < 0 else ""
        rate_sign = "+" if profit > 0 else ""
        detail += f"  市值 ¥{market_value:,.2f}"
        return f"{sign}¥{abs(profit):,.2f} {rate_sign}{rate:.2f}%", color, detail

    def _holdings_summary(
        self, holdings: list[HoldingItem], quotes: dict[str, StockQuote]
    ) -> tuple[str, str, str]:
        total_amount = 0.0
        total_value = 0.0
        priced = False
        for holding in holdings:
            amount = max(0.0, holding.amount)
            buy_price = max(0.0, holding.buy_price)
            total_amount += amount
            quote = quotes.get(self._holding_key(holding))
            if quote and quote.price is not None and buy_price > 0 and amount > 0:
                total_value += amount / buy_price * quote.price
                priced = True
            else:
                total_value += amount
        profit = total_value - total_amount
        rate = (profit / total_amount * 100) if total_amount > 0 else 0.0
        color = "#d44d4d" if profit > 0 else "#29985b" if profit < 0 else "#9fa5a9"
        sign = "+" if profit > 0 else "-" if profit < 0 else ""
        rate_sign = "+" if profit > 0 else ""
        base = f"总投入 ¥{total_amount:,.2f}   总市值 ¥{total_value:,.2f}"
        if priced:
            profit_text = f"持仓盈亏 {sign}¥{abs(profit):,.2f}  {rate_sign}{rate:.2f}%"
        else:
            profit_text = "累计 --（等待行情）"
            color = "#bdbdbd"
        return base, profit_text, color

    def _market_display_name(self, key: str, quote: MarketIndicator | None) -> str:
        if quote:
            return quote.name
        return MARKET_INDICATORS.get(key, (key, "", ""))[0]

    def _market_price_display(self, quote: MarketIndicator | None) -> str:
        if not quote or quote.price is None:
            return "--"
        if quote.price >= 1000:
            return f"{quote.price:.0f}"
        if quote.price >= 100:
            return f"{quote.price:.1f}"
        return f"{quote.price:.2f}"

    def toggle_name(self, item: StockItem | BoardItem | MarketItem) -> None:
        item.name_hidden = not item.name_hidden
        save_settings(self.settings)
        self.render_rows({})
        self.refresh_quotes()

    def toggle_price(self, item: StockItem | BoardItem | MarketItem) -> None:
        item.price_hidden = not item.price_hidden
        save_settings(self.settings)
        self.render_rows({})
        self.refresh_quotes()

    def open_holding_editor(self, holding: HoldingItem | None = None) -> None:
        """Open a compact add/edit form for the most common holding workflow."""
        dialog = self._open_panel("holding_editor")
        if dialog is None:
            return
        editing = holding is not None
        item = holding or HoldingItem()
        prepare_dialog_for_hidden_layout(dialog, 400, 300)
        dialog.title("编辑持仓" if editing else "快速添加持仓")
        dialog.attributes("-topmost", True)
        dialog.resizable(False, False)
        self._apply_window_icon(dialog)

        form = ttk.Frame(dialog, padding=14)
        form.pack(fill="both", expand=True)
        values = {
            "code": tk.StringVar(value=item.code),
            "name": tk.StringVar(value=item.name),
            "amount": tk.StringVar(value=f"{item.amount:g}" if item.amount else ""),
            "buy_price": tk.StringVar(value=f"{item.buy_price:.12g}" if item.buy_price else ""),
            "group": tk.StringVar(value=item.group),
        }
        fields = (
            ("股票/ETF代码", "code", "例如 sh600519、510300"),
            ("名称", "name", "可选，行情成功后可自动识别"),
            ("买入金额", "amount", "实际投入金额"),
            ("买入价格", "buy_price", "每股/每份买入价"),
            ("分组", "group", "留空归入“我的持仓”"),
        )
        first_entry: ttk.Entry | None = None
        for row, (label_text, key, hint) in enumerate(fields):
            ttk.Label(form, text=label_text).grid(row=row, column=0, sticky="w", pady=5)
            entry = ttk.Entry(form, textvariable=values[key], width=25)
            entry.grid(row=row, column=1, sticky="ew", padx=(12, 8), pady=5)
            ttk.Label(form, text=hint, foreground="#6b7280").grid(row=row, column=2, sticky="w", pady=5)
            if first_entry is None:
                first_entry = entry
        form.columnconfigure(1, weight=1)

        def save_holding() -> str:
            code = normalize_stock_code(values["code"].get())
            name = values["name"].get().strip()
            if not code and not name:
                messagebox.showerror("持仓信息不完整", "请至少填写股票代码或名称。", parent=dialog)
                return "break"
            try:
                amount = float(values["amount"].get().strip())
                buy_price = float(values["buy_price"].get().strip())
            except ValueError:
                messagebox.showerror("持仓信息有误", "买入金额和买入价格必须填写数字。", parent=dialog)
                return "break"
            if amount <= 0 or buy_price <= 0:
                messagebox.showerror("持仓信息有误", "买入金额和买入价格必须大于 0。", parent=dialog)
                return "break"

            item.code = code
            item.name = name
            item.amount = amount
            item.buy_price = buy_price
            item.group = values["group"].get().strip()
            item.enabled = True
            if not editing:
                self.settings.holdings.append(item)
            self._refresh_rows()
            dialog.destroy()
            self.request_refresh()
            return "break"

        actions = ttk.Frame(form)
        actions.grid(row=len(fields), column=0, columnspan=3, sticky="e", pady=(14, 0))
        ttk.Button(actions, text="取消", command=dialog.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(actions, text="保存", command=save_holding).pack(side="right")
        dialog.bind("<Return>", lambda _event: save_holding(), add="+")
        self._place_dialog_near_root(dialog)
        if first_entry is not None and self.root.focus_displayof() is not None:
            first_entry.focus_set()

    def refresh_quotes(self) -> None:
        self.refresh_job = None
        stock_map: dict[str, tuple[str, str]] = {}
        for stock in self._visible_items():
            stock_map[self._stock_key(stock)] = (stock.code, stock.name)
        for holding in self._visible_holdings():
            stock_map[self._holding_key(holding)] = (holding.code, holding.name)
        stocks = list(stock_map.values())
        boards = [(board.code, board.name) for board in self._visible_boards()]
        market_keys = self._visible_market_keys()
        if not stocks and not boards and not market_keys:
            self.refresh_pending = False
            self._configure_label(self.status_label, text="暂无行情项 · 右键设置", fg="#9aa4ad")
            self.schedule_next_refresh()
            return
        if self.refresh_inflight:
            self.schedule_next_refresh()
            return

        self.refresh_inflight = True
        threading.Thread(target=self._fetch_quotes_worker, args=(stocks, boards, market_keys), daemon=True).start()
        self.root.after(100, self.consume_quotes)
        self.schedule_next_refresh()

    def request_refresh(self) -> str:
        """Run an explicit refresh without losing clicks or duplicating timers."""
        if self.refresh_job:
            try:
                self.root.after_cancel(self.refresh_job)
            except tk.TclError:
                pass
            self.refresh_job = None
        if self.refresh_inflight:
            self.refresh_pending = True
            self._configure_label(self.status_label, text="行情刷新中 · 已排队", fg="#f5a623")
            return "break"
        self._configure_label(self.status_label, text="行情刷新中...", fg="#38bdf8")
        self.refresh_quotes()
        return "break"

    def _fetch_quotes_worker(
        self,
        stocks: list[tuple[str, str]],
        boards: list[tuple[str, str]],
        market_keys: list[str],
    ) -> None:
        try:
            with ThreadPoolExecutor(max_workers=3) as executor:
                stock_future = executor.submit(fetch_stock_quotes, stocks)
                board_future = executor.submit(fetch_board_quotes, boards)
                market_future = executor.submit(fetch_market_indicators, market_keys)
                self.quote_queue.put(
                    (
                        self._future_result(stock_future),
                        self._future_result(board_future),
                        self._future_result(market_future),
                    )
                )
        except Exception:
            self.quote_queue.put(({}, {}, {}))

    def _future_result(self, future):
        try:
            return future.result()
        except Exception:
            return {}

    def consume_quotes(self) -> None:
        try:
            quotes, board_quotes, market_quotes = self.quote_queue.get_nowait()
        except queue.Empty:
            self.root.after(100, self.consume_quotes)
            return
        self.refresh_inflight = False
        self._update_quote_status(quotes, board_quotes, market_quotes)
        quotes = merge_quotes_with_cache(quotes, self.last_stock_quotes)
        board_quotes = merge_quotes_with_cache(board_quotes, self.last_board_quotes)
        market_quotes = merge_quotes_with_cache(market_quotes, self.last_market_quotes)
        self.last_stock_quotes = quotes
        self.last_board_quotes = board_quotes
        self.last_market_quotes = market_quotes
        self._cache_resolved_codes(quotes, board_quotes)
        self.render_all_rows(quotes, board_quotes, market_quotes)
        if self.refresh_pending:
            self.refresh_pending = False
            if self.refresh_job:
                try:
                    self.root.after_cancel(self.refresh_job)
                except tk.TclError:
                    pass
                self.refresh_job = None
            self._configure_label(self.status_label, text="行情刷新中...", fg="#38bdf8")
            self.root.after_idle(self.refresh_quotes)

    def _update_quote_status(
        self,
        quotes: dict[str, StockQuote],
        board_quotes: dict[str, BoardQuote],
        market_quotes: dict[str, MarketIndicator],
    ) -> None:
        all_quotes = [*quotes.values(), *board_quotes.values(), *market_quotes.values()]
        has_live = any(
            getattr(quote, "percent", None) is not None or getattr(quote, "price", None) is not None
            for quote in all_quotes
        )
        has_error = any(getattr(quote, "error", "") for quote in all_quotes)
        if has_live:
            self._last_quote_update = datetime.now()
            self._quote_failed = has_error
        else:
            self._quote_failed = True
        stamp = self._last_quote_update.strftime("%H:%M") if self._last_quote_update else "--:--"
        suffix = " · 部分缓存" if has_live and has_error else " · 连接失败/缓存" if self._quote_failed else ""
        self._configure_label(
            self.status_label,
            text=f"行情 {stamp}{suffix}",
            fg="#f5a623" if self._quote_failed else "#9aa4ad",
        )

    def _cache_resolved_codes(self, quotes: dict[str, StockQuote], board_quotes: dict[str, BoardQuote]) -> None:
        changed = False
        for stock in self.settings.stocks:
            if stock.code:
                continue
            quote = quotes.get(self._stock_key(stock))
            if quote and quote.code:
                stock.code = normalize_stock_code(quote.code)
                changed = True
        for holding in self.settings.holdings:
            if holding.code:
                continue
            quote = quotes.get(self._holding_key(holding))
            if quote and quote.code:
                holding.code = normalize_stock_code(quote.code)
                changed = True
        for board in self.settings.boards:
            if board.code:
                continue
            quote = board_quotes.get(self._board_key(board))
            if quote and quote.code:
                board.code = normalize_board_code(quote.code)
                changed = True
        if changed:
            save_settings(self.settings)

    def _board_key(self, board: BoardItem) -> str:
        return normalize_board_code(board.code) or board.name.strip()

    def _stock_key(self, stock: StockItem) -> str:
        return normalize_stock_code(stock.code) or stock.name.strip()

    def _holding_key(self, holding: HoldingItem) -> str:
        return normalize_stock_code(holding.code) or holding.name.strip()

    def schedule_next_refresh(self) -> None:
        if self.refresh_job:
            self.root.after_cancel(self.refresh_job)
        self.refresh_job = self.root.after(self._effective_refresh_seconds() * 1000, self.refresh_quotes)

    def _effective_refresh_seconds(self) -> int:
        base = max(1, self.settings.refresh_seconds)
        if self._is_active_market_time():
            return base
        return max(30, base)

    def _is_active_market_time(self) -> bool:
        now = datetime.now()
        current = now.time()
        if now.weekday() < 5 and (time(9, 25) <= current <= time(11, 35) or time(12, 55) <= current <= time(15, 5)):
            return True
        if current >= time(21, 25) or current <= time(5, 5):
            return True
        return False

    def start_right_drag(self, event: tk.Event) -> None:
        self.drag_moved = False
        self.drag_start = (event.x_root, event.y_root, self.root.winfo_x(), self.root.winfo_y())

    def on_right_drag(self, event: tk.Event) -> None:
        if not self.drag_start:
            return
        start_x, start_y, window_x, window_y = self.drag_start
        dx = event.x_root - start_x
        dy = event.y_root - start_y
        if abs(dx) + abs(dy) > 3:
            self.drag_moved = True
        self._move_root(window_x + dx, window_y + dy)

    def _row_code(self, item: object) -> str:
        if isinstance(item, (StockItem, HoldingItem)):
            return normalize_stock_code(getattr(item, "code", ""))
        if isinstance(item, BoardItem):
            return normalize_board_code(getattr(item, "code", ""))
        if isinstance(item, MarketItem) and getattr(item, "key", "") == "shanghai":
            return "sh000001"
        return ""

    @staticmethod
    def _open_eastmoney(code: str) -> None:
        webbrowser.open(f"https://quote.eastmoney.com/{code}.html")

    @staticmethod
    def _open_eastmoney_bar(code: str) -> None:
        raw = code[2:] if code[:2] in {"sh", "sz", "bj"} else code
        webbrowser.open(f"https://guba.eastmoney.com/list,{raw}.html")

    def _groups(self, default_name: str = "") -> list[str]:
        """Existing group names for the row kind; the default group always comes first."""
        groups = {
            item.group.strip()
            for item in (*self.settings.stocks, *self.settings.holdings, *self.settings.boards, *self.settings.markets)
            if getattr(item, "group", "").strip()
        }
        groups.discard(default_name)
        return [name for name in [default_name] if name] + sorted(groups)

    def _refresh_rows(self) -> None:
        save_settings(self.settings)
        self.row_layout_signature = None
        self.render_all_rows(self.last_stock_quotes, self.last_board_quotes, self.last_market_quotes)

    def _move_target(self, item: object, direction: int) -> tuple[list, int, int] | None:
        """找出「同组相邻项」的位置；到顶/到底或跨组时返回 None。

        返回 (主列表, 当前下标, 目标下标)。
        """
        for collection in (
            self.settings.stocks,
            self.settings.holdings,
            self.settings.boards,
            self.settings.markets,
        ):
            try:
                index = collection.index(item)
            except ValueError:
                continue
            group = (getattr(item, "group", "") or "").strip()
            step = -1 if direction < 0 else 1
            cursor = index + step
            while 0 <= cursor < len(collection):
                candidate = collection[cursor]
                if (getattr(candidate, "group", "") or "").strip() == group:
                    return collection, index, cursor
                cursor += step
            return None
        return None

    def _can_move(self, item: object, direction: int) -> bool:
        return self._move_target(item, direction) is not None

    def _move_item(self, item: object, direction: int) -> None:
        """在同一分组内上移（direction=-1）或下移（+1）一项。

        渲染时分组是用 dict 按「首次出现顺序」收集的，组内顺序就是主列表顺序，
        所以只要在主列表里跟「同组的相邻项」交换位置，分组顺序和组内顺序都正确。
        跨组不交换 —— 否则同一个分组会被拆成两段。
        """
        found = self._move_target(item, direction)
        if not found:
            return
        collection, index, partner = found
        collection[index], collection[partner] = collection[partner], collection[index]
        self._refresh_rows()

    def _assign_group(self, item: object, group: str) -> None:
        if not hasattr(item, "group"):
            return
        item.group = group.strip()
        self._refresh_rows()

    def _prompt_group(self, item: object) -> None:
        if not hasattr(item, "group"):
            return
        group = simpledialog.askstring(
            "设置分组", "输入分组名称（留空=默认分组）：", parent=self.root, initialvalue=item.group
        )
        if group is None:
            return
        self._assign_group(item, group)

    def _remove_group(self, group: str) -> None:
        if not group:
            return
        if not messagebox.askyesno("删除分组", f"确定删除分组「{group}」？分组内标的会移到默认分组。", parent=self.root):
            return
        for item in (*self.settings.stocks, *self.settings.holdings, *self.settings.boards, *self.settings.markets):
            if getattr(item, "group", "") == group:
                item.group = ""
        self._refresh_rows()

    def _show_row_menu(self, event: tk.Event) -> None:
        row_data = getattr(event.widget, "_stock_row_data", None)
        if not isinstance(row_data, dict):
            self.menu.tk_popup(event.x_root, event.y_root)
            return
        item = row_data.get("item")
        target = row_data.get("chart_target")
        menu = tk.Menu(self.root, tearoff=False)

        if isinstance(target, ChartTarget):
            menu.add_command(label="打开日K", command=lambda t=target: self.show_chart(t, "daily"))
            menu.add_command(label="打开分时", command=lambda t=target: self.show_chart(t, "intraday"))
        code = self._row_code(item)
        if code:
            menu.add_separator()
            menu.add_command(label="东方财富网页版", command=lambda c=code: self._open_eastmoney(c))
            menu.add_command(label="东方财富股吧", command=lambda c=code: self._open_eastmoney_bar(c))
        if isinstance(item, (StockItem, HoldingItem, BoardItem, MarketItem)) and hasattr(item, "group"):
            default_name = self._default_group_name(item)
            menu.add_separator()
            menu.add_command(
                label="上移",
                state="normal" if self._can_move(item, -1) else "disabled",
                command=lambda i=item: self._move_item(i, -1),
            )
            menu.add_command(
                label="下移",
                state="normal" if self._can_move(item, 1) else "disabled",
                command=lambda i=item: self._move_item(i, 1),
            )
            menu.add_separator()
            menu.add_command(label="设置分组...", command=lambda i=item: self._prompt_group(i))
            submenu = tk.Menu(menu, tearoff=False)
            current = getattr(item, "group", "")
            for group in self._groups(default_name):
                submenu.add_command(
                    label=self._group_menu_label(group, current),
                    command=lambda g=group, i=item: self._assign_group(i, g),
                )
            submenu.add_separator()
            submenu.add_command(label="新建分组...", command=lambda i=item: self._prompt_group(i))
            menu.add_cascade(label="移动到分组", menu=submenu)
            if current:
                menu.add_command(label=f"删除分组「{current}」", command=lambda g=current: self._remove_group(g))
        if isinstance(item, HoldingItem):
            menu.add_separator()
            menu.add_command(label="编辑这笔持仓...", command=lambda i=item: self.open_holding_editor(i))
        if isinstance(item, (StockItem, BoardItem, MarketItem)):
            menu.add_separator()
            if hasattr(item, "name_hidden"):
                label = "显示名称" if item.name_hidden else "隐藏名称"
                menu.add_command(label=label, command=lambda i=item: self.toggle_name(i))
            if hasattr(item, "price_hidden"):
                label = "显示价格" if item.price_hidden else "隐藏价格"
                menu.add_command(label=label, command=lambda i=item: self.toggle_price(i))
        menu.add_separator()
        menu.add_command(label="分享收益图片…",command=self._open_share)
        menu.add_command(label="设置", command=self.open_settings)
        menu.add_command(label="退出", command=self.close)
        menu.tk_popup(event.x_root, event.y_root)

    @staticmethod
    def _default_group_name(item: object) -> str:
        if isinstance(item, HoldingItem):
            return HOLDING_GROUP_NAME
        if isinstance(item, MarketItem):
            return MARKET_GROUP_NAME
        if isinstance(item, BoardItem):
            return BOARD_GROUP_NAME
        return STOCK_GROUP_NAME

    def _group_menu_label(self, group: str, current: str) -> str:
        checked = "● " if group == current else "○ "
        return f"{checked}{group}"

    def finish_right_drag(self, event: tk.Event) -> None:
        if self.drag_moved:
            old_x = self.root.winfo_x()
            old_y = self.root.winfo_y()
            self._ensure_root_visible()
            self.chart_popup.follow_root_move(self.root.winfo_x() - old_x, self.root.winfo_y() - old_y)
            self.chart_popup.snap_to_root()
            self.settings.window_x = self.root.winfo_x()
            self.settings.window_y = self.root.winfo_y()
            save_settings(self.settings)
        else:
            self._show_row_menu(event)
        self.drag_start = None

    def start_main_resize(self, event: tk.Event) -> str | None:
        if self._window_resize_start or self.scale_drag_start:
            return "break"
        corner = self._main_resize_corner_at(event)
        if not corner:
            edge = self._window_edge_at(event)
            if not edge:
                return None
            self.root.update_idletasks()
            self._window_resize_start = (
                event.x_root,
                event.y_root,
                max(1, self.root.winfo_width()),
                max(1, self.root.winfo_height()),
                self.root.winfo_x(),
                self.root.winfo_y(),
                edge,
            )
            return "break"
        self.root.update_idletasks()
        self.scale_drag_start = (
            event.x_root,
            event.y_root,
            self.settings.scale,
            max(1, self.root.winfo_width()),
            max(1, self.root.winfo_height()),
            self.root.winfo_x(),
            self.root.winfo_y(),
            corner,
        )
        return "break"

    def on_main_resize(self, event: tk.Event) -> str | None:
        if self._window_resize_start:
            return self._on_window_resize(event)
        if not self.scale_drag_start:
            return None
        start_x, start_y, start_scale, start_w, start_h, window_x, window_y, corner = self.scale_drag_start
        new_scale = scale_from_corner_drag(
            start_scale,
            start_w,
            start_h,
            event.x_root - start_x,
            event.y_root - start_y,
            corner,
        )
        if new_scale != self.settings.scale:
            self.settings.scale = new_scale
            self._apply_scale()
            self.row_layout_signature = None
            self.render_rows({})
            self.root.update_idletasks()
        new_x = window_x
        new_y = window_y
        if "w" in corner:
            new_x = window_x + start_w - max(1, self.root.winfo_width())
        if "n" in corner:
            new_y = window_y + start_h - max(1, self.root.winfo_height())
        self._move_root(new_x, new_y)
        return "break"

    def finish_main_resize(self, _event: tk.Event) -> str | None:
        if self._window_resize_start:
            self._window_resize_start = None
            self._ensure_root_visible()
            self._save_window_geometry()
            self.chart_popup.snap_to_root()
            return "break"
        if not self.scale_drag_start:
            return None
        self.scale_drag_start = None
        self._ensure_root_visible()
        self._save_window_geometry()
        return "break"

    def _save_window_geometry(self) -> None:
        if self._compact: return
        self.root.update_idletasks()
        if self._maximized:
            return
        self.settings.window_width = self.root.winfo_width()
        self.settings.window_height = self.root.winfo_height()
        self.settings.window_x = self.root.winfo_x()
        self.settings.window_y = self.root.winfo_y()
        save_settings(self.settings)

    def _on_window_resize(self, event: tk.Event) -> str:
        start_x, start_y, start_w, start_h, window_x, window_y, edge = self._window_resize_start
        min_width = self._scaled(170)
        min_height = self._scaled(100)
        dx = event.x_root - start_x
        dy = event.y_root - start_y
        new_w, new_h = start_w, start_h
        new_x, new_y = window_x, window_y
        if "e" in edge:
            new_w = max(min_width, start_w + dx)
        if "s" in edge:
            new_h = max(min_height, start_h + dy)
        if "w" in edge:
            new_w = max(min_width, start_w - dx)
            new_x = window_x + (start_w - new_w)
        if "n" in edge:
            new_h = max(min_height, start_h - dy)
            new_y = window_y + (start_h - new_h)
        self.root.geometry(f"{new_w}x{new_h}+{new_x}+{new_y}")
        self.settings.window_width = new_w
        self.settings.window_height = new_h
        return "break"

    def _apply_resize_cursor(self, cursor: str, widget: tk.Widget | None = None) -> None:
        # 先把上一批被改过光标的控件恢复，避免鼠标划过多个控件后残留箭头
        for old in list(self._resize_cursor_widgets):
            try:
                if str(old.cget("cursor")) in RESIZE_CURSOR_VALUES:
                    old.configure(cursor=getattr(old, "_stock_default_cursor", ""))
            except (tk.TclError, AttributeError):
                pass
        self._resize_cursor_widgets.clear()
        if not cursor:
            return
        targets: list[tk.Widget] = [self.root]
        if widget is not None and widget is not self.root:
            targets.append(widget)
        for target in targets:
            try:
                target.configure(cursor=cursor)
                self._resize_cursor_widgets.add(target)
            except tk.TclError:
                pass

    def update_main_resize_cursor(self, event: tk.Event) -> None:
        if self._window_resize_start or self.scale_drag_start:
            return
        widget = event.widget
        if not isinstance(widget, tk.Widget):
            return
        # 四角优先给斜向箭头，其余边缘给水平/垂直双向箭头
        corner = self._main_resize_corner_at(event)
        edge = corner or self._window_edge_at(event)
        cursor = RESIZE_CURSORS.get(edge, "")
        if cursor == self._current_resize_cursor and widget in self._resize_cursor_widgets:
            return
        self._current_resize_cursor = cursor
        self._apply_resize_cursor(cursor, widget)

    def clear_main_resize_cursor(self, event: tk.Event) -> None:
        # 子控件之间移动也会触发 Leave，只有真正移出窗口才清除
        if self._window_resize_start or self.scale_drag_start:
            return
        x, y = event.x_root, event.y_root
        rx, ry = self.root.winfo_x(), self.root.winfo_y()
        rw, rh = self.root.winfo_width(), self.root.winfo_height()
        if x < rx or y < ry or x > rx + rw or y > ry + rh:
            self._current_resize_cursor = ""
            self._apply_resize_cursor("")

    def _main_resize_corner_at(self, event: tk.Event) -> str:
        x = event.x_root - self.root.winfo_x()
        y = event.y_root - self.root.winfo_y()
        width = max(1, self.root.winfo_width())
        height = max(1, self.root.winfo_height())
        size = max(MAIN_RESIZE_HANDLE, self._scaled(10))
        if x <= size and y <= size:
            return "nw"
        if x >= width - size and y <= size:
            return "ne"
        if x <= size and y >= height - size:
            return "sw"
        if x >= width - size and y >= height - size:
            return "se"
        return ""

    def _window_edge_at(self, event: tk.Event) -> str:
        x = event.x_root - self.root.winfo_x()
        y = event.y_root - self.root.winfo_y()
        width = max(1, self.root.winfo_width())
        height = max(1, self.root.winfo_height())
        margin = max(RESIZE_EDGE, self._scaled(6))
        edge = ""
        if y <= margin:
            edge = "n"
        elif y >= height - margin:
            edge = "s"
        if x <= margin:
            edge = "w" + edge
        elif x >= width - margin:
            edge = edge + "e"
        return edge

    def _snap_root_to_edges(self) -> None:
        """拖动松手后把窗口吸到屏幕边缘。

        只把「虚拟屏幕矩形」当作邻居传进去，于是四条边都能吸：左/上对齐到
        bounds.x / bounds.y，右/下对齐到 bounds.right / bounds.bottom。阈值沿用
        windowing 里的默认 16px —— 比鼠标手抖小，比刻意微调大，贴边手感刚好。
        """
        if self._maximized:
            return
        try:
            self.root.update_idletasks()
            width = max(1, self.root.winfo_width())
            height = max(1, self.root.winfo_height())
            bounds = virtual_screen_bounds(self.root)
            x, y = self.root.winfo_x(), self.root.winfo_y()
            snapped_x, snapped_y = snap_window_position(x, y, width, height, [bounds])
            if (snapped_x, snapped_y) == (x, y):
                return
            self._move_root(snapped_x, snapped_y)
            self.root.update_idletasks()
        except tk.TclError:
            return

    def _move_root(self, x: int, y: int) -> None:
        self.root.geometry(f"+{x}+{y}")

    def start_middle_opacity(self, event: tk.Event) -> None:
        self.opacity_drag_start = (event.y_root, self.settings.opacity)

    def on_middle_opacity(self, event: tk.Event) -> None:
        if not self.opacity_drag_start:
            return
        start_y, start_opacity = self.opacity_drag_start
        self.settings.opacity = opacity_from_middle_drag(start_opacity, event.y_root - start_y)
        self._apply_opacity()

    def finish_middle_opacity(self, _event: tk.Event) -> None:
        if not self.opacity_drag_start:
            return
        self.opacity_drag_start = None
        save_settings(self.settings)

    def reset_window_position(self) -> None:
        if self._maximized and self._restore_geometry:
            self.root.geometry(self._restore_geometry)
            self._maximized = False
            self._restore_geometry = None
            self.max_button.configure(text="□")
        self.settings.window_x = 80
        self.settings.window_y = 80
        self.root.geometry(f"+{self.settings.window_x}+{self.settings.window_y}")
        self._ensure_root_visible(save=True)

    def open_help(self) -> None:
        dialog = self._open_panel("help")
        if dialog is None:
            return
        prepare_dialog_for_hidden_layout(dialog, 420, 330)
        dialog.title(f"A股盯盘小窗 {APP_VERSION} · 使用说明")
        dialog.attributes("-topmost", True)
        dialog.resizable(True, True)
        self._apply_window_icon(dialog)

        text = tk.Text(dialog, wrap="word", height=13, font=self._font(9))
        text.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        guide = (
            f"A股盯盘小窗 {APP_VERSION}\n\n"
            "原作 xuanxuanjushi  ·  持仓版修改 © 2026 1187574340yangping-hash\n"
            "原项目 github.com/xuanxuanjushi/A-Share-Floating-Quote\n\n"
            "迷你条：悬停看个股，右键切换金额或百分比、截图导入和分享。\n"
            "双击打开完整持仓，Esc 收起。分享前请检查预览，导入前请核对成本。\n\n"
            "操作指南：\n"
            "• 按住顶部左侧 ⠿ 图标拖动窗口；拖动四边调整宽高，边缘会显示拉伸光标。\n"
            "• 顶部标签切换「自选」和「我的持仓」；滚轮在列表任意位置上下滚动。\n"
            "• 左键点击价格打开日K，点击涨跌幅打开分时图。\n"
            "• 右键点击任意一行：打开K线、东方财富网页、股吧、设置/移动分组、隐藏名称或价格。\n"
            "• 右键空白处打开设置、缩放、透明度、开机启动、启动后隐藏到托盘、查看异常日志和退出；双击标题栏最大化/还原。\n"
            "• 最小化/关闭托盘：隐藏到托盘后可从托盘恢复或退出。\n"
            "• 右键菜单「透明度」可调 0-100%：背景严格按数值变透明，0% 时背景完全隐藏，文字永远不透明。\n\n"
            "快捷键与鼠标快捷操作：\n"
            "• F1：打开使用说明；Ctrl+,：打开设置；Ctrl+R：立即刷新行情。\n"
            "• Ctrl+Tab：切换「自选/我的持仓」；Ctrl+H：隐藏到托盘。\n"
            "• 鼠标中键上下拖动：调节背景透明度，文字始终保持 100% 清晰。\n"
            "• 顶部左侧 ⠿ 是专用拖动手柄；标题区和下一行时间/状态区也可以拖动。\n"
            "• 双击标题栏：最大化/还原；鼠标滚轮：滚动列表。\n"
            "• 拖动窗口松手时靠近屏幕边缘会自动吸附对齐。\n"
            "• 在任意一行上右键：上移/下移调整顺序、设置分组、打开K线或东方财富网页。\n\n"
            "持仓快捷操作：\n"
            "• 右键窗口空白处 → 快速添加持仓：直接填写代码、金额和买入价。\n"
            "• 右键任意持仓行 → 编辑这笔持仓：无需进入完整设置页。\n"
            "• 快速持仓窗口按 Enter 保存、Esc 取消；保存后立即刷新市值与盈亏。\n\n"
            "版本说明：\n"
            "• 持仓总览、标签记忆、指数分区、顶部时钟和市场状态、白灰交替列表。\n"
            "• K线行情在后台安全加载；关闭图表或退出时不会再产生 Tk 线程异常。\n"
            "• 手动刷新会显示进度；刷新正忙时自动排队，完成后补刷一次。\n"
            "• 配置自动备份、损坏恢复、异常日志（菜单可查看）和开机启动设置。\n\n"
        )
        text.insert("1.0", guide)
        text.configure(state="disabled")

        link = tk.Label(
            dialog,
            text=REPO_URL,
            fg="#2563eb",
            font=self._font(8),
            cursor="hand2",
        )
        link.pack(padx=12, pady=(0, 4), anchor="w")
        link.bind("<Button-1>", lambda _event: webbrowser.open(REPO_URL))

        ttk.Button(dialog, text="关闭", command=dialog.destroy).pack(padx=12, pady=(0, 12), anchor="e")
        self._place_dialog_near_root(dialog)

    def open_opacity(self) -> None:
        dialog = self._open_panel("opacity")
        if dialog is None:
            return
        dialog.title("透明度")
        dialog.attributes("-topmost", True)
        dialog.resizable(False, False)
        self._apply_window_icon(dialog)
        original = self.settings.opacity
        value = tk.DoubleVar(value=round(original * 100))
        readout = ttk.Label(dialog, text=f"{int(round(value.get()))}%")

        ttk.Label(
            dialog,
            text="不透明度（仅背景，0% = 背景完全透明；文字始终不透明）",
        ).pack(padx=14, pady=(12, 4))

        def on_change(_event: object = None) -> None:
            percent = int(round(value.get()))
            readout.configure(text=f"{percent}%")
            self.settings.opacity = percent / 100
            self._apply_opacity()

        scale = ttk.Scale(
            dialog,
            from_=0,
            to=100,
            orient="horizontal",
            variable=value,
            command=on_change,
        )
        scale.pack(padx=14, pady=6, fill="x")
        readout.pack(pady=(0, 4))

        def apply_opacity() -> None:
            on_change()
            save_settings(self.settings)
            dialog.destroy()

        def cancel_opacity() -> None:
            # Esc / closing without 完成 must not leave a preview-only value.
            self.settings.opacity = original
            self._apply_opacity()
            dialog.destroy()

        dialog.protocol("WM_DELETE_WINDOW", cancel_opacity)
        dialog.bind("<Escape>", lambda _event: cancel_opacity(), add="+")

        ttk.Button(dialog, text="完成", command=apply_opacity).pack(padx=14, pady=(6, 12))
        self._place_dialog_near_root(dialog)

    def open_scale(self) -> None:
        dialog = self._open_panel("scale")
        if dialog is None:
            return
        dialog.title("缩放")
        dialog.attributes("-topmost", True)
        dialog.resizable(False, False)
        self._apply_window_icon(dialog)
        value = tk.DoubleVar(value=self.settings.scale)

        ttk.Label(dialog, text="小窗大小").pack(padx=14, pady=(12, 4))
        scale = ttk.Scale(dialog, from_=MIN_MAIN_SCALE, to=MAX_MAIN_SCALE, orient="horizontal", variable=value)
        scale.pack(padx=14, pady=6, fill="x")

        def apply_scale() -> None:
            self.settings.scale = round(value.get(), 2)
            save_settings(self.settings)
            self._apply_scale()
            self.row_layout_signature = None
            self.render_rows({})
            self.refresh_quotes()

        ttk.Button(dialog, text="应用", command=apply_scale).pack(padx=14, pady=(6, 12))
        self._place_dialog_near_root(dialog)

    def open_settings(self) -> None:
        dialog = self._open_panel("settings")
        if dialog is None:
            return
        prepare_dialog_for_hidden_layout(dialog, 960, 720)
        dialog.title("设置")
        dialog.attributes("-topmost", True)
        dialog.minsize(900, 640)
        dialog.resizable(True, True)
        dialog.configure(bg="#0f172a")
        self._apply_window_icon(dialog)

        stock_entries: list[dict[str, object]] = []
        holding_entries: list[dict[str, object]] = []
        board_entries: list[dict[str, object]] = []
        market_entries: list[dict[str, object]] = []
        base_width = 1040
        min_height = 720
        settings_ready = False

        settings_shell = tk.Frame(dialog, bg="#0f172a")
        settings_shell.pack(fill="both", expand=True)
        settings_canvas = tk.Canvas(settings_shell, bg="#0f172a", highlightthickness=0, bd=0)
        settings_scrollbar = ttk.Scrollbar(settings_shell, orient="vertical", command=settings_canvas.yview)
        settings_scrollbar.pack(side="right", fill="y")
        settings_canvas.pack(side="left", fill="both", expand=True)
        settings_canvas.configure(yscrollcommand=settings_scrollbar.set)
        content = tk.Frame(settings_canvas, bg="#0f172a", padx=18, pady=14)
        content_window = settings_canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind(
            "<Configure>",
            lambda _event: settings_canvas.configure(scrollregion=settings_canvas.bbox("all")),
        )
        settings_canvas.bind(
            "<Configure>",
            lambda event: settings_canvas.itemconfigure(content_window, width=event.width),
        )
        settings_canvas.bind(
            "<MouseWheel>",
            lambda event: settings_canvas.yview_scroll(int(-event.delta / 120), "units"),
        )

        def adjust_dialog_size(place: bool = False) -> None:
            dialog.update_idletasks()
            bounds = virtual_screen_bounds(self.root)
            max_width = max(900, bounds.width - 80)
            max_height = max(520, bounds.height - 80)
            wanted_width = max(base_width, content.winfo_reqwidth() + 36)
            wanted_height = max(min_height, content.winfo_reqheight() + 24)
            width = min(wanted_width, max_width)
            height = min(wanted_height, max_height)
            if place:
                dialog.geometry(f"{width}x{height}")
                self._place_dialog_near_root(dialog)
                return
            x, y = clamp_window_position(dialog.winfo_x(), dialog.winfo_y(), width, height, bounds)
            dialog.geometry(f"{width}x{height}+{x}+{y}")

        def relabel_rows(entries: list[dict[str, object]], prefix: str = "代码") -> None:
            index = 1
            for entry_data in entries:
                if entry_data.get("removed"):
                    continue
                index_label = entry_data.get("index_label")
                if index_label:
                    index_label.configure(text=f"{index}. {prefix}")
                index += 1

        def schedule_settings_resize() -> None:
            if settings_ready:
                dialog.after_idle(lambda: adjust_dialog_size(place=False))

        def label(parent, text: str, size: int = 10, weight: str = "normal") -> tk.Label:
            return tk.Label(parent, text=text, bg="#0f172a", fg="#dbeafe", font=("Microsoft YaHei UI", size, weight))

        def text_entry(parent, variable: tk.StringVar, width: int) -> tk.Entry:
            return tk.Entry(
                parent,
                textvariable=variable,
                width=width,
                bg="#111827",
                fg="#e5e7eb",
                insertbackground="#38bdf8",
                relief="flat",
                highlightthickness=1,
                highlightbackground="#334155",
                highlightcolor="#38bdf8",
                font=("Microsoft YaHei UI", 10),
            )

        def check(parent, text: str, variable: tk.BooleanVar) -> tk.Checkbutton:
            return tk.Checkbutton(
                parent,
                text=text,
                variable=variable,
                bg="#0f172a",
                fg="#cbd5e1",
                activebackground="#0f172a",
                activeforeground="#ffffff",
                selectcolor="#111827",
                font=("Microsoft YaHei UI", 9),
            )

        def button(parent, text: str, command, width: int | None = None) -> tk.Button:
            return tk.Button(
                parent,
                text=text,
                command=command,
                width=width or 0,
                bg="#1e293b",
                fg="#e5e7eb",
                activebackground="#334155",
                activeforeground="#ffffff",
                relief="flat",
                bd=0,
                padx=10,
                pady=5,
                font=("Microsoft YaHei UI", 9),
            )

        title_row = tk.Frame(content, bg="#0f172a")
        title_row.pack(fill="x", pady=(0, 6))
        label(title_row, "自选", 11, "bold").pack(side="left")
        tools_row = tk.Frame(title_row, bg="#0f172a")
        tools_row.pack(side="right")
        stock_rows = tk.Frame(content, bg="#0f172a")
        stock_rows.pack(fill="x")

        def add_stock_row(stock: StockItem | None = None) -> None:
            item = stock or StockItem()
            index = len(stock_entries) + 1
            row = tk.Frame(stock_rows, bg="#0f172a")
            row.pack(fill="x", pady=(4, 0))

            index_label = label(row, f"{index}. 代码")
            index_label.grid(row=0, column=0, sticky="w", padx=(0, 4))
            code_var = tk.StringVar(value=item.code)
            text_entry(row, code_var, 13).grid(row=0, column=1, padx=(0, 10))

            label(row, "名称").grid(row=0, column=2, sticky="w", padx=(0, 4))
            name_var = tk.StringVar(value=item.name)
            text_entry(row, name_var, 18).grid(row=0, column=3, padx=(0, 10))

            label(row, "分组").grid(row=0, column=4, sticky="w", padx=(0, 4))
            group_var = tk.StringVar(value=item.group)
            text_entry(row, group_var, 10).grid(row=0, column=5, padx=(0, 10))

            enabled_var = tk.BooleanVar(value=item.enabled)
            hidden_var = tk.BooleanVar(value=item.name_hidden)
            price_hidden_var = tk.BooleanVar(value=item.price_hidden)
            check(row, "显示", enabled_var).grid(row=0, column=6, padx=(0, 8), sticky="w")
            check(row, "隐藏名称", hidden_var).grid(row=0, column=7, padx=(0, 8), sticky="w")
            check(row, "隐藏价格", price_hidden_var).grid(row=0, column=8, padx=(0, 8), sticky="w")
            entry = {
                "row": row,
                "index_label": index_label,
                "code": code_var,
                "name": name_var,
                "group": group_var,
                "enabled": enabled_var,
                "hidden": hidden_var,
                "price_hidden": price_hidden_var,
                "removed": False,
            }

            def remove_row() -> None:
                entry["removed"] = True
                row.destroy()
                relabel_rows(stock_entries)
                schedule_settings_resize()

            button(row, "删除", remove_row, width=5).grid(row=0, column=9, sticky="e")
            stock_entries.append(entry)
            relabel_rows(stock_entries)
            schedule_settings_resize()

        for stock in self._settings_items(self.settings.stocks, StockItem):
            add_stock_row(stock)

        button(content, "添加自选", add_stock_row).pack(anchor="w", pady=(8, 14))

        label(content, "我的持仓", 11, "bold").pack(anchor="w", pady=(0, 6))
        holding_rows = tk.Frame(content, bg="#0f172a")
        holding_rows.pack(fill="x")

        def add_holding_row(holding: HoldingItem | None = None) -> None:
            item = holding or HoldingItem()
            index = len(holding_entries) + 1
            row = tk.Frame(holding_rows, bg="#0f172a")
            row.pack(fill="x", pady=(4, 0))
            index_label = label(row, f"{index}. 代码")
            index_label.grid(row=0, column=0, sticky="w", padx=(0, 4))
            code_var = tk.StringVar(value=item.code)
            text_entry(row, code_var, 13).grid(row=0, column=1, padx=(0, 10))
            label(row, "名称").grid(row=0, column=2, sticky="w", padx=(0, 4))
            name_var = tk.StringVar(value=item.name)
            text_entry(row, name_var, 16).grid(row=0, column=3, padx=(0, 10))
            label(row, "买入金额").grid(row=0, column=4, sticky="w", padx=(0, 4))
            amount_var = tk.StringVar(value=(f"{item.amount:g}" if item.amount else ""))
            text_entry(row, amount_var, 12).grid(row=0, column=5, padx=(0, 10))
            label(row, "买入价").grid(row=0, column=6, sticky="w", padx=(0, 4))
            buy_price_var = tk.StringVar(value=(f"{item.buy_price:.12g}" if item.buy_price else ""))
            text_entry(row, buy_price_var, 10).grid(row=0, column=7, padx=(0, 10))
            label(row, "分组").grid(row=0, column=8, sticky="w", padx=(0, 4))
            group_var = tk.StringVar(value=item.group)
            text_entry(row, group_var, 10).grid(row=0, column=9, padx=(0, 10))
            enabled_var = tk.BooleanVar(value=item.enabled)
            check(row, "显示", enabled_var).grid(row=0, column=10, padx=(0, 8), sticky="w")
            entry = {
                "row": row,
                "index_label": index_label,
                "code": code_var,
                "name": name_var,
                "amount": amount_var,
                "buy_price": buy_price_var,
                "group": group_var,
                "enabled": enabled_var,
                "removed": False,
            }

            def remove_row() -> None:
                entry["removed"] = True
                row.destroy()
                relabel_rows(holding_entries)
                schedule_settings_resize()

            button(row, "删除", remove_row, width=5).grid(row=0, column=11, sticky="e")
            holding_entries.append(entry)
            relabel_rows(holding_entries)
            schedule_settings_resize()

        for holding in self._settings_items(self.settings.holdings, HoldingItem):
            add_holding_row(holding)

        button(content, "添加持仓", add_holding_row).pack(anchor="w", pady=(8, 14))

        label(content, "板块", 11, "bold").pack(anchor="w", pady=(0, 6))
        board_rows = tk.Frame(content, bg="#0f172a")
        board_rows.pack(fill="x")

        def add_board_row(board: BoardItem | None = None) -> None:
            item = board or BoardItem()
            index = len(board_entries) + 1
            row = tk.Frame(board_rows, bg="#0f172a")
            row.pack(fill="x", pady=(4, 0))

            index_label = label(row, f"{index}. 代码")
            index_label.grid(row=0, column=0, sticky="w", padx=(0, 4))
            code_var = tk.StringVar(value=item.code)
            text_entry(row, code_var, 13).grid(row=0, column=1, padx=(0, 10))

            label(row, "名称").grid(row=0, column=2, sticky="w", padx=(0, 4))
            name_var = tk.StringVar(value=item.name)
            text_entry(row, name_var, 18).grid(row=0, column=3, padx=(0, 10))

            label(row, "分组").grid(row=0, column=4, sticky="w", padx=(0, 4))
            group_var = tk.StringVar(value=item.group)
            text_entry(row, group_var, 10).grid(row=0, column=5, padx=(0, 10))

            enabled_var = tk.BooleanVar(value=item.enabled)
            hidden_var = tk.BooleanVar(value=item.name_hidden)
            price_hidden_var = tk.BooleanVar(value=item.price_hidden)
            check(row, "显示", enabled_var).grid(row=0, column=6, padx=(0, 8), sticky="w")
            check(row, "隐藏名称", hidden_var).grid(row=0, column=7, padx=(0, 8), sticky="w")
            check(row, "隐藏价格", price_hidden_var).grid(row=0, column=8, padx=(0, 8), sticky="w")
            entry = {
                "row": row,
                "index_label": index_label,
                "code": code_var,
                "name": name_var,
                "group": group_var,
                "enabled": enabled_var,
                "hidden": hidden_var,
                "price_hidden": price_hidden_var,
                "removed": False,
            }

            def remove_row() -> None:
                entry["removed"] = True
                row.destroy()
                relabel_rows(board_entries)
                schedule_settings_resize()

            button(row, "删除", remove_row, width=5).grid(row=0, column=9, sticky="e")
            board_entries.append(entry)
            relabel_rows(board_entries)
            schedule_settings_resize()

        for board in self._settings_items(self.settings.boards, BoardItem):
            add_board_row(board)

        button(content, "添加板块", add_board_row).pack(anchor="w", pady=(8, 14))

        label(content, "自选指数", 11, "bold").pack(anchor="w", pady=(0, 6))
        market_rows = tk.Frame(content, bg="#0f172a")
        market_rows.pack(fill="x")

        def add_market_row(market: MarketItem | None = None) -> None:
            item = market or MarketItem()
            index = len(market_entries) + 1
            row = tk.Frame(market_rows, bg="#0f172a")
            row.pack(fill="x", pady=(4, 0))

            index_label = label(row, f"{index}. 指数")
            index_label.grid(row=0, column=0, sticky="w", padx=(0, 4))
            key_var = tk.StringVar(value=item.key)
            text_entry(row, key_var, 13).grid(row=0, column=1, padx=(0, 10))

            label(row, "名称").grid(row=0, column=2, sticky="w", padx=(0, 4))
            name_var = tk.StringVar(value=item.name)
            text_entry(row, name_var, 18).grid(row=0, column=3, padx=(0, 10))

            label(row, "分组").grid(row=0, column=4, sticky="w", padx=(0, 4))
            group_var = tk.StringVar(value=item.group)
            text_entry(row, group_var, 10).grid(row=0, column=5, padx=(0, 10))

            enabled_var = tk.BooleanVar(value=item.enabled)
            hidden_var = tk.BooleanVar(value=item.name_hidden)
            price_hidden_var = tk.BooleanVar(value=item.price_hidden)
            check(row, "显示", enabled_var).grid(row=0, column=6, padx=(0, 8), sticky="w")
            check(row, "隐藏名称", hidden_var).grid(row=0, column=7, padx=(0, 8), sticky="w")
            check(row, "隐藏价格", price_hidden_var).grid(row=0, column=8, padx=(0, 8), sticky="w")
            entry = {
                "row": row,
                "index_label": index_label,
                "key": key_var,
                "name": name_var,
                "group": group_var,
                "enabled": enabled_var,
                "hidden": hidden_var,
                "price_hidden": price_hidden_var,
                "removed": False,
            }

            def remove_row() -> None:
                entry["removed"] = True
                row.destroy()
                relabel_rows(market_entries, "指数")
                schedule_settings_resize()

            button(row, "删除", remove_row, width=5).grid(row=0, column=9, sticky="e")
            market_entries.append(entry)
            relabel_rows(market_entries, "指数")
            schedule_settings_resize()

        for market in self._settings_items(self.settings.markets, MarketItem):
            add_market_row(market)

        button(content, "添加自选指数", add_market_row).pack(anchor="w", pady=(8, 14))

        refresh_row = tk.Frame(content, bg="#0f172a")
        refresh_row.pack(fill="x", pady=(0, 10))
        label(refresh_row, "刷新间隔(秒)").pack(side="left")
        refresh_var = tk.StringVar(value=str(self.settings.refresh_seconds))
        text_entry(refresh_row, refresh_var, 8).pack(side="left", padx=8)

        hint = "自选和持仓均可填股票或ETF代码；持仓填写买入金额和买入价后，自动计算份额、当前市值、浮动盈亏和收益率。"
        tk.Label(content, text=hint, bg="#0f172a", fg="#94a3b8", font=("Microsoft YaHei UI", 9)).pack(anchor="w", pady=(0, 12))

        button_row = tk.Frame(content, bg="#0f172a")
        button_row.pack(fill="x")

        def collect_dialog_settings() -> AppSettings | None:
            stocks: list[StockItem] = []
            for entry in stock_entries:
                if entry.get("removed"):
                    continue
                code_var = entry["code"]
                name_var = entry["name"]
                group_var = entry["group"]
                enabled_var = entry["enabled"]
                hidden_var = entry["hidden"]
                price_hidden_var = entry["price_hidden"]
                code = normalize_stock_code(code_var.get())
                item = StockItem(
                    code=code,
                    name=name_var.get().strip(),
                    enabled=enabled_var.get(),
                    name_hidden=hidden_var.get(),
                    price_hidden=price_hidden_var.get(),
                    group=group_var.get().strip(),
                )
                if item.has_content():
                    stocks.append(item)
            holdings: list[HoldingItem] = []
            for entry in holding_entries:
                if entry.get("removed"):
                    continue
                try:
                    amount = float(entry["amount"].get().strip() or 0)
                    buy_price = float(entry["buy_price"].get().strip() or 0)
                except ValueError:
                    messagebox.showerror("设置错误", "持仓的买入金额和买入价必须填写数字。")
                    return None
                if amount < 0 or buy_price < 0:
                    messagebox.showerror("设置错误", "持仓的买入金额和买入价不能小于 0。")
                    return None
                item = HoldingItem(
                    code=normalize_stock_code(entry["code"].get()),
                    name=entry["name"].get().strip(),
                    amount=amount,
                    buy_price=buy_price,
                    enabled=entry["enabled"].get(),
                    group=entry["group"].get().strip(),
                )
                if item.has_content():
                    if amount <= 0 or buy_price <= 0:
                        messagebox.showerror("设置错误", "每笔持仓都需要填写大于 0 的买入金额和买入价。")
                        return None
                    holdings.append(item)
            boards: list[BoardItem] = []
            for entry in board_entries:
                if entry.get("removed"):
                    continue
                code_var = entry["code"]
                name_var = entry["name"]
                group_var = entry["group"]
                enabled_var = entry["enabled"]
                hidden_var = entry["hidden"]
                price_hidden_var = entry["price_hidden"]
                code = normalize_board_code(code_var.get())
                item = BoardItem(
                    code=code,
                    name=name_var.get().strip(),
                    enabled=enabled_var.get(),
                    name_hidden=hidden_var.get(),
                    price_hidden=price_hidden_var.get(),
                    group=group_var.get().strip(),
                )
                if item.has_content():
                    boards.append(item)
            markets: list[MarketItem] = []
            for entry in market_entries:
                if entry.get("removed"):
                    continue
                key_var = entry["key"]
                name_var = entry["name"]
                group_var = entry["group"]
                enabled_var = entry["enabled"]
                hidden_var = entry["hidden"]
                price_hidden_var = entry["price_hidden"]
                item = MarketItem(
                    key=normalize_market_key(key_var.get()),
                    name=name_var.get().strip(),
                    enabled=enabled_var.get(),
                    name_hidden=hidden_var.get(),
                    price_hidden=price_hidden_var.get(),
                    group=group_var.get().strip(),
                )
                if item.has_content():
                    markets.append(item)

            def market_on(key: str) -> bool:
                return any(market.key == key and market.enabled for market in markets)

            try:
                refresh_seconds = max(1, int(refresh_var.get()))
            except ValueError:
                messagebox.showerror("设置错误", "刷新间隔需要填写数字，且不少于 1 秒。")
                return None

            new_settings = AppSettings(
                mini_percent=self.settings.mini_percent,
                mini_x=self.settings.mini_x,mini_y=self.settings.mini_y,
                cash_balance=self.settings.cash_balance, last_view=self._active_view,
                stocks=stocks,
                holdings=holdings,
                boards=boards,
                markets=markets,
                show_gold=market_on("gold"),
                show_brent=market_on("brent"),
                show_nasdaq=market_on("nasdaq"),
                show_shanghai=market_on("shanghai"),
                opacity=self.settings.opacity,
                scale=self.settings.scale,
                always_on_top=self.settings.always_on_top,
                refresh_seconds=refresh_seconds,
                window_x=self.settings.window_x,
                window_y=self.settings.window_y,
                window_width=self.settings.window_width,
                window_height=self.settings.window_height,
                chart_width=self.settings.chart_width,
                chart_height=self.settings.chart_height,
            )
            return new_settings

        def apply_settings(new_settings: AppSettings) -> None:
            self.settings = new_settings
            self.chart_popup.settings = self.settings
            save_settings(self.settings)
            self.row_layout_signature = None
            self.render_rows({})
            self.refresh_quotes()

        def export_current_settings() -> None:
            new_settings = collect_dialog_settings()
            if not new_settings:
                return
            path = filedialog.asksaveasfilename(
                parent=dialog,
                title="导出配置",
                defaultextension=".json",
                filetypes=[("JSON 配置", "*.json"), ("所有文件", "*.*")],
                initialfile="A股盯盘小窗配置.json",
            )
            if not path:
                return
            try:
                export_settings(new_settings, path)
            except OSError as exc:
                messagebox.showerror("导出失败", f"配置文件写入失败：{exc}")
                return
            messagebox.showinfo("导出完成", "配置已导出。")

        def import_current_settings() -> None:
            path = filedialog.askopenfilename(
                parent=dialog,
                title="导入配置",
                filetypes=[("JSON 配置", "*.json"), ("所有文件", "*.*")],
            )
            if not path:
                return
            try:
                imported_settings = import_settings(path)
            except (OSError, ValueError) as exc:
                messagebox.showerror("导入失败", f"配置文件读取失败：{exc}")
                return
            apply_settings(imported_settings)
            dialog.destroy()
            messagebox.showinfo("导入完成", "配置已导入并刷新。")

        def save_dialog() -> None:
            new_settings = collect_dialog_settings()
            if not new_settings:
                return
            apply_settings(new_settings)
            dialog.destroy()

        button(button_row, "保存", save_dialog, width=8).pack(side="right")
        button(button_row, "取消", dialog.destroy, width=8).pack(side="right", padx=8)
        button(tools_row, "导入配置", import_current_settings, width=9).pack(side="right", padx=(8, 0))
        button(tools_row, "导出配置", export_current_settings, width=9).pack(side="right")
        settings_ready = True
        adjust_dialog_size(place=True)

    def close(self) -> None:
        if self._closing:
            return
        self._closing = True
        if self._drag_job is not None:
            self.root.after_cancel(self._drag_job)
            self._drag_job = None
        if self._tray_job:
            self.root.after_cancel(self._tray_job)
        if self._wake_job:
            self.root.after_cancel(self._wake_job)
            self._wake_job = None
        if self._clock_job:
            self.root.after_cancel(self._clock_job)
            self._clock_job = None
        if self._luma_job:
            try:
                self.root.after_cancel(self._luma_job)
            except (tk.TclError, ValueError):
                pass
            self._luma_job = None
        if self._luma_debounce_job:
            try:
                self.root.after_cancel(self._luma_debounce_job)
            except (tk.TclError, ValueError):
                pass
            self._luma_debounce_job = None
        close_wake_event()
        if self._tray is not None:
            self._tray.close()
        if self.refresh_job:
            self.root.after_cancel(self.refresh_job)
        self.chart_popup.close()
        if self._maximized and self._restore_geometry:
            self.root.geometry(self._restore_geometry)
            self._maximized = False
            self._restore_geometry = None
            self.max_button.configure(text="□")
        self._ensure_root_visible()
        self._save_window_geometry()
        backdrop = getattr(self, "backdrop", None)
        if backdrop is not None:
            try:
                backdrop.destroy()
            except tk.TclError:
                pass
        self.root.destroy()

    def _row_bg(self, index: int = 0) -> str:
        return ROW_BG_A if int(index) % 2 else ROW_BG_B

    def _font(self, size: int, family: str = "Microsoft YaHei UI", weight: str = "normal") -> tuple[str, int, str]:
        return (family, max(8, self._scaled(size) + 1), weight)

    def _scaled(self, value: int) -> int:
        return max(1, round(value * self.settings.scale))

    def _title_bar_height(self) -> int:
        """标题栏高度，按字体实际行高算。

        `_font()` 的字号有 8pt 下限，而 `_scaled()` 会随缩放一起变小，所以
        「按比例算高度」在缩小窗口时必然小于文字行高，标题会被上下切掉（用户
        反馈的「抬头看不见了」）。这里改成行高 + 内边距，缩放再小也不会切字。
        """
        # 页头是最主要的拖动入口，不能跟着窗口缩放到难以抓取。
        return max(48, self._scaled(48), self._line_height(10) + 22)

    def _info_bar_height(self) -> int:
        return max(30, self._scaled(30), self._line_height(8) + 12)

    def _tab_bar_height(self) -> int:
        return max(self._scaled(30), self._line_height(9) + self._scaled(8))

    def _line_height(self, size: int) -> int:
        """字体真实行高（像素），带缓存。"""
        key = (size, round(self.settings.scale, 3))
        cached = self._line_height_cache.get(key)
        if cached is not None:
            return cached
        try:
            height = int(tkfont.Font(font=self._font(size)).metrics("linespace"))
        except (tk.TclError, AttributeError):
            height = self._scaled(size) + 8
        height = max(1, height)
        self._line_height_cache[key] = height
        return height

    def _fit_chrome_heights(self) -> None:
        """让标题栏 / 信息条 / 页签至少和里面的文字一样高，绝不切字。

        单靠字号算高度不可靠：Tk 的 Label 还有自己的 pady/border，且字号有
        8pt 下限。这里直接取子控件的 `winfo_reqheight()` 作为下限。
        """
        for frame, floor in (
            (self.title_bar, self._title_bar_height),
            (self.info_bar, self._info_bar_height),
            (self.view_tabs, self._tab_bar_height),
        ):
            try:
                need = int(floor())
                for child in frame.winfo_children():
                    try:
                        need = max(need, int(child.winfo_reqheight()))
                    except tk.TclError:
                        continue
                frame.configure(height=need)
            except tk.TclError:
                continue

    def _apply_scale(self) -> None:
        self.container.configure(padx=self._scaled(6), pady=self._scaled(4))
        self.drag_handle.configure(
            font=self._font(16, weight="bold"), padx=max(10, self._scaled(10))
        )
        self.title_label.configure(font=self._font(10))
        self.status_label.configure(font=self._font(9))
        self.clock_label.configure(font=self._font(8))
        self.session_label.configure(font=self._font(8))
        for button in (
            self.help_button,
            self.pin_button,
            self.min_button,
            self.max_button,
            self.opacity_button,
            self.close_button,
        ):
            button.configure(font=self._font(9))
        self.watchlist_tab.configure(font=self._font(9, weight="bold"))
        self.holdings_tab.configure(font=self._font(9, weight="bold"))
        # 字号改完再量高度，保证标题栏永远装得下文字。
        self._fit_chrome_heights()
        self._update_scroll_region()
        self._sync_backdrop()

    def _settings_items(self, items: list[StockItem] | list[BoardItem], item_type):
        filled_items = list(items)
        empty_count = max(0, 3 - len(filled_items))
        return filled_items + [item_type() for _ in range(empty_count)]

    def _resource_path(self, relative_path: str) -> Path:
        base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
        return base_path / relative_path

    def _apply_window_icon(self, window: tk.Tk | tk.Toplevel) -> None:
        if self.icon_path.exists():
            try:
                window.iconbitmap(str(self.icon_path))
            except tk.TclError:
                pass

    def _open_panel(self, key: str) -> tk.Toplevel | None:
        """Return a fresh panel window, or None when an existing one was reused."""
        if focus_existing_panel(self.panels.get(key)):
            return None
        dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        self.panels[key] = dialog

        def _forget() -> None:
            if self.panels.get(key) is dialog:
                self.panels.pop(key, None)

        dialog.bind("<Destroy>", lambda event: _forget() if event.widget is dialog else None, add="+")
        dialog.bind("<Escape>", lambda _event: dialog.destroy(), add="+")
        return dialog

    def _place_dialog_near_root(self, dialog: tk.Toplevel) -> None:
        self._ensure_root_visible(save=True)
        self.root.update_idletasks()
        dialog.update_idletasks()

        gap = 8
        root_x = self.root.winfo_x()
        root_y = self.root.winfo_y()
        root_w = max(1, self.root.winfo_width())
        dialog_w = max(1, dialog.winfo_width())
        dialog_h = max(1, dialog.winfo_height())

        bounds = virtual_screen_bounds(self.root)
        x = root_x + root_w + gap
        if x + dialog_w > bounds.right - 20:
            x = root_x - dialog_w - gap

        y = root_y
        x, y = clamp_window_position(x, y, dialog_w, dialog_h, bounds)

        dialog.geometry(f"+{x}+{y}")
        dialog.deiconify()
        dialog.update_idletasks()
        reveal_prepared_dialog(dialog)
        dialog.lift()
        if self.root.focus_displayof() is not None:
            # Only take keyboard focus when this app already owns it.
            try:
                dialog.focus_set()
            except tk.TclError:
                pass

    def _ensure_root_visible(self, save: bool = False) -> None:
        self.root.update_idletasks()
        width = max(1, self.root.winfo_width())
        height = max(1, self.root.winfo_height())
        bounds = virtual_screen_bounds(self.root)
        x, y = clamp_window_position(self.root.winfo_x(), self.root.winfo_y(), width, height, bounds)
        if x != self.root.winfo_x() or y != self.root.winfo_y():
            self.root.geometry(f"+{x}+{y}")
            self.root.update_idletasks()
        self._sync_backdrop()
        if save and not self._compact:
            self.settings.window_x = x
            self.settings.window_y = y
            save_settings(self.settings)
