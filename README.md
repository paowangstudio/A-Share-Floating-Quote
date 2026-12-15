<h1 align="center">A股盯盘小窗</h1>
<p align="center"><b>A-Share Floating Quote</b></p>
<p align="center">Windows 10/11 · Python + Tkinter · 免费公开行情源</p>

> 一个轻量桌面悬浮盯盘小工具，支持股票、ETF 和板块盯盘，并内置黄金、布伦特原油、纳指、上证指数等指标。
>
> A lightweight always-on-top floating quote window for stocks, ETFs and sectors, with built-in indicators for gold, Brent crude, Nasdaq and the Shanghai Composite.

> 关键词：盯盘、悬浮窗、股票、ETF、板块、实时行情 / Keywords: stock quotes, floating window, always on top, ETF, sector, market data, Tkinter, a-share

[简体中文](#界面预览) | [English](#english)

## 界面预览

![盯盘小窗 v1.1.3](docs/images/floater-v1.1.3.png)

> 自选标签页：顶部实时时钟与市场状态、白灰交替列表、指数独立分区，红涨绿跌。

### 功能架构图解

![功能架构](docs/images/architecture.svg)

> 交互入口 → 显示分区 → 数据层 → 稳定性支撑，四个层次一目了然。

## 持仓版 v1.5.1

基于 [xuanxuanjushi 的原项目](https://github.com/xuanxuanjushi/A-Share-Floating-Quote) 开发。持仓版由 [paowangstudio](https://github.com/paowangstudio) 维护。见 [版权及第三方声明](NOTICE.md)。

- 鼠标悬停查看个股，移开收起。右键切换金额或百分比，汇总与个股同步。双击进入完整窗口，Esc 收起，Shift + 右键隐藏小条。
- 右键选择“截图导入持仓”，粘贴或选择带完整表头的截图。中文 OCR 在本机运行，英文 OCR 可辅助复核数字。请逐行核对证券代码、数量、成本与币种。港币持仓和负成本暂不支持同步。未勾选或未拍到的持仓保留。
- 分享预览可控制名称、金额与市值是否显示。快速复制默认遮挡这些字段，仍会显示涨跌幅和收益率。只想分享整体表现时，请选“只晒收益率”。
- 今日盈亏按当前持仓估算，未计入当日成交变动。可用资金需手动更新。行情可能延迟或使用缓存。

### 隐私与升级

程序会向行情服务查询证券代码或名称。截图导入页的“联网匹配代码”需确认后才会把待查名称发给东方财富。截图、数量和成本不随该查询发送。剪贴板内容可能被系统历史或云同步保留。

EXE 使用 `%APPDATA%/AStockFloater/settings.json`，源码使用 `config/settings.json`。两处均可能包含个人财务信息。源码用户升级前请先在仓库外备份配置，本版开始不再跟踪本机配置。首次运行会使用默认设置。

### 从源码构建

在带 Tcl/Tk 的 Windows x64 Python 3.13 环境中执行以下命令。截图识别需要 Windows 简体中文 OCR 组件，建议同时安装英文 OCR。

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m PyInstaller --noconfirm "A股盯盘小窗.spec"
```

## 下载

已发布的历史便携版在 [Releases](https://github.com/paowangstudio/A-Share-Floating-Quote/releases/latest) 页面：

| 文件 | 说明 |
| --- | --- |
| AStockFloater-Holdings-v*.exe | 双击即可使用，不需要安装 Python |

## 版本迭代

当前源码版本 **v1.5.1**。完整更新记录见 [CHANGELOG.md](CHANGELOG.md)。

| 版本 | 日期 | 主要更新 |
| --- | --- | --- |
| v1.5.1 | 2026-12-15 | 更新持仓版署名及仓库地址 |
| v1.5.0 | 2026-12-15 | 迷你持仓条、金额与百分比、隐私分享、截图识别与对比同步 |
| v1.4.5 | 2026-12-01 | 修复半透明及完全透明区域右键菜单和滚轮事件丢失 |
| v1.4.4 | 2026-12-01 | 页头采用 48 像素高度下限，放大拖动区并补齐连续色带 |
| v1.4.3 | 2026-12-01 | 顶部左侧新增专用 `⠿` 拖动手柄，完全透明时也容易抓取 |
| v1.4.2 | 2026-12-01 | 背景透明度严格按设置生效并支持完全透明；加高顶部拖动区 |
| v1.4.1 | 2026-12-01 | EXE 文件属性补全产品名称、文件说明、文件版本、产品版本、版权和原始文件名 |
| v1.4.0 | 2026-12-01 | 空白处右键快速添加持仓；持仓行右键直接编辑金额、买入价和分组；保存后立即重算与刷新 |
| v1.3.2 | 2026-12-01 | 手动刷新显示进度；刷新忙时自动排队并只补刷一次；取消重复定时回调；空列表显示设置提示 |
| v1.3.1 | 2026-12-01 | K线后台加载改用线程安全队列；关闭图表或退出时不再产生 Tk 跨线程异常 |
| v1.3.0 | 2026-12-01 | 自选/持仓/板块/指数支持右键上移下移（组内排序）；双击标题栏改为最大化/还原（不再退出程序）；拖动松手吸附屏幕边缘 |
| v1.2.0 | 2026-12-01 | 无边框（去掉黑色边框热区）、标题栏与列表同一块表面、页签/按钮随明暗自动取色；自适应采样 0.8 秒且窗口一动就测 |
| v1.1.9 | 2026-12-01 | 修复标题栏文字被顶部缩放边框切掉（抬头看不见）；标题栏/信息条/页签高度按字体行高计算，任何缩放下都不切字 |
| v1.1.8 | 2026-12-01 | 自适应半透明：标题栏/边框也变毛玻璃，文字永远清晰；修复背景层盖住文字导致「看不到字、抬头被挤没」 |
| v1.1.7 | 2026-12-01 | 双层窗口实现真半透明：背景透出桌面，文字始终 100% 不透明清晰 |
| v1.1.6 | 2026-12-01 | 透明度滑杆逐档平滑过渡（100%→20% 渐变）、文字按背景亮度自动翻转始终清晰 |
| v1.1.5 | 2026-11-30 | Windows 原生背景半透明、文字保持清晰、分组标题与涨跌颜色自动适配深色背景 |
| v1.1.4 | 2026-11-30 | 面板单例（不再叠弹窗）、移动分组可用、持仓可分组、启动与唤起不再抢前台焦点 |
| v1.1.3 | 2026-11-30 | 异常日志、配置备份恢复、开机启动、问号帮助、右键分组与K线、代码归一化修复 |
| v1.1.2 | 2026-11-30 | 指数独立分区、滚动与自适应缩放、透明度 0-100%、东方财富风格白灰列表 |
| v1.1.1 | 2026-11-30 | 10 只 ETF 自选、指数代码归一化修复、顶部时钟与市场状态 |
| v1.1.0-holdings | 2026-11-30 | 持仓总览、标签记忆、单实例唤醒、行情状态 |

## 功能

- 「自选」与「我的持仓」双标签页，自动记住上次打开的标签
- 持仓总览：总投入、总市值、累计盈亏和总收益率（红涨绿跌）
- 持仓按买入金额/买入价折算份额，再按实时价计算市值、盈亏和收益率
- Windows 原生托盘：显示/隐藏窗口、退出；第二次启动会唤醒已有窗口并置前
- 无边框置顶窗口，四边拖拽调整大小，边缘显示 Windows 标准拉伸光标
- 单窗口半透明背景、文字实心，支持透明度循环、中键拖动和多档缩放
- 显示名称、当前价和涨跌幅；名称和价格都可以单独隐藏
- 标的、板块、指数和持仓均可在设置里增删改，支持自定义分组
- 内置黄金、布伦特原油、纳指、上证指数，可以在设置里显示或关闭
- 顶部信息条显示实时日期时间，以及休市/集合竞价/交易中/午休/已收盘和下次开盘或休市时间
- 自选列表采用白灰交替色块和清晰分隔，风格接近东方财富网页版；红涨绿跌
- 内容溢出时滚动条常驻显示，鼠标滚轮可在列表任意位置上下滚动
- 默认字号已放大，并随缩放设置自适应；窗口拉大后内容区自动跟随
- 不透明度可设为 0-100%，右键菜单「透明度」里实时滑杆调节；0% 仍保留可点击的淡显窗口
- 标题栏显示行情最后更新时间、连接失败/缓存标识
- 支持直接添加上证指数、深证成指、创业板指、科创50、北证50等指数，并归入独立「指数」分区
- 点击价格弹出日K小窗，点击涨跌幅弹出分时小窗，小窗跟随主窗口移动
- 设置、缩放、透明度窗口贴近悬浮窗弹出，并根据内容自动调整大小
- 多屏切换、远程桌面或 Win11 缩放后窗口跑偏时，可用「回到屏幕内」拉回
- 标题栏「?」：打开操作指南，含版本号与仓库链接

### 快捷键与鼠标快捷操作

| 操作 | 功能 |
| --- | --- |
| `F1` | 打开使用说明 |
| `Ctrl+,` | 打开设置 |
| `Ctrl+R` | 立即刷新行情 |
| `Ctrl+Tab` | 切换“自选/我的持仓” |
| `Ctrl+H` | 隐藏到托盘 |
| 鼠标中键上下拖动 | 调节全部背景透明度，文字保持 100% 清晰 |
| 双击标题栏 | 退出程序 |
| 鼠标滚轮 | 上下滚动列表 |
- 右键列表行：打开日K/分时、东方财富网页版/股吧，设置/移动/删除分组，隐藏名称或价格
- 右键菜单「开机启动」「启动后隐藏到托盘」：开机自启及后台运行
- 右键菜单「查看异常日志」：查看写入 `%APPDATA%/AStockFloater/error.log` 的异常记录
- 配置自动备份（保留最近 5 份）与损坏恢复，异常不弹窗打扰

## 运行

```powershell
python app.py
```

也可以双击 `run.bat`。

## 使用

- 点击顶部「自选」/「我的持仓」切换标签，下次启动会保持上次选择
- 双击标题栏：退出程序
- 右键单击窗口：打开菜单
- 右键按住拖动：移动窗口
- 拖动窗口四边：调整宽高；鼠标移到边缘会显示 Windows 拉伸光标
- 点击名称：隐藏或显示名称
- 右键菜单「设置」：设置自选、持仓、板块、指数，以及名称隐藏、价格隐藏和刷新间隔
- 右键菜单「设置」：可以继续添加标的或持仓，空行不会保存
- 托盘图标：显示/隐藏窗口、退出；托盘隐藏后可从托盘恢复
- 右键菜单「透明度」：调节悬浮窗透明度
- 右键菜单「缩放」：等比例调节悬浮窗大小
- 右键菜单「回到屏幕内」：窗口跑到屏幕外时拉回当前可见屏幕
- 右键列表任意一行：打开日K/分时、东方财富网页版/股吧，或设置/移动/删除分组
- 标题栏「?」：查看操作指南、版本号与项目仓库

窗口启动、移动和退出时都会自动检查位置，避免保存到屏幕外导致下次打开看不到。

## 标的和板块写法

股票和 ETF 支持这些写法：

```
600519      sh600519      000001      sz000001
紫金矿业     铜陵有色
510300      sh510300      159915      sz159915
沪深300ETF华泰柏瑞          创业板ETF易方达
```

板块支持这些写法：

```
BK0475      0475      银行      贵金属
```

## 数据来源说明

当前版本使用免费的公开行情源获取股票、ETF、黄金、布伦特原油、纳指、上证指数和板块数据，只适合个人小频率盯盘。布伦特原油使用东方财富 `B00Y` 当月连续口径。

免费公开源可能出现限流、接口变化或短时不可用；如果以后失效，只需要替换 `stock_floater/market_data.py` 里的行情 provider。

- 个股和板块的涨跌幅使用行情源返回的最新涨跌幅：盘中显示实时涨跌幅，盘后和盘前显示最近一个交易日的收盘涨幅
- 板块行情会分页拉取东方财富行业和概念板块，支持 `BK0800` 这类不在第一页的板块代码
- 某一次免费接口短暂失败时，界面会保留上一轮有效行情，避免临时显示成 `--`
- 刷新时只有显示内容发生变化才重绘界面，减少悬浮窗闪烁；股票、板块和市场指标并行请求，避免互相拖慢
- 交易活跃时段按设置的刷新间隔刷新，最低 1 秒；非活跃时段自动降到至少 30 秒，减少无意义请求

## 项目结构

```
app.py                      启动入口
stock_floater/
  ui.py                     悬浮窗界面、菜单、设置窗口
  market_data.py            行情抓取（股票 / 板块 / 市场指标）
  chart_data.py             分时与日K数据
  chart_popup.py            点击价格或涨跌幅弹出的图表小窗
  quote_cache.py            行情缓存
  config.py                 设置读写、备份与恢复
  diagnostics.py            异常日志
  windowing.py              窗口位置、多屏与单实例唤醒
  tray.py                   Windows 原生托盘
docs/images/                 界面截图与架构图解
CHANGELOG.md                 版本迭代记录
```

## 免责声明

行情来自公开数据源，仅供个人盯盘参考，不构成任何投资建议。

---

## English

**A-share Floating Quote Window** is a small always-on-top desktop panel that keeps a few stocks, ETFs and sectors in view while you work somewhere else.

### Features

- Three configurable rows by default (stocks, ETFs or sectors); add more in Settings
- Name, price and change percentage per row, with name/price individually hideable
- Right-click to open the menu, hold the right button to drag the window
- Adjustable opacity, proportional scaling and refresh interval
- Built-in gold, Brent crude, Nasdaq and Shanghai Composite indicators (toggleable)
- Click a price to open a daily K-line popup, click a change percentage for an intraday chart
- "Back on screen" command brings the window back when display layouts change

### Run

```powershell
python app.py
```

or double-click `run.bat`.

### Changelog

Current version **v1.1.3**. See [CHANGELOG.md](CHANGELOG.md) for the full release history. Highlights: crash logging, config backup/recovery, start-on-boot, built-in help, right-click grouping and chart links, and ETF code normalization fixes.

### Data source

Quotes come from free public endpoints (East Money / Sina style), so the tool suits light personal use. Brent crude uses East Money `B00Y` front-month continuous. If an endpoint changes, only the provider inside `stock_floater/market_data.py` needs replacing. During quiet market hours the refresh interval automatically relaxes to at least 30 seconds.

This project is for personal monitoring only and is not investment advice.
