"""Qt stylesheet built from the app palette (theme.palette) — taken over from
ErysReview so both apps share one set of colour tokens — light and dark alike. Look target:
mockup v3 (rounded controls, segmented tool groups, captioned toolbar groups)."""

from __future__ import annotations


def _mix(a: str, b: str, t: float) -> str:
    """Blend hex colour a toward b by t (0..1)."""
    pa = [int(a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    pb = [int(b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(pa, pb))


CURRENT: dict = {}   # tokens of the look applied last – for colours set in code


def T() -> dict:
    from ..theme import palette
    return CURRENT or tokens(palette("light"))


def tokens(P: dict) -> dict:
    """Palette plus the few derived shades the mockup uses."""
    return {**P,
            "accent_soft": _mix(P["panel_bg"], P["accent_primary"], 0.10),
            "hover": _mix(P["panel_bg"], P["fg"], 0.05),
            "line": P["sash"]}


def build_palette(P: dict):
    """A full QPalette from the app palette. Without it, everything the
    stylesheet does not colour itself (combobox popups, menus, message boxes,
    input dialogs, tooltips) follows the *system* appearance — a black filter
    list in the light theme when macOS is set to dark."""
    from PySide6.QtGui import QColor, QPalette
    T = tokens(P)
    pal = QPalette()
    roles = {
        QPalette.Window: T["bg"], QPalette.WindowText: T["fg"],
        QPalette.Base: T["panel_bg"], QPalette.AlternateBase: T["tree_alt_bg"],
        QPalette.Text: T["fg"], QPalette.PlaceholderText: T["fg_muted"],
        QPalette.Button: T["panel_bg"], QPalette.ButtonText: T["fg"],
        QPalette.Highlight: T["accent_primary"], QPalette.HighlightedText: T["fg_on_accent"],
        QPalette.ToolTipBase: T["tooltip_bg"], QPalette.ToolTipText: T["tooltip_fg"],
        QPalette.Link: T["accent_primary"], QPalette.BrightText: T["fg_inverse"],
        QPalette.Light: T["panel_bg"], QPalette.Midlight: T["border"],
        QPalette.Mid: T["sash"], QPalette.Dark: T["sash"], QPalette.Shadow: "#000000",
    }
    for role, col in roles.items():
        pal.setColor(role, QColor(col))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(T["fg_muted"]))
    return pal


def arrow_images(P: dict) -> dict[str, str]:
    """Small up/down triangles in the theme's text colour, as PNG files for the
    stylesheet (Qt draws spin-box arrows from images; the CSS border-triangle
    trick renders as bars). Needs a QGuiApplication; returns {} without one."""
    from pathlib import Path
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPolygonF
    if QGuiApplication.instance() is None:
        return {}
    from ..paths import app_support_dir
    out_dir = app_support_dir() / "qt-style"
    out_dir.mkdir(parents=True, exist_ok=True)
    col = tokens(P)["fg_secondary"]
    paths = {}
    for name, pts in (("up", [(1, 7), (5, 2), (9, 7)]), ("down", [(1, 3), (5, 8), (9, 3)])):
        img = QImage(20, 20, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
        p.scale(2, 2); p.setPen(Qt.NoPen); p.setBrush(QColor(col))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts])); p.end()
        path = out_dir / f"arrow-{name}-{col.lstrip('#')}@2x.png"
        img.save(str(path))
        paths[name] = Path(path).as_posix()
    return paths


