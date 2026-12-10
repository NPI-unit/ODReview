"""Thin line icons (24 px grid, 1.5 stroke) in the look of AFFiNE's icon set,
drawn here so no icon package is needed. Coloured at runtime from a token."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    "select": '<path d="M6 4l12 7-5.5 1.5L10 18z"/>',
    "draw": '<path d="M4 20l4-1 10.5-10.5a2.1 2.1 0 0 0-3-3L5 16z"/><path d="M14 7l3 3"/>',
    "field": '<rect x="4" y="4" width="16" height="16" rx="3" stroke-dasharray="3 2.5"/><circle cx="12" cy="12" r="1.5"/>',
    "note": '<path d="M5 5h14v10l-4 4H5z"/><path d="M15 19v-4h4"/><path d="M8 9h8M8 12h5"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    "panel": '<rect x="3.5" y="4.5" width="17" height="15" rx="3"/><path d="M14.5 4.5v15"/>',
    "sidebar": '<rect x="3.5" y="4.5" width="17" height="15" rx="3"/><path d="M9.5 4.5v15"/>',
    "next": '<path d="M6 12h11M13 7l5 5-5 5"/>',
    "settings": '<path d="M12.2 2.5h-.4a1.9 1.9 0 0 0-1.9 1.9v.2a1.9 1.9 0 0 1-1 1.6l-.4.2a1.9 1.9 0 0 1-1.9 0l-.1-.1a1.9 1.9 0 0 0-2.6.7l-.2.4a1.9 1.9 0 0 0 .7 2.6l.1.1a1.9 1.9 0 0 1 1 1.6v.5a1.9 1.9 0 0 1-1 1.6l-.1.1a1.9 1.9 0 0 0-.7 2.6l.2.4a1.9 1.9 0 0 0 2.6.7l.1-.1a1.9 1.9 0 0 1 1.9 0l.4.2a1.9 1.9 0 0 1 1 1.6v.2a1.9 1.9 0 0 0 1.9 1.9h.4a1.9 1.9 0 0 0 1.9-1.9v-.2a1.9 1.9 0 0 1 1-1.6l.4-.2a1.9 1.9 0 0 1 1.9 0l.1.1a1.9 1.9 0 0 0 2.6-.7l.2-.4a1.9 1.9 0 0 0-.7-2.6l-.1-.1a1.9 1.9 0 0 1-1-1.6v-.5a1.9 1.9 0 0 1 1-1.6l.1-.1a1.9 1.9 0 0 0 .7-2.6l-.2-.4a1.9 1.9 0 0 0-2.6-.7l-.1.1a1.9 1.9 0 0 1-1.9 0l-.4-.2a1.9 1.9 0 0 1-1-1.6v-.2a1.9 1.9 0 0 0-1.9-1.9z"/><circle cx="12" cy="12" r="3"/>',
    "grip": '<circle cx="9" cy="6" r="1.3"/><circle cx="15" cy="6" r="1.3"/><circle cx="9" cy="12" r="1.3"/><circle cx="15" cy="12" r="1.3"/><circle cx="9" cy="18" r="1.3"/><circle cx="15" cy="18" r="1.3"/>',
    "edit": '<path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>',
    "computer": '<rect x="3" y="4" width="18" height="12.5" rx="2"/><path d="M8.5 20.5h7M12 16.5v4"/>',
    "workflow": '<rect x="3" y="3.5" width="7" height="7" rx="1.8"/><rect x="14" y="13.5" width="7" height="7" rx="1.8"/><path d="M6.5 10.5v3.5a3 3 0 0 0 3 3H14"/>',
    "search": '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
    "cell": '<circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="2.5"/>',
    "list": '<path d="M9 7h11M9 12h11M9 17h11"/><circle cx="5" cy="7" r=".8"/><circle cx="5" cy="12" r=".8"/><circle cx="5" cy="17" r=".8"/>',
    "notes": '<path d="M6 3.5h9l3.5 3.5v13.5H6z"/><path d="M9 11h6M9 15h6"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "st_images": '<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M5 17l5-5 4 4 2-2 3 3"/>',
    "st_import": '<path d="M4 14v4.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V14"/><path d="M12 3.5v11M7.5 10l4.5 4.5 4.5-4.5"/>',
    "folder": '<path d="M3.5 7A1.5 1.5 0 0 1 5 5.5h4l2 2h8A1.5 1.5 0 0 1 20.5 9v8.5A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5z" fill="currentColor"/>',
    "st_detect": '<circle cx="9" cy="10" r="4"/><circle cx="15.5" cy="14.5" r="3.5"/>',
    "st_prob": '<path d="M4 18c3-9 5-12 8-12s5 3 8 12"/>',
    "st_review": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "st_labels": '<path d="M4 4h8l8 8-8 8-8-8z"/><circle cx="8.5" cy="8.5" r="1.4"/>',
    "st_measure": '<path d="M3 17L17 3l4 4L7 21z"/><path d="M7 13l2 2M10 10l2 2M13 7l2 2"/>',
    "st_export": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "trim": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4.5" stroke-dasharray="2 2"/>',
    "more": '<circle cx="6" cy="12" r=".9"/><circle cx="12" cy="12" r=".9"/><circle cx="18" cy="12" r=".9"/>',
    "st_wait": '<circle cx="12" cy="12" r="6"/>',
    "st_run": '<circle cx="12" cy="12" r="6"/><path d="M12 6a6 6 0 0 1 0 12z" fill="currentColor"/>',
    "st_seg": '<circle cx="12" cy="12" r="6" fill="currentColor"/>',
    "st_done": '<circle cx="12" cy="12" r="7"/><path d="M8.5 12.2l2.3 2.3 4.7-4.8"/>',
    "st_err": '<circle cx="12" cy="12" r="7"/><path d="M9.5 9.5l5 5M14.5 9.5l-5 5"/>',
    "st_off": '<circle cx="12" cy="12" r="7"/><path d="M7 17L17 7"/>',
    "unsure": '<path d="M9.2 9a3 3 0 1 1 4.3 2.7c-.9.5-1.5 1.2-1.5 2.3"/><circle cx="12" cy="18" r=".6"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
    "contrast": '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/>',
    "outline": '<path d="M12 4.5c4.5 0 7.5 3 7.5 7s-3.5 8-8 8-7-3-7-7.5 3-7.5 7.5-7.5z"/>',
    "fields": '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5" stroke-dasharray="2.5 2"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5" stroke-dasharray="2.5 2"/>',
    "fit": '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    "undo": '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
    "chevron": '<path d="M8 10l4 4 4-4"/>',
}


def pixmap(name: str, color: str, size: int = 18) -> QPixmap:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{PATHS[name].replace("currentColor", color)}</svg>')
    img = QImage(size * 2, size * 2, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, size * 2, size * 2))
    p.end()
    pm = QPixmap.fromImage(img); pm.setDevicePixelRatio(2)
    return pm


def icon(name: str, color: str, size: int = 18, color_on: str | None = None) -> QIcon:
    """color_on: the colour on a checked button."""
    ic = QIcon(pixmap(name, color, size))
    if color_on:
        ic.addPixmap(pixmap(name, color_on, size), QIcon.Normal, QIcon.On)
    return ic