def build_qss(P: dict) -> str:
    T = tokens(P)
    A = arrow_images(P)
    up = f'image: url("{A["up"]}"); width: 10px; height: 10px;' if A else "image: none;"
    down = f'image: url("{A["down"]}"); width: 10px; height: 10px;' if A else "image: none;"
    return f"""
QMainWindow, QDialog {{ background: {T['bg']}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: {T['bg']}; }}
QWidget {{ color: {T['fg']}; }}
QToolTip {{ background: {T['tooltip_bg']}; color: {T['tooltip_fg']}; border: none; padding: 6px 10px; }}

#toolbar, #toolbarRow2 {{ background: {T['toolbar_bg']}; border-bottom: 1px solid {T['border']}; }}
#toolbarRow2 {{ background: {T['sidebar_bg']}; }}
QLabel#draftNote {{ color: {T['accent_warn']}; font-weight: 600; }}
QLabel#caption {{ color: {T['fg_muted']}; font-size: 10px; }}
QLabel#banner {{ color: {T['accent_warn']}; font-style: italic; }}
QLabel#staleBar {{ background: {T['accent_soft']}; color: {T['fg']}; border-radius: 8px; padding: 7px 12px; margin-bottom: 6px; }}

QPushButton#study {{
    border: none; border-radius: 8px; background: transparent; min-height: 36px;
    text-align: left; padding: 0 8px; font-weight: 600; font-size: 14px;
}}
QPushButton#study:hover {{ background: {T['hover']}; }}
#study QLabel {{ background: transparent; }}

#segment, #track {{ border: none; border-radius: 8px; background: {T['sidebar_bg']}; }}
#segment QPushButton, #track QPushButton {{
    border: 1px solid transparent; border-radius: 6px;
    background: transparent; color: {T['fg_secondary']}; padding: 0 10px; min-height: 30px; margin: 2px;
}}
#track QPushButton {{ min-width: 30px; max-width: 30px; padding: 0; margin: 0; }}
#segment QPushButton:hover, #track QPushButton:hover {{ background: {T['hover']}; }}
#segment QPushButton:checked, #track QPushButton:checked {{ background: {T['panel_bg']}; color: {T['fg']};
    border: 1px solid {T['border']}; font-weight: 600; }}

QPushButton {{
    border: 1px solid {T['border']}; border-radius: 8px; background: {T['panel_bg']};
    color: {T['fg']}; padding: 0 10px; min-height: 30px;
}}
QPushButton:hover {{ background: {T['hover']}; }}
QPushButton:disabled {{ color: {T['fg_muted']}; }}
QPushButton[class~="tool"] {{ min-height: 40px; }}
QPushButton[class~="tool"]:checked {{ border: 2px solid {T['accent_primary']}; background: {T['accent_soft']};
    color: {T['accent_primary']}; font-weight: 700; }}
QPushButton[class~="icon"] {{ min-width: 40px; max-width: 40px; padding: 0; font-size: 16px; }}
QPushButton[class~="primary"] {{ border: none; background: {T['accent_primary']};
    color: {T['fg_on_accent']}; font-weight: 600; }}
QPushButton[class~="primary"]:disabled {{ background: {T['sidebar_alt_bg']}; color: {T['fg_muted']}; }}
QPushButton#cellposeBtn[cpstate="stale"] {{ border: 2px solid {T['accent_warn']};
    background: {_mix(T['panel_bg'], T['accent_warn'], 0.12)}; }}
QPushButton#cellposeBtn[cpstate="unsegmented"] {{ border: none; background: {T['accent_primary']};
    color: {T['fg_on_accent']}; font-weight: 600; }}
QLabel#staleBox {{ color: {T['accent_warn']}; background: {_mix(T['panel_bg'], T['accent_warn'], 0.12)};
    border-radius: 8px; padding: 8px 10px; }}
QPushButton#rerunBtn {{ border: 1px solid {T['accent_warn']}; color: {T['accent_warn']};
    background: {_mix(T['panel_bg'], T['accent_warn'], 0.10)}; font-size: 12px; min-height: 28px; }}
QPushButton#keyCapture {{ font-family: Menlo, monospace; }}
QPushButton#keyCapture[capturing="true"] {{ border: 2px solid {T['accent_primary']};
    background: {T['accent_soft']}; color: {T['accent_primary']}; }}
QLabel#cpDot {{ background: {T['accent_warn']}; border: 2px solid {T['panel_bg']}; border-radius: 6px; }}
QPushButton[class~="confirm"] {{ border: 1px solid {T['state_finished']}; color: {T['state_finished']};
    font-weight: 600; }}
QPushButton[class~="ghost"], QToolButton[class~="ghost"] {{ border: none; background: transparent;
    border-radius: 6px; min-height: 30px; min-width: 30px; padding: 0; }}
QPushButton[class~="ghost"]:hover, QToolButton[class~="ghost"]:hover {{ background: {T['hover']}; }}
QToolButton[class~="ghost"]::menu-indicator {{ image: none; }}
QPushButton[class~="chip"] {{ border-radius: 16px; min-height: 32px; padding: 0 10px; }}
QPushButton[class~="chip"]:checked {{ border: 2px solid {T['fg']}; font-weight: 600; }}

QComboBox {{
    border: 1px solid {T['line']}; border-radius: 6px; padding: 0 8px;
    min-height: 32px; background: {T['panel_bg']}; color: {T['fg']};
}}
QPushButton#filterButton {{
    border: 1px solid {T['border']}; border-radius: 8px; padding: 0 8px; min-height: 32px;
    background: {T['panel_bg']}; color: {T['fg']}; font-weight: normal; text-align: left;
}}
QPushButton#filterButton[active="true"] {{ border-color: {T['accent_primary']}; color: {T['accent_primary']}; }}
QPushButton#nextOpen {{
    border: 1px solid {T['border']}; border-radius: 8px; padding: 0 8px; min-height: 30px;
    background: {T['panel_bg']}; color: {T['fg']}; font-weight: 600; text-align: left;
}}
QPushButton#nextOpen:hover {{ background: {T['hover']}; }}
QToolButton#sideHide {{ border: none; border-radius: 6px; padding: 4px; min-width: 20px; min-height: 20px; }}
QToolButton#sideHide:hover {{ background: {T['sidebar_alt_bg']}; }}
QToolBar#sideStrip {{ background: {T['sidebar_bg']}; border: none; border-right: 1px solid {T['border']}; spacing: 8px; padding: 6px 2px; }}
QFrame#toast {{ background: {T['accent_soft']}; border-radius: 8px; margin-bottom: 8px; }}
QLabel#toastText {{ color: {T['fg']}; }}
QFrame#stationCard {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 14px; }}
QFrame#stationHead {{ border-bottom: 1px solid {T['border']}; background: transparent; }}
QFrame#stationFoot {{ border-top: 1px solid {T['border']}; background: transparent; }}
QLabel#stationTitle {{ font-size: 15px; font-weight: 600; }}
QScrollArea#stationLeft, QWidget#stationLeftBody {{ background: {T['panel_bg']}; border: none; }}
QScrollArea#stationLeft {{ border-right: 1px solid {T['border']}; border-bottom-left-radius: 14px; }}
QFrame#stationRight {{ background: {T['canvas_bg']}; border: none; }}
QLabel#sectionLabel {{ color: {T['fg_muted']}; font-size: 11px; font-weight: 600; letter-spacing: 0.5px; padding-top: 14px; padding-bottom: 2px; }}
QLabel[class~="muted"] {{ color: {T['fg_secondary']}; }}
QFrame#modelRow {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 9px; }}
QFrame#modelRow[off="true"] QLabel#modelName {{ color: {T['fg_muted']}; }}
QLabel#modelRank {{ color: {T['fg_muted']}; min-width: 10px; }}
QLabel#modelFound {{ color: {T['fg_secondary']}; font-size: 12px; }}
QPushButton[class~="addModel"] {{ border: 1px dashed {T['border']}; background: transparent; color: {T['fg_secondary']}; border-radius: 9px; padding: 6px 10px; text-align: left; }}
QPushButton[class~="addModel"]:hover {{ border-color: {T['accent_primary']}; color: {T['accent_primary']}; }}
QFrame#roundsBox {{ border: 1px solid {T['border']}; border-radius: 10px; background: {T['panel_bg']}; }}
QLabel#roundCount {{ font-size: 15px; font-weight: 600; color: {T['fg']}; }}
QLabel#previewImage {{ background: {T['panel_bg']}; border-radius: 10px; color: {T['fg_muted']}; }}
QLabel#emptyState {{ background: {T['panel_bg']}; border-radius: 10px; color: {T['fg_secondary']}; padding: 24px; }}
QLabel#statTile {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 9px; padding: 8px 10px; color: {T['fg_secondary']}; }}
QPushButton[class~="navLink"] {{ border: none; background: transparent; color: {T['fg_secondary']}; padding: 3px 9px; border-radius: 6px; min-height: 0; }}
QPushButton[class~="navLink"]:hover {{ background: {T['accent_soft']}; color: {T['accent_primary']}; }}
QPushButton[class~="linkBtn"] {{ border: none; background: transparent; color: {T['accent_primary']}; padding: 2px 0; min-height: 0; }}
QToolButton[class~="closeBtn"] {{ border: none; background: transparent; color: {T['fg_secondary']}; font-size: 15px; min-width: 28px; min-height: 28px; border-radius: 7px; }}
QToolButton[class~="closeBtn"]:hover {{ background: {T['hover']}; }}
QToolButton[class~="segBtn"] {{ border: 1px solid {T['border']}; background: {T['sidebar_alt_bg']}; color: {T['fg_secondary']}; padding: 3px 12px; }}
QToolButton[class~="segBtn"]:checked {{ background: {T['panel_bg']}; color: {T['fg']}; font-weight: 600; }}
QPushButton[class~="chip"][class~="needChip"] {{ border: 1px solid {T['accent_warn']}; color: {T['accent_warn']}; }}
QWidget#stationLeftBody QPushButton[class~="chip"] {{ min-height: 24px; border-radius: 12px; padding: 0 10px; font-size: 12px; }}
QWidget#stationLeftBody QPushButton[class~="chip"]:checked {{ border: 1px solid {T['accent_primary']}; background: {T['accent_soft']}; color: {T['accent_primary']}; font-weight: 400; }}
QFrame#settingsPop {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 12px; }}
QToolButton#settingsTile {{ background: {T['bg']}; border: 1px solid {T['border']}; border-radius: 10px; }}
QToolButton#settingsTile:hover {{ border-color: {T['accent_primary']}; background: {T['accent_soft']}; }}
QToolButton#settingsTile:focus {{ border: 2px solid {T['accent_primary']}; }}
QLabel#tileTitle {{ font-size: 14px; font-weight: 600; }}
QLabel#tileSub {{ font-size: 11px; color: {T['fg_muted']}; }}
QToolButton#paneBtn {{ border: none; border-radius: 6px; padding: 4px; }}
QToolButton#paneBtn:hover {{ background: {T['hover']}; }}
QToolButton#paneBtn:checked {{ background: transparent; }}
QSplitter#panes::handle {{ background: {T['border']}; }}
QFrame#commentCard {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 12px; }}
QFrame#commentTile {{ background: {T['bg']}; border: 1px solid {T['border']}; border-radius: 10px; }}
QFrame#commentTile[own="true"] {{ background: {T['accent_soft']}; border-color: {T['accent_soft']}; }}
QLabel#tileMeta {{ font-size: 11px; color: {T['fg_secondary']}; }}
QToolButton#cardTool {{ border: none; border-radius: 5px; padding: 2px; }}
QToolButton#cardTool:hover {{ background: {T['hover']}; }}
QToolButton#cardTool::menu-indicator {{ image: none; width: 0; }}
QPlainTextEdit#commentEditor:focus {{ border: 2px solid {T['accent_primary']}; }}
QLabel#sideLabel {{ font-size: 12px; font-weight: 600; color: {T['fg_secondary']}; padding: 2px 6px 4px; }}
QTreeWidget#folderTree {{ background: transparent; border: none; font-size: 12px; }}
QTreeWidget#folderTree::item {{ padding: 3px 2px; border-radius: 6px; }}
QTreeWidget#folderTree::item:selected {{ background: {T['accent_soft']}; color: {T['accent_primary']}; }}
QToolButton[class~="sideBtn"] {{ border: none; border-radius: 5px; min-width: 24px; min-height: 22px; font-size: 15px; color: {T['fg_secondary']}; }}
QToolButton[class~="sideBtn"]:hover {{ background: {T['hover']}; }}
QLabel#h2 {{ font-size: 17px; font-weight: 600; }}
QLabel#h3 {{ font-size: 14px; font-weight: 600; }}
QPushButton#namePart {{ background: transparent; border: none; border-radius: 7px; border-bottom-left-radius: 0; border-bottom-right-radius: 0; }}
QPushButton#namePart:hover {{ background: {T['hover']}; }}
QPushButton#namePart:focus {{ background: {T['accent_soft']}; }}
QLabel#namePartText, QLabel#nameExt {{ font-family: Menlo, monospace; font-size: 18px; }}
QLabel#nameExt {{ color: {T['fg_muted']}; padding-top: 6px; }}
QLabel#namePartRole, QLabel#sepLabel {{ font-size: 11px; }}
QPushButton#sepBox {{ font-family: Menlo, monospace; font-size: 16px; font-weight: 600; min-width: 26px; max-width: 26px; min-height: 32px; max-height: 32px; padding: 0;
  border-radius: 7px; border: 1.5px dashed {T['border']}; background: transparent; color: {T['fg_muted']}; }}
QPushButton#sepBox:checked {{ border: 1.5px solid {T['accent_primary']}; background: {T['accent_soft']}; color: {T['accent_primary']}; }}
QPushButton#sepBox:focus {{ outline: none; border-width: 2px; }}
QLabel#sepLabel {{ color: {T['fg_muted']}; }}
QLabel#sepLabel[on="true"] {{ color: {T['accent_primary']}; }}
QFrame[class~="divider"] {{ color: {T['border']}; background: {T['border']}; max-height: 1px; border: none; }}
QLabel#tokenText {{ font-family: Menlo, monospace; font-size: 12px; }}
QWidget#stationLeftBody QComboBox {{ min-width: 0; }}
QListWidget#rankList {{ border: none; background: transparent; }}
QListWidget#rankList::item {{ border: 1px solid {T['border']}; border-radius: 9px; padding: 6px 8px; margin: 2px 0; background: {T['panel_bg']}; }}
QLabel[class~="warnText"] {{ color: {T['accent_warn']}; }}
QLabel#rankDot {{ background: {T['sidebar_alt_bg']}; color: {T['fg_secondary']}; border-radius: 9px; font-size: 11px; }}
QToolButton[class~="zoomBtn"] {{ min-width: 26px; min-height: 26px; border: 1px solid {T['border']}; border-radius: 7px;
    background: {T['panel_bg']}; color: {T['fg_secondary']}; }}
QFrame#kneeBox {{ background: {_mix(T['panel_bg'], T['accent_warn'], 0.10)}; border-radius: 8px; }}
QPushButton#toastBack {{ border: none; background: transparent; color: {T['accent_primary']}; font-weight: 600; padding: 2px 8px; }}
QComboBox QAbstractItemView {{
    background: {T['panel_bg']}; color: {T['fg']}; border: 1px solid {T['border']};
    selection-background-color: {T['accent_primary']}; selection-color: {T['fg_on_accent']};
    outline: 0;
}}
QMenu {{ background: {T['panel_bg']}; color: {T['fg']}; border: 1px solid {T['border']}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {T['accent_primary']}; color: {T['fg_on_accent']}; }}
QMenu::item:disabled {{ color: {T['fg_muted']}; }}
QMessageBox, QInputDialog, QProgressDialog {{ background: {T['bg']}; }}
QCheckBox, QRadioButton {{ color: {T['fg']}; spacing: 8px; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 8px;
    border: 1px solid {T['fg_muted']}; background: {T['panel_bg']}; }}
QRadioButton::indicator:checked {{ border: 5px solid {T['accent_primary']}; width: 6px; height: 6px;
    background: {T['fg_on_accent']}; }}
QRadioButton::indicator:disabled {{ border-color: {T['border']}; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: {_mix(T['bg'], T['fg'], 0.28)}; border-radius: 4px; min-height: 28px; min-width: 28px; }}
QScrollBar::handle:hover {{ background: {_mix(T['bg'], T['fg'], 0.45)}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; background: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QHeaderView::section {{ background: {T['sidebar_bg']}; color: {T['fg_secondary']}; border: none;
    border-bottom: 1px solid {T['border']}; padding: 4px 6px; }}
QTreeWidget, QTreeView, QListView, QTableView {{ alternate-background-color: {T['tree_alt_bg']}; }}
QSpinBox, QDoubleSpinBox {{
    border: 1px solid {T['line']}; border-radius: 6px; padding: 3px 22px 3px 8px; min-height: 26px;
    background: {T['panel_bg']}; color: {T['fg']};
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border; subcontrol-position: top right;
    width: 20px; height: 15px; border: none; background: transparent; margin: 2px 2px 0 0; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border; subcontrol-position: bottom right;
    width: 20px; height: 15px; border: none; background: transparent; margin: 0 2px 2px 0; }}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{ background: {T['hover']}; border-radius: 4px; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ {up} }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ {down} }}
QLineEdit, QPlainTextEdit {{
    border: 1px solid {T['line']}; border-radius: 6px; padding: 4px 8px;
    background: {T['panel_bg']}; color: {T['fg']};
}}

#appBody, #sidebar {{ background: {T['sidebar_bg']}; }}
#surface {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 12px; }}
#surface QScrollArea, #surface QScrollArea > QWidget > QWidget {{ background: transparent; }}
#surface QGraphicsView {{ border: none; }}
#cardHead {{ background: transparent; border-bottom: 1px solid {T['border']}; }}
QLabel#crumb {{ font-weight: 600; }}
#paneHead {{ background: transparent; border-bottom: 1px solid {T['border']}; }}
#paneFoot {{ background: transparent; border-top: 1px solid {T['border']}; }}
#paneHead QProgressBar {{ border: none; border-radius: 3px; background: {T['line']}; }}
#paneHead QProgressBar::chunk {{ border-radius: 3px; background: {T['state_finished']}; }}
#sidebarFilter {{ background: {T['sidebar_bg']}; border-bottom: 1px solid {T['border']}; }}
#sidebarDetails {{ background: {T['panel_bg']}; border-top: 1px solid {T['border']}; }}
QTreeWidget {{ background: {T['sidebar_bg']}; border: none; outline: 0; padding: 4px; }}
QTreeWidget::item {{ padding: 4px 4px; border-radius: 6px; }}
QTreeWidget::item:selected {{ background: {T['sidebar_alt_bg']}; color: {T['fg']}; }}
QTreeWidget::item:hover:!selected {{ background: {T['sidebar_alt_bg']}; }}
QTreeWidget::branch:selected {{ background: {T['sidebar_bg']}; }}
QSplitter::handle {{ background: transparent; width: 8px; }}

QStatusBar {{ background: {T['status_bg']}; border-top: 1px solid {T['border']}; }}
QStatusBar QLabel {{ color: {T['fg_secondary']}; padding: 0 6px; }}
QPushButton#searchBtn {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 7px;
    color: {T['fg_muted']}; padding: 4px 14px; min-width: 260px; text-align: left; }}
QPushButton#searchBtn:hover {{ border-color: {T['fg_muted']}; }}
QDialog#palette {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 12px; }}
QLineEdit#paletteField {{ background: transparent; border: none; border-bottom: 1px solid {T['border']};
    border-radius: 0; padding: 14px 16px; font-size: 15px; color: {T['fg']}; }}
QListWidget#paletteList {{ background: transparent; border: none; padding: 6px; outline: none; }}
QListWidget#paletteList::item {{ border-radius: 6px; padding: 0; }}
QLabel#paletteHead {{ color: {T['fg_muted']}; font-size: 10px; font-weight: 600; padding: 8px 10px 3px 10px; }}
QListWidget#paletteList::item:selected {{ background: {T['accent_soft']}; }}
QLabel#kbd {{ color: {T['fg_secondary']}; background: {T['hover']}; border: 1px solid {T['border']};
    border-radius: 4px; padding: 0 6px; font-size: 11px; }}
QToolBar#topBar {{ background: {T['status_bg']}; border: none; border-bottom: 1px solid {T['border']}; padding: 6px 10px; spacing: 8px; }}
ads--CDockContainerWidget, ads--CDockAreaWidget, ads--CFloatingDockContainer {{ background: {T['bg']}; }}
QMainWindow, QTabWidget#centerTabs {{ background: {T['sidebar_bg']}; }}
QDockWidget {{ color: {T['fg_secondary']}; font-size: 12px; font-weight: 600; }}
QDockWidget::title {{ background: {T['status_bg']}; padding: 7px 10px; border-bottom: 1px solid {T['border']}; }}
ads--CDockWidget {{ background: {T['panel_bg']}; }}
ads--CDockAreaTitleBar {{ background: {T['status_bg']}; border: none; border-bottom: 1px solid {T['border']}; min-height: 30px; }}
ads--CDockWidgetTab {{ background: transparent; border: none; padding: 0 12px; }}
ads--CDockWidgetTab QLabel {{ color: {T['fg_secondary']}; font-size: 12px; background: transparent; }}
ads--CDockWidgetTab[activeTab="true"] {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-bottom: none;
    border-top-left-radius: 7px; border-top-right-radius: 7px; margin-top: 3px; }}
ads--CDockWidgetTab[activeTab="true"] QLabel {{ color: {T['fg']}; font-weight: 600; }}
ads--CDockWidgetTab:hover QLabel {{ color: {T['fg']}; }}
ads--CDockSplitter::handle {{ background: {T['border']}; width: 1px; height: 1px; }}
ads--CTitleBarButton {{ background: transparent; border: none; padding: 3px; border-radius: 5px; }}
ads--CTitleBarButton:hover {{ background: {T['hover']}; }}

#card {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 12px; }}
#card QLabel#cardTitle {{ font-size: 18px; font-weight: 600; }}
#sep {{ background: {T['border']}; max-height: 1px; }}
QProgressBar {{ border: none; background: {T['sidebar_alt_bg']}; border-radius: 4px; max-height: 8px; }}
QProgressBar::chunk {{ background: {T['state_finished']}; border-radius: 4px; }}

#settingsNav {{ background: {T['sidebar_bg']}; border-right: 1px solid {T['border']}; }}
QFrame#labelTrack {{ background: {T['sidebar_alt_bg']}; border-radius: 7px; }}
QPushButton#labelSegment {{ border: none; border-radius: 5px; min-height: 24px; padding: 0 8px;
    background: transparent; color: {T['fg_secondary']}; }}
QPushButton#labelSegment:hover {{ background: {T['hover']}; }}
QPushButton#labelSegment:checked {{ background: {T['panel_bg']}; color: {T['fg']}; font-weight: 600;
    border: 1px solid {T['border']}; }}
QPushButton#labelSegment[proposed="true"] {{ border: 1px dashed {T['accent_primary']}; color: {T['fg']}; }}
QFrame#labelsBox {{ border-top: 1px solid {T['border']}; }}
#settingsBar {{ background: {T['sidebar_bg']}; border-bottom: 1px solid {T['border']}; }}
QToolButton#paneButton {{ border: none; border-radius: 6px; padding: 4px 12px; color: {T['fg_secondary']}; }}
QToolButton#paneButton:hover {{ background: {T['hover']}; }}
QToolButton#paneButton:checked {{ background: {T['sidebar_alt_bg']}; color: {T['fg']}; }}
QPushButton#navItem {{ border: none; text-align: left; padding: 0 10px; min-height: 34px;
    background: transparent; border-radius: 8px; }}
QPushButton#navItem:hover {{ background: {T['sidebar_alt_bg']}; }}
QPushButton#navItem:checked {{ background: {T['sidebar_alt_bg']}; color: {T['fg']}; font-weight: 600; }}
QPushButton#studySwitch {{ border: 1px solid {T['border']}; border-radius: 8px; min-height: 36px;
    text-align: left; padding: 0 12px; font-weight: 600; margin: 6px 0 4px 0; }}
QLabel#badgeStudy {{ color: {T['accent_primary']}; background: {T['accent_soft']}; border-radius: 9px;
    padding: 2px 8px; font-size: 11px; margin: 0 0 8px 0; }}
QLabel#badgeLocal {{ color: {T['fg_secondary']}; background: {T['sidebar_alt_bg']}; border-radius: 9px;
    padding: 2px 8px; font-size: 11px; margin: 4px 0 8px 0; }}
QFrame#settingsCard {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 12px; }}
QLabel#chip {{ color: {T['fg_secondary']}; background: {T['hover']}; border-radius: 6px; padding: 2px 8px; font-size: 11px; }}
QFrame#folderRow {{ border: none; border-top: 1px solid {T['border']}; background: transparent; }}
QLabel#runBig {{ color: {T['fg']}; font-size: 24px; font-weight: 700; background: transparent; }}
QProgressBar#runBar {{ background: {T['hover']}; border: none; border-radius: 5px; }}
QProgressBar#runBar::chunk {{ background: {T['accent_primary']}; border-radius: 5px; }}
QProgressBar#modelBar {{ background: {T['hover']}; border: none; border-radius: 4px; }}
QProgressBar#modelBar::chunk {{ background: {T['accent_primary']}; border-radius: 4px; }}
QProgressBar#modelBar[kind="pale"]::chunk {{ background: {T['state_finished']}; }}
QProgressBar#modelBar[kind="false"]::chunk {{ background: {T['fg_muted']}; }}
QListWidget#runList {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 12px; padding: 4px; }}
QListWidget#runList::item {{ padding: 7px 8px; border-bottom: 1px solid {T['border']}; }}
QFrame#settingsTile {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 14px; }}
QFrame#settingsTile:hover {{ border: 1px solid {T['accent_primary']}; }}
QLabel#tileTitle {{ color: {T['fg']}; font-size: 16px; font-weight: 600; background: transparent; }}
QLabel#tileSub {{ color: {T['fg_secondary']}; font-size: 12px; background: transparent; }}
QLabel#settingsSummary {{ color: {T['fg']}; background: {T['accent_soft']}; border-radius: 8px; padding: 9px 12px; }}
QLabel#sampleImage {{ background: {T['hover']}; border: 1px solid {T['border']}; border-radius: 10px; color: {T['fg_muted']}; }}
QPushButton#objectiveHead {{ border: none; background: transparent; color: {T['accent_primary']};
    font-size: 19px; font-weight: 700; text-align: left; padding: 0; min-height: 0; }}
QPushButton#objectiveHead:hover {{ text-decoration: underline; }}
QPushButton#linkButton {{ border: none; background: transparent; color: {T['accent_primary']}; padding: 0 4px; }}
QPushButton#linkButton:hover {{ text-decoration: underline; }}
QFrame#settingsFooter {{ background: {T['panel_bg']}; border-top: 1px solid {T['border']}; }}
QLabel#checkLine {{ color: {T['state_finished']}; background: {_mix(T['panel_bg'], T['state_finished'], 0.10)};
    border-radius: 8px; padding: 8px 10px; }}
QLabel#checkLine[bad="true"] {{ color: {T['accent_warn']}; background: {_mix(T['panel_bg'], T['accent_warn'], 0.10)}; }}
QFrame#openingOverlay {{ background: {T['bg']}; }}
QFrame#studyCard {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 14px; }}
QFrame#studyCard[selected="true"] {{ border: 2px solid {T['accent_primary']}; }}
QLabel#lastOpened {{ color: {T['accent_primary']}; font-size: 11px; }}
QLabel#dropHint {{ color: {T['accent_primary']}; background: {T['accent_soft']}; border: 2px dashed {T['accent_primary']}; border-radius: 10px; font-weight: 600; }}
QFrame#choiceCard {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 10px; }}
QFrame#choiceCard[on="true"] {{ border: 2px solid {T['accent_primary']}; background: {T['accent_soft']}; }}
QFrame#choiceCard QLabel, QFrame#choiceCard QRadioButton {{ background: transparent; }}
QFrame#probeBox {{ background: {T['sidebar_bg']}; border-radius: 10px; }}
QLabel#probeThumb {{ background: {T['sidebar_alt_bg']}; border-radius: 8px; }}
QLabel#detCells {{ color: {T['accent_error']}; font-size: 15px; font-weight: 700; }}
QLabel#detCells[reached="true"] {{ color: {T['state_finished']}; }}
QSplitter#paneSplit::handle {{ background: transparent; width: 16px; }}
QFrame#metricCard {{ background: {T['sidebar_bg']}; border-radius: 8px; }}
QFrame#metricCard QLabel {{ background: transparent; }}
/* review mode: tool rail, round steps, decision pill, nucleus card (mockup 2026-12-07) */
QFrame#rail {{ background: {T['sidebar_bg']}; border: none; border-right: 1px solid {T['border']};
    border-top-left-radius: 12px; border-bottom-left-radius: 12px; }}
QToolButton[class~="rail"] {{ border: none; border-radius: 10px; background: transparent; color: {T['fg_secondary']};
    min-width: 66px; max-width: 66px; min-height: 50px; font-size: 11px; padding: 3px 0; }}
QToolButton[class~="rail"]:hover {{ background: {T['hover']}; }}
QToolButton[class~="rail"]:checked {{ background: {T['accent_primary']}; color: {T['fg_on_accent']}; font-weight: 600; }}
QToolButton[class~="rail"]:disabled {{ color: {T['fg_muted']}; }}
QToolButton#railApprove {{ background: {_mix(T['panel_bg'], T['accent_positive'], 0.14)}; color: {T['accent_positive']}; font-weight: 600; }}
QToolButton#railReject {{ background: {_mix(T['panel_bg'], T['accent_error'], 0.12)}; color: {T['accent_error']}; font-weight: 600; }}
QToolButton#railContrast:checked {{ background: {T['accent_soft']}; color: {T['accent_primary']}; }}
QPushButton[class~="step"] {{ border: 1px solid {T['border']}; border-radius: 16px; min-height: 30px;
    padding: 0 12px; background: transparent; color: {T['fg_secondary']}; font-weight: 600; }}
QPushButton[class~="step"]:checked {{ border: 1px solid {T['accent_primary']}; background: {T['accent_soft']}; color: {T['fg']}; }}
QFrame#decisionPill {{ background: {T['panel_bg']}; border: 1px solid {T['line']}; border-radius: 12px; }}
QPushButton#pillYes, QPushButton#pillNo, QPushButton#pillUnsure {{ min-width: 44px; max-width: 44px; min-height: 40px;
    border-radius: 9px; font-size: 17px; font-weight: 700; padding: 0; }}
QPushButton#pillYes {{ border: none; background: {T['accent_positive']}; color: {T['fg_on_accent']}; }}
QPushButton#pillNo {{ border: none; background: {T['accent_error']}; color: {T['fg_on_accent']}; }}
QPushButton#pillUnsure {{ background: transparent; color: {T['fg_secondary']}; }}
QLabel#reviewTitle {{ font-size: 17px; font-weight: 700; }}
QLabel#zoom {{ background: {T['canvas_bg']}; border-radius: 8px; }}
QPushButton[class~="big"] {{ min-height: 46px; border-radius: 12px; font-size: 14px; font-weight: 600; }}
QLabel#paneLabel {{ background: {T['tooltip_bg']}; color: {T['tooltip_fg']}; border-radius: 7px; padding: 4px 9px;
    font-size: 11px; font-weight: 600; }}
QLabel#tileValue {{ font-size: 22px; font-weight: 700; background: transparent; }}
#notebox {{ background: {T['panel_bg']}; border: 1px solid {T['border']}; border-radius: 12px; }}
"""


def system_scheme() -> str:
    """'light' or 'dark': what the operating system shows right now."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance()
    if app is None:
        return "light"
    hints = app.styleHints()
    # While we force a scheme (below), colorScheme() reports ours, not the
    # system's — so lift the override for the question.
    forced = hints.colorScheme()
    if hasattr(hints, "unsetColorScheme"):
        hints.unsetColorScheme()
    scheme = hints.colorScheme()
    if hasattr(hints, "setColorScheme") and forced != scheme and forced != Qt.ColorScheme.Unknown:
        hints.setColorScheme(forced)
    return "dark" if scheme == Qt.ColorScheme.Dark else "light"


def apply_look(app, theme: str = "system") -> str:
    """Palette and stylesheet for the whole application; 'system' follows the
    OS appearance. Returns the resolved scheme ('light' / 'dark')."""
    from ..theme import THEME_SYSTEM, palette, resolve_theme, set_system_scheme
    if theme == THEME_SYSTEM:
        set_system_scheme(system_scheme())
    P = palette(theme)
    global CURRENT
    CURRENT = tokens(P)
    app.setPalette(build_palette(P))
    app.setStyleSheet(build_qss(P))
    return resolve_theme(theme)
