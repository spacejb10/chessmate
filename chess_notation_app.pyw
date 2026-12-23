import json, os, re, glob, threading, queue, datetime, urllib.request, urllib.error, urllib.parse, subprocess, math, time, sys, logging, zlib, struct, ctypes
import tkinter as tk
from tkinter import ttk, filedialog

root = tk.Tk()
root.title("ChessMate")
root.geometry("1180x820")
root.minsize(960, 700)

# ---------- look and feel ----------
THEMES = {
    "Dark": {"bg": "#1b1c1a", "side": "#151614", "panel": "#252723", "panel_alt": "#31342e", "fg": "#eff1ea", "muted": "#a2a79b", "border": "#383b34", "accent": "#93b86c", "accent_hover": "#a6ca80", "on_accent": "#14170f", "field": "#1f211d", "selected": "#3d4f30", "win": "#5fb596", "draw": "#686d64", "loss": "#e87f63", "grid": "#363932"},
    "Light": {"bg": "#eef0ea", "side": "#e6eae1", "panel": "#ffffff", "panel_alt": "#d7decf", "fg": "#20251d", "muted": "#5d6658", "border": "#d3d9cc", "accent": "#4b7032", "accent_hover": "#3c5b27", "on_accent": "#ffffff", "field": "#f8f9f5", "selected": "#d5e4c8", "win": "#177a5e", "draw": "#a0a79b", "loss": "#c04a31", "grid": "#e0e4da"},
    "Midnight": {"bg": "#121826", "side": "#0d121d", "panel": "#1b2334", "panel_alt": "#273147", "fg": "#e8edf7", "muted": "#9ba8bf", "border": "#2d3850", "accent": "#7fa8e6", "accent_hover": "#98bbf0", "on_accent": "#0d1421", "field": "#161d2c", "selected": "#2c4268", "win": "#55b5a0", "draw": "#64718a", "loss": "#e67a67", "grid": "#2a354b"},
    "OLED": {"bg": "#000000", "side": "#000000", "panel": "#0f100e", "panel_alt": "#1d1f1b", "fg": "#eeeeea", "muted": "#999c94", "border": "#242622", "accent": "#93b86c", "accent_hover": "#a6ca80", "on_accent": "#0c0f08", "field": "#080908", "selected": "#2b3d1f", "win": "#5fb596", "draw": "#5f645b", "loss": "#e87f63", "grid": "#232521"},
    "Forest": {"bg": "#16201a", "side": "#101813", "panel": "#1f2c23", "panel_alt": "#2b3b30", "fg": "#ecf0e4", "muted": "#a1b0a1", "border": "#314236", "accent": "#d3b566", "accent_hover": "#e2c77e", "on_accent": "#1a1708", "field": "#1a251e", "selected": "#3b5138", "win": "#6abf95", "draw": "#677568", "loss": "#ea8567", "grid": "#2f4034"},
}
for _t in THEMES.values():
    _t["canvas"] = _t["panel"]
PALETTE = THEMES["Dark"]
FONT = ("Segoe UI", 10)
SMALL = ("Segoe UI", 9)
MONO = ("Consolas", 11)
def display(size):  # headings and big numbers
    return ("Bahnschrift", size)
BOARD_LIGHT, BOARD_DARK, BOARD_MARK = "#eeeed2", "#769656", "#f7ec59"  # fixed, whatever the theme
root.option_add("*TCombobox.font", FONT)
style = ttk.Style()
style.theme_use("clam")

def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))

def mix(a, b, amount):
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * amount) for x, y in zip(rgb(a), rgb(b)))

def png(width, height, rows):
    """PNG bytes from RGBA rows."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + bytes(r) for r in rows), 1)) + chunk(b"IEND", b""))

def rounded(width, height, radius, fill, edge=None, inset=(0, 0), grow=(0, 0)):
    """A smooth rounded box. Tk has no rounded corners, so widgets are skinned with these.
    `grow` lengthens the plain middle: Tk repeats it to fill a widget, and few large repeats are far quicker than many small ones."""
    rows, (ix, iy) = [], inset
    hw, hh = width / 2 - ix, height / 2 - iy
    inner, outer = rgb(fill), rgb(edge or fill)
    for y in range(height):
        row = bytearray()
        for x in range(width):
            qx, qy = abs(x + .5 - width / 2) - hw + radius, abs(y + .5 - height / 2) - hh + radius
            d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - radius
            rim = min(1, max(0, d + 1.5)) if edge else 0
            row += bytes(round(a + (b - a) * rim) for a, b in zip(inner, outer))
            row.append(round(255 * min(1, max(0, .5 - d))))
        half = width // 2 * 4
        rows.append(row[:half] + row[half:half + 4] * grow[0] + row[half:])
    half = height // 2
    return png(width + grow[0], height + grow[1], rows[:half] + rows[half:half + 1] * grow[1] + rows[half:])

def strokes(size, lines, colour, thick=1.6, width=None):
    """A small line icon: arrows and chevrons."""
    rows, ink, width = [], bytes(rgb(colour)), width or size
    for y in range(size):
        row = bytearray()
        for x in range(width):
            best = 99
            for x0, y0, x1, y1 in lines:
                dx, dy = x1 - x0, y1 - y0
                t = min(1, max(0, ((x + .5 - x0) * dx + (y + .5 - y0) * dy) / (dx * dx + dy * dy)))
                best = min(best, math.hypot(x + .5 - x0 - t * dx, y + .5 - y0 - t * dy))
            row += ink + bytes([round(255 * min(1, max(0, thick / 2 + .5 - best)))])
        rows.append(row)
    return png(width, size, rows)

def pawn_logo(size, tile, ink):
    """The app mark: a pawn on a rounded square."""
    rows, a, b = [], rgb(tile), rgb(ink)
    def pawn(u, v):
        if math.hypot(u - .5, v - .30) < .125: return True                      # head
        if .425 <= v <= .475: return abs(u - .5) < .145                         # collar
        if .475 < v < .70: return abs(u - .5) < .065 + .10 * ((v - .475) / .225) ** 1.8  # body
        return .70 <= v <= .80 and abs(u - .5) < .225 - max(0, .73 - v) * 1.2   # base
    for y in range(size):
        row = bytearray()
        for x in range(size):
            hit = sum(pawn((x + i / 6 + 1 / 12) / size, (y + j / 6 + 1 / 12) / size) for i in range(6) for j in range(6)) / 36
            r = size * .24
            qx, qy = abs(x + .5 - size / 2) - size / 2 + r, abs(y + .5 - size / 2) - size / 2 + r
            d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
            row += bytes(round(p + (q - p) * hit) for p, q in zip(a, b)) + bytes([round(255 * min(1, max(0, .5 - d)))])
        rows.append(row)
    return png(size, size, rows)

ART = {}
def art(name, data):
    """Create or repaint a picture; widgets already using it follow along."""
    if name in ART:
        ART[name].configure(data=data)
    else:
        ART[name] = tk.PhotoImage(data=data)
    return ART[name]

def paint_art():
    p = PALETTE
    def box(fill, edge=None):
        return rounded(24, 24, 7, fill, edge, grow=(200, 30))
    art("logo", pawn_logo(34, p["accent"], p["on_accent"]))
    art("card", rounded(40, 40, 12, p["panel"], p["border"] if p["bg"] == "#000000" or p is THEMES["Light"] else None, grow=(900, 600)))
    for kind, fill, over, down in (("accent", p["accent"], p["accent_hover"], mix(p["accent"], p["bg"], .2)),
                                   ("quiet", p["panel_alt"], mix(p["panel_alt"], p["fg"], .10), mix(p["panel_alt"], p["bg"], .4))):
        art(kind, box( fill)); art(kind + "_over", box( over)); art(kind + "_down", box( down))
        art(kind + "_focus", box( fill, p["fg"])); art(kind + "_off", box( mix(p["panel_alt"], p["panel"], .5)))
    art("nav", box( p["side"])); art("nav_over", box( mix(p["side"], p["fg"], .07)))
    art("nav_focus", box( p["side"], p["muted"])); art("nav_on", box( p["selected"]))
    art("nav_on_focus", box( p["selected"], p["accent"]))
    art("field", box( p["field"], p["border"])); art("field_over", box( p["field"], mix(p["border"], p["fg"], .25)))
    art("field_focus", box( p["field"], p["accent"]))
    art("thumb", rounded(12, 28, 3, mix(p["panel"], p["fg"], .22), inset=(3, 2), grow=(0, 400))); art("thumb_over", rounded(12, 28, 4, mix(p["panel"], p["fg"], .40), inset=(2, 2), grow=(0, 400)))
    art("thumb_off", png(12, 28, [bytes(48)] * 28))
    art("chevron", strokes(18, ((5, 7, 9, 11), (9, 11, 13, 7)), p["muted"], width=26))
    art("up", strokes(12, ((3, 8, 6, 5), (6, 5, 9, 8)), p["muted"], 1.4, width=18)); art("down", strokes(12, ((3, 4, 6, 7), (6, 7, 9, 4)), p["muted"], 1.4, width=18))
    for name, ink in (("prev", p["fg"]), ("next", p["on_accent"]), ("first", p["fg"]), ("last", p["fg"])):
        shape = [(5, 3, 11, 8), (11, 8, 5, 13)] if name in ("next", "last") else [(11, 3, 5, 8), (5, 8, 11, 13)]
        shape += {"first": [(3, 3, 3, 13)], "last": [(13, 3, 13, 13)]}.get(name, [])
        art(name, strokes(16, shape, ink, 1.9))
    for result, key in (("Won", "win"), ("Draw", "draw"), ("Lost", "loss")):
        art(result, rounded(18, 18, 5, p[key], inset=(4, 4)))

paint_art()
root.iconphoto(True, tk.PhotoImage(data=pawn_logo(32, "#93b86c", "#14170f")), tk.PhotoImage(data=pawn_logo(64, "#93b86c", "#14170f")))

def skin(element, picture, border=10, least=24, **states):
    style.element_create(element, "image", ART[picture], *[(*s.split("_and_"), ART[n]) for s, n in states.items()], border=border, padding=0, width=least, height=least, sticky="nswe")
def simple(name, picture):
    style.element_create(name, "image", ART[picture], sticky="")
skin("Card.border", "card", 16, 40)
for _kind in ("accent", "quiet"):
    skin(f"{_kind}.button", _kind, disabled=_kind + "_off", pressed=_kind + "_down", active=_kind + "_over", focus=_kind + "_focus")
skin("nav.button", "nav", pressed="nav_over", active="nav_over", focus="nav_focus")
skin("navon.button", "nav_on", focus="nav_on_focus")
skin("Box.field", "field", focus="field_focus", active="field_over")
style.element_create("Pill.thumb", "image", ART["thumb"], ("disabled", ART["thumb_off"]), ("pressed", ART["thumb_over"]), ("active", ART["thumb_over"]), border=(0, 9), padding=0, width=12, height=28, sticky="ns")
simple("Chevron.downarrow", "chevron"); simple("Spin.uparrow", "up"); simple("Spin.downarrow", "down")

def button_layout(element):
    return [(element, {"sticky": "nswe", "children": [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})]
for _kind in ("accent", "quiet", "nav", "navon"):
    style.layout(f"{_kind}.TButton", button_layout(f"{_kind}.button"))
style.layout("TButton", button_layout("quiet.button"))
style.layout("Card.TFrame", [("Card.border", {"sticky": "nswe"})])
style.layout("TEntry", [("Box.field", {"sticky": "nswe", "children": [("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})]})])
style.layout("TCombobox", [("Box.field", {"sticky": "nswe", "children": [("Chevron.downarrow", {"side": "right", "sticky": "ns"}), ("Combobox.padding", {"sticky": "nswe", "children": [("Combobox.textarea", {"sticky": "nswe"})]})]})])
style.layout("TSpinbox", [("Box.field", {"sticky": "nswe", "children": [("null", {"side": "right", "sticky": "", "children": [("Spin.uparrow", {"side": "top"}), ("Spin.downarrow", {"side": "bottom"})]}), ("Spinbox.padding", {"sticky": "nswe", "children": [("Spinbox.textarea", {"sticky": "nswe"})]})]})])
style.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [("Pill.thumb", {"expand": "1", "sticky": "nswe"})]})])
style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
style.layout("Treeview.Item", [("Treeitem.padding", {"sticky": "nswe", "children": [("Treeitem.image", {"side": "left", "sticky": ""}), ("Treeitem.text", {"side": "left", "sticky": ""})]})])
style.layout("NoTabs.TNotebook", [("Notebook.client", {"sticky": "nswe"})])
style.layout("NoTabs.TNotebook.Tab", [])

def configure_styles():
    p = PALETTE
    style.configure(".", background=p["bg"], foreground=p["fg"], font=FONT, bordercolor=p["border"], lightcolor=p["bg"], darkcolor=p["bg"],
                    troughcolor=p["panel"], selectbackground=p["selected"], selectforeground=p["fg"], insertcolor=p["fg"], focuscolor=p["accent"])
    for name, colour in (("TFrame", "bg"), ("Panel.TFrame", "panel"), ("Side.TFrame", "side"), ("Card.TFrame", "bg")):
        style.configure(name, background=p[colour])
    for name, back, ink, font in (("TLabel", "bg", "fg", FONT), ("Muted.TLabel", "bg", "muted", FONT), ("Title.TLabel", "bg", "fg", display(22)),
                                  ("Panel.TLabel", "panel", "fg", FONT), ("PanelMuted.TLabel", "panel", "muted", FONT), ("Head.TLabel", "panel", "fg", display(14)),
                                  ("Hero.TLabel", "panel", "fg", display(20)), ("Side.TLabel", "side", "muted", SMALL), ("Brand.TLabel", "side", "fg", display(15))):
        style.configure(name, background=p[back], foreground=p[ink], font=font)
    for surface in ("bg", "panel", "side"):
        style.configure(f"{surface}.accent.TButton", background=p[surface], foreground=p["on_accent"], font=("Segoe UI Semibold", 10), padding=(16, 8), anchor="center")
        style.configure(f"{surface}.quiet.TButton", background=p[surface], foreground=p["fg"], font=FONT, padding=(14, 8), anchor="center")
        for kind in ("accent", "quiet"):
            style.map(f"{surface}.{kind}.TButton", background=[("active", p[surface])], foreground=[("disabled", p["muted"])])
    style.configure("nav.TButton", background=p["side"], foreground=p["muted"], font=FONT, padding=(12, 7), anchor="w")
    style.configure("navon.TButton", background=p["side"], foreground=p["fg"], font=("Segoe UI Semibold", 10), padding=(12, 7), anchor="w")
    style.map("nav.TButton", background=[("active", p["side"])], foreground=[("active", p["fg"])])
    style.map("navon.TButton", background=[("active", p["side"])])
    for box in ("TEntry", "TCombobox", "TSpinbox"):
        for prefix, surface in (("", "panel"), ("Bg.", "bg")):
            style.configure(prefix + box, background=p[surface], foreground=p["fg"], insertcolor=p["fg"], padding=(10, 7))
            style.map(prefix + box, background=[("readonly", p[surface]), ("active", p[surface])], foreground=[("readonly", p["fg"])],
                      selectbackground=[("readonly", p["field"]), ("!readonly", p["selected"])], selectforeground=[("readonly", p["fg"]), ("!readonly", p["fg"])])
    style.configure("Vertical.TScrollbar", background=p["panel"], troughcolor=p["panel"], bordercolor=p["panel"], lightcolor=p["panel"], darkcolor=p["panel"], width=12)
    style.configure("Bg.Vertical.TScrollbar", background=p["bg"], troughcolor=p["bg"], bordercolor=p["bg"], lightcolor=p["bg"], darkcolor=p["bg"])
    for name in ("Vertical.TScrollbar", "Bg.Vertical.TScrollbar"):
        style.map(name, background=[], troughcolor=[], bordercolor=[], lightcolor=[], darkcolor=[])
    style.configure("NoTabs.TNotebook", background=p["bg"], bordercolor=p["bg"], lightcolor=p["bg"], darkcolor=p["bg"], borderwidth=0, padding=0, tabmargins=0)
    style.configure("Treeview", background=p["panel"], fieldbackground=p["panel"], foreground=p["fg"], rowheight=30, borderwidth=0, font=FONT)
    style.configure("Treeview.Heading", background=p["panel"], foreground=p["muted"], font=SMALL, padding=(6, 6), relief="flat", borderwidth=0, bordercolor=p["panel"], lightcolor=p["panel"], darkcolor=p["panel"])
    style.map("Treeview.Heading", background=[("active", p["panel"])], foreground=[("active", p["fg"])])
    hover = mix(p["panel"], p["panel_alt"], .7)
    style.map("Treeview", background=[("selected", "focus", mix(p["selected"], p["fg"], .08)), ("selected", p["selected"]), ("focus", hover)], foreground=[("selected", p["fg"])])
    style.configure("Theme.TRadiobutton", background=p["panel"], foreground=p["fg"], font=display(12), indicatorbackground=p["field"], indicatorforeground=p["accent"],
                    upperbordercolor=p["muted"], lowerbordercolor=p["muted"], indicatorsize=13, padding=(0, 4))
    style.map("Theme.TRadiobutton", background=[("active", p["panel"])], indicatorbackground=[("selected", p["field"])], indicatorforeground=[("selected", p["accent"])])

configure_styles()
root.configure(bg=PALETTE["bg"])

THEMED = []   # (widget, {option: palette key}) for plain Tk widgets
REDRAW = []   # functions that repaint canvases when the theme changes

def themed(widget, **options):
    THEMED.append((widget, options))
    widget.configure(**{o: PALETTE[k] for o, k in options.items()})
    return widget

def dress_window(win):
    """Match the Windows title bar to the theme (ignored where unsupported)."""
    try:
        win.update_idletasks()
        handle = ctypes.windll.user32.GetParent(win.winfo_id())
        dark, (r, g, b) = ctypes.c_int(PALETTE is not THEMES["Light"]), rgb(PALETTE["side"])
        ctypes.windll.dwmapi.DwmSetWindowAttribute(handle, 20, ctypes.byref(dark), 4)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(handle, 35, ctypes.byref(ctypes.c_int(r | g << 8 | b << 16)), 4)
    except Exception:
        pass

def dress_dropdowns(widget):
    """The list inside a drop-down is a plain Tk listbox that ttk styles don't reach."""
    if widget.winfo_class() == "TCombobox":
        popup = root.tk.call("ttk::combobox::PopdownWindow", widget)
        root.tk.call(f"{popup}.f.l", "configure", "-background", PALETTE["field"], "-foreground", PALETTE["fg"], "-selectbackground", PALETTE["selected"],
                     "-selectforeground", PALETTE["fg"], "-font", FONT, "-borderwidth", 0, "-highlightthickness", 0)
    for child in widget.winfo_children():
        dress_dropdowns(child)

def apply_theme(name, persist=True):
    """Apply one palette to the interface while leaving chess artwork untouched."""
    global PALETTE
    if name not in THEMES:
        name = "Dark"
    PALETTE = THEMES[name]
    paint_art(); configure_styles()
    root.configure(bg=PALETTE["bg"])
    THEMED[:] = [(w, o) for w, o in THEMED if w.winfo_exists()]
    for widget, options in THEMED:
        widget.configure(**{o: PALETTE[k] for o, k in options.items()})
    dress_dropdowns(root)
    for win in [root] + [w for w in root.winfo_children() if w.winfo_class() == "Toplevel"]:
        dress_window(win)
    for tree in TABLES:
        if tree.winfo_exists():
            tint_rows(tree)
    for redraw in REDRAW:
        redraw()
    if persist:
        saved["theme"] = name
        write_saved()

# ---------- building blocks ----------
TABLES = []

def card(parent, padding=14, **pack):
    box = ttk.Frame(parent, style="Card.TFrame", padding=padding)
    box.pack(**{"fill": "x", "pady": (0, 12), **pack})
    return box

def button(parent, text=None, command=None, kind="quiet", on="panel", **options):
    return ttk.Button(parent, command=command, style=f"{on}.{kind}.TButton", cursor="hand2", **({"text": text} if text else {}), **options)

def tint_rows(tree):
    tree.tag_configure("good", background=mix(PALETTE["panel"], PALETTE["win"], .22), foreground=PALETTE["fg"])
    tree.tag_configure("bad", background=mix(PALETTE["panel"], PALETTE["loss"], .22), foreground=PALETTE["fg"])

def scrolled(parent, make, on="panel"):
    """A widget with a slim scrollbar beside it. Returns (holder, widget)."""
    holder = ttk.Frame(parent, style="Panel.TFrame" if on == "panel" else "TFrame")
    bar = ttk.Scrollbar(holder, orient="vertical", style="Vertical.TScrollbar" if on == "panel" else "Bg.Vertical.TScrollbar")
    widget = make(holder)
    widget.configure(yscrollcommand=bar.set); bar.configure(command=widget.yview)
    bar.pack(side="right", fill="y"); widget.pack(side="left", fill="both", expand=True)
    return holder, widget

def text_box(parent, height=6, font=FONT, **options):
    """Text on a card surface."""
    def make(holder):
        return themed(tk.Text(holder, wrap="word", height=height, width=10, font=font, bd=0, padx=4, pady=4, highlightthickness=0, spacing1=2, spacing3=2, **options),
                      bg="panel", fg="fg", insertbackground="fg", selectbackground="selected", selectforeground="fg")
    return scrolled(parent, make)

def rounded_box(cv, x0, y0, x1, y1, r=12, **options):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    points = []
    for cx, cy, start in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for step in range(7):
            a = math.radians(start + step * 15)
            points += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return cv.create_polygon(points, **options)

def share_bar(cv, x, y, width, counts, height=12, legend=True):
    """Won / drawn / lost as one bar, with every part named underneath."""
    total = sum(counts) or 1
    parts = [(n, key, word) for n, key, word in zip(counts, ("win", "draw", "loss"), ("won", "drawn", "lost"))]
    shown, at = [p for p in parts if p[0]], x
    if not shown:
        cv.create_rectangle(x, y, x + width, y + height, fill=PALETTE["panel_alt"], outline="")
    for i, (n, key, _) in enumerate(shown):
        end = x + width if i == len(shown) - 1 else at + (width - 2 * (len(shown) - 1)) * n / total
        cv.create_rectangle(at, y, max(end, at + 2), y + height, fill=PALETTE[key], outline="")
        at = end + 2
    if legend:
        at = x
        for n, key, word in parts:
            cv.create_rectangle(at, y + height + 12, at + 8, y + height + 20, fill=PALETTE[key], outline="")
            item = cv.create_text(at + 14, y + height + 16, text=f"{n} {word}", anchor="w", font=SMALL, fill=PALETTE["muted"])
            at = cv.bbox(item)[2] + 16

def tooltip(cv, x, y, lines):
    """A small label near the pointer, kept inside the canvas."""
    cv.delete("tip")
    item = cv.create_text(0, 0, text="\n".join(lines), anchor="nw", font=SMALL, fill=PALETTE["fg"], tags="tip")
    x0, y0, x1, y1 = cv.bbox(item); w, h = x1 - x0 + 18, y1 - y0 + 12
    top = cv.canvasy(0)
    left = x + 14 if x + 14 + w < cv.winfo_width() else x - 14 - w
    y = min(max(y - h - 10, top + 4), top + cv.winfo_height() - h - 4)
    rounded_box(cv, left, y, left + w, y + h, 6, fill=PALETTE["panel_alt"], outline=mix(PALETTE["panel_alt"], PALETTE["fg"], .2), tags="tip")
    cv.coords(item, left + 9, y + 6); cv.tag_raise(item)

def columns(points, width):
    """For each pixel column, the highest and lowest point the line reaches."""
    out = [None] * width
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        for c in range(max(0, int(x0) - 1), min(width - 1, int(x1) + 1) + 1):
            left, right = max(x0, c - .5), min(x1, c + 1.5)  # a little wide, so steep parts stay solid
            if right < left:
                continue
            slope = (y1 - y0) / ((x1 - x0) or 1)
            a, b = y0 + slope * (left - x0), y0 + slope * (right - x0)
            low, high = out[c] or (a, a)
            out[c] = (min(low, a, b), max(high, a, b))
    last = next((c for c in out if c), (0, 0))
    for i, c in enumerate(out):
        last = out[i] = c or last
    return out

def area_picture(points, width, height, colour, top=.30, bottom=.0, line=.8):
    """A smooth line with a fill below it (Tk's own lines are jagged on Windows)."""
    ink, cols, rows = bytes(rgb(colour)), columns(points, width), []
    for y in range(height):
        fill, row = round(255 * (top + (bottom - top) * y / height)), bytearray(ink + b"\0") * width
        mid = y + .5
        for x, (low, high) in enumerate(cols):
            gap = low - mid if mid < low else mid - high if mid > high else 0
            edge = line + .5 - gap
            alpha = fill if mid > high else 0
            if edge > 0:
                alpha = max(alpha, 255 if edge >= 1 else round(255 * edge))
            row[x * 4 + 3] = alpha
        rows.append(row)
    return tk.PhotoImage(data=png(width, height, rows))

class Sheet:
    """A scrolling page of drawn cards. `draw(sheet, width)` returns the height used."""
    def __init__(self, parent, draw):
        self.draw, self.job, self.pictures, self.size = draw, None, [], 0
        self.holder, self.cv = scrolled(parent, lambda h: themed(tk.Canvas(h, highlightthickness=0, width=200, height=100), bg="bg"), on="bg")
        self.holder.pack(fill="both", expand=True)
        self.cv.bind("<Configure>", self.later)
        self.cv.bind("<MouseWheel>", lambda e: self.cv.yview_scroll(-e.delta // 120 * 2, "units"))
        self.cv.configure(yscrollincrement=20)
        REDRAW.append(self.render)
    def later(self, event=None):
        if event is not None and event.width == self.size:
            return
        if self.job:
            self.cv.after_cancel(self.job)
        self.job = self.cv.after(30, self.render)
    def render(self):
        self.job, width = None, self.cv.winfo_width()
        if width < 100:
            return
        self.size = width
        self.cv.delete("all"); self.pictures = []
        self.cv.configure(cursor="")
        bottom = self.draw(self, width - 8)
        self.cv.configure(scrollregion=(0, 0, width, bottom))
    def card(self, x0, y0, x1, y1):
        edge = PALETTE["border"] if PALETTE["bg"] == "#000000" or PALETTE is THEMES["Light"] else mix(PALETTE["panel"], PALETTE["bg"], .5)
        self.cv.tag_lower(rounded_box(self.cv, x0, y0, x1 - 1, y1, 12, fill=PALETTE["panel"], outline=edge))
    def text(self, x, y, text, size=None, ink="fg", anchor="nw", font=None, **options):
        return self.cv.create_text(x, y, text=text, anchor=anchor, fill=PALETTE[ink], font=font or (display(size) if size else FONT), **options)
    def below(self, item, gap=0):
        return self.cv.bbox(item)[3] + gap
    def click(self, tag, action):
        self.cv.tag_bind(tag, "<Button-1>", lambda e: action())
        self.cv.tag_bind(tag, "<Enter>", lambda e: self.cv.configure(cursor="hand2"))
        self.cv.tag_bind(tag, "<Leave>", lambda e: self.cv.configure(cursor=""))
    def hint(self, tag, lines):
        self.cv.tag_bind(tag, "<Enter>", lambda e: tooltip(self.cv, self.cv.canvasx(e.x), self.cv.canvasy(e.y), lines))
        self.cv.tag_bind(tag, "<Leave>", lambda e: self.cv.delete("tip"))


results = queue.Queue()
graph_results = queue.Queue()
state = {"user": "", "games": [], "months": [], "visible": [], "selected": set(), "pgn": "", "run": 0, "current": None, "graph_run": 0, "points": []}

# ---------- saved notes and favourites ----------
DATA_FILE = os.path.join(os.path.expanduser("~"), "chess_notation_data.json")
saved = {"notes": {}, "favourites": []}
can_save, load_error = True, ""
try:
    with open(DATA_FILE, encoding="utf-8") as f:
        saved.update(json.load(f))
except FileNotFoundError:
    pass
except (OSError, ValueError):
    can_save = False  # never overwrite a file we could not read
    load_error = f"Could not read {DATA_FILE}, so notes and favourites won't be saved."

def write_saved():
    if not can_save:
        status.set(load_error)
        return
    try:
        with open(DATA_FILE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(saved, f, indent=1)
        os.replace(DATA_FILE + ".tmp", DATA_FILE)
    except OSError as e:
        status.set(f"Could not save: {e}")

# ---------- loading from Chess.com ----------

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ChessNotationApp/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def fetch(url, done):
    state["run"] += 1
    run = state["run"]
    status.set("Loading...")
    def work():
        try:
            results.put((run, done, get_json(url), None))
        except urllib.error.HTTPError as e:
            msg = "No player found with that username." if e.code == 404 else f"Chess.com error {e.code}."
            results.put((run, done, None, msg))
        except Exception as e:
            results.put((run, done, None, f"Could not load: {e}"))
    threading.Thread(target=work, daemon=True).start()

def poll():
    while not results.empty():
        run, done, data, error = results.get()
        if run != state["run"]:
            continue
        if error:
            status.set(error)
        else:
            done(data)
    while not graph_results.empty():
        run, kind, value = graph_results.get()
        if run != state["graph_run"]:
            continue
        if kind == "done":
            state["points"] = value
            graph_status.set(f"{len(value)} rated games." if value else "No rated games found for that choice.")
            draw_graph()
        else:
            graph_status.set(value)
    root.after(100, poll)

def clear():
    games_table.delete(*games_table.get_children())
    text.delete("1.0", "end")
    state["games"], state["visible"], state["pgn"] = [], [], ""
    state["selected"] = set()
    counter.set("")
    draw_record()
    show_empty()
    show_current(None)

def find(event=None):
    user = name.get().strip().lstrip("@").lower()
    if not user:
        return
    state["user"] = user
    state["graph_run"] += 1
    state["months"], state["points"] = [], []
    graph_status.set("Press Load graph.")
    draw_graph()
    clear()
    month.set("")
    month["values"] = []
    fetch(f"https://api.chess.com/pub/player/{urllib.parse.quote(user)}/games/archives", got_months)

def got_months(data):
    state["months"] = data["archives"][::-1]
    if not state["months"]:
        status.set("This player has no games yet.")
        return
    month["values"] = ["/".join(u.split("/")[-2:][::-1]) for u in state["months"]]
    month.current(0)
    load_month()

def load_month(event=None):
    clear()
    fetch(state["months"][month.current()], got_games)

def outcome(game):
    white = game["white"]["username"].lower() == state["user"]
    me, them = (game["white"], game["black"]) if white else (game["black"], game["white"])
    result = "Won" if me["result"] == "win" else "Lost" if them["result"] == "win" else "Draw"
    return result, them, "white" if white else "black"

def opening(game):
    link = game.get("eco", "")
    found = re.search(r'\[ECOUrl "([^"]+)"\]', game.get("pgn", ""))
    link = link or (found.group(1) if found else "")
    if "/openings/" in link:
        slug = link.split("/openings/")[1]
        slug = re.sub(r"(-|\.\.\.)?\d+\..*$", "", slug)  # drop trailing moves
        return urllib.parse.unquote(slug).replace("-", " ").strip() or "Unknown opening"
    code = re.search(r'\[ECO "([^"]+)"\]', game.get("pgn", ""))
    return f"ECO {code.group(1)}" if code else "Unknown opening"

def got_games(data):
    state["games"] = data["games"][::-1]  # newest first
    refresh()
    status.set("Click the games you want." if state["games"] else "No games that month.")

def ordered():
    indexes = list(range(len(state["games"])))
    if order.get() == "Oldest first":
        return indexes[::-1]
    ranks = {"Wins first": ["Won", "Draw", "Lost"], "Losses first": ["Lost", "Draw", "Won"]}.get(order.get())
    if ranks:  # newest first within each group
        indexes.sort(key=lambda i: ranks.index(outcome(state["games"][i])[0]))
    return indexes

def refresh(event=None):
    wanted = {"Wins": "Won", "Losses": "Lost", "Draws": "Draw"}.get(show.get())
    position, focused = games_table.yview()[0], games_table.focus()
    games_table.delete(*games_table.get_children())
    state["visible"] = []
    for index in ordered():
        g = state["games"][index]
        result, them, colour_played = outcome(g)
        favourite = g.get("url") in saved["favourites"]
        if wanted and result != wanted:
            continue
        if show.get() == "Favourites" and not favourite:
            continue
        date = datetime.date.fromtimestamp(g["end_time"]).strftime("%d/%m/%Y")
        rating = them.get("rating") or "unrated"
        mine = g[colour_played].get("rating") or "unrated"
        marks = " ".join(m for m, on in (("\u2605", favourite), ("\u270e", g.get("url") in saved["notes"])) if on)
        games_table.insert("", "end", iid=str(index), text=f" {result}", image=ART[result],
                           values=(date, f"{them['username']} ({rating})", mine, colour_played.title(), g["time_class"].title(), opening(g), marks))
        state["visible"].append(index)
    games_table.selection_set([str(i) for i in state["visible"] if i in state["selected"]])
    if games_table.exists(focused):
        games_table.focus(focused)
    games_table.yview_moveto(position)
    total, shown = len(state["games"]), len(state["visible"])
    counter.set(f"{total} games this month" + (f", showing {shown}" if shown != total else "") if total else "")
    draw_record(); show_empty()
    update_text()

def show_empty():
    """Say what to do when the games table has nothing in it."""
    if state["visible"]:
        games_empty.place_forget()
        return
    games_empty.configure(text="No games match this filter." if state["games"] else "Your games will be listed here.\nEnter a Chess.com username above and press Find games.")
    games_empty.place(relx=.5, rely=.5, anchor="center")

def draw_record(event=None):
    """Win rate and results for the month."""
    cv, played = record_view, [outcome(g)[0] for g in state["games"]]
    cv.delete("all")
    won, lost, drawn = (played.count(r) for r in ("Won", "Lost", "Draw"))
    big = cv.create_text(2, 26, text=f"{won / len(played):.0%}" if played else "\u2013", anchor="w", font=display(30), fill=PALETTE["fg"])
    side = cv.bbox(big)[2] + 12
    cv.create_text(side, 18, text="win rate", anchor="w", font=FONT, fill=PALETTE["fg"])
    cv.create_text(side, 37, text=month.get() or "no month loaded", anchor="w", font=SMALL, fill=PALETTE["muted"])
    left = max(side + 130, 220)
    share_bar(cv, left, 10, max(cv.winfo_width() - left - 2, 60), (won, drawn, lost))

def pick(event=None):
    chosen = {int(i) for i in games_table.selection()}
    clicked = [i for i in state["visible"] if (i in chosen) != (i in state["selected"])]
    if clicked:
        show_current(clicked[-1])
    for index in state["visible"]:
        if index in chosen:
            state["selected"].add(index)
        else:
            state["selected"].discard(index)
    update_text()
    hidden = len(state["selected"] - set(state["visible"]))
    note = f" ({hidden} hidden by the filter)" if hidden else ""
    status.set(f"{len(state['selected'])} selected{note}. Click a game to add or remove it.")

def toggle_row(event):
    """Each click adds or removes one game, so several can be picked without Ctrl."""
    if event.type == tk.EventType.ButtonPress:
        if games_table.identify_region(event.x, event.y) not in ("tree", "cell"):
            return None
        row = games_table.identify_row(event.y)
    else:
        row = games_table.focus()
    if row:
        games_table.focus_set(); games_table.focus(row)
        games_table.selection_toggle(row)
        pick()
    return "break"

def update_text():
    pgns, lines = [], []
    chosen = [i for i in ordered() if i in state["selected"]]
    for number, index in enumerate(chosen, 1):
        pgn = state["games"][index].get("pgn", "")
        moves = " ".join(re.split(r"\n\s*\n", pgn)[1:])
        moves = re.sub(r"\{[^}]*\}|\d+\.\.\.", "", moves)
        moves = " ".join(moves.split()) or "No notation available for this game."
        lines.append(f"game {number}: {moves}")
        pgns.append(pgn.strip())
    state["pgn"] = "\n\n".join(p for p in pgns if p)
    text.delete("1.0", "end")
    text.insert("1.0", "\n\n".join(lines))

# ---------- notes and favourites ----------
def current_url():
    return None if state["current"] is None else state["games"][state["current"]].get("url")

def show_current(index):
    state["current"] = None  # stops the note box saving while it is refilled
    note_box.configure(state="normal")
    note_box.delete("1.0", "end")
    if index is None:
        note_title.set("Click a game on the Games tab first.")
        star_text.set("\u2606 Favourite")
        note_box.edit_modified(False)
        note_box.configure(state="disabled")
        return
    g = state["games"][index]
    result, them, colour_played = outcome(g)
    date = datetime.date.fromtimestamp(g["end_time"]).strftime("%d/%m/%Y")
    note_title.set(f"{date}: {result} against {them['username']} as {colour_played}\n{opening(g)}")
    note_box.insert("1.0", saved["notes"].get(g.get("url"), ""))
    note_box.edit_modified(False)
    state["current"] = index
    star_text.set("\u2605 Unfavourite" if g.get("url") in saved["favourites"] else "\u2606 Favourite")

def note_changed(event=None):
    if not note_box.edit_modified():
        return
    note_box.edit_modified(False)
    url = current_url()
    if not url:
        return
    note = note_box.get("1.0", "end-1c")
    if note == saved["notes"].get(url, ""):
        return
    had_note = url in saved["notes"]
    if note.strip():
        saved["notes"][url] = note
    else:
        saved["notes"].pop(url, None)
    write_saved()
    if had_note != (url in saved["notes"]):
        refresh()

def toggle_favourite():
    url = current_url()
    if not url:
        status.set("Click a game first.")
        return
    if url in saved["favourites"]:
        saved["favourites"].remove(url)
        star_text.set("\u2606 Favourite")
    else:
        saved["favourites"].append(url)
        star_text.set("\u2605 Unfavourite")
    write_saved()
    refresh()

# ---------- rating graph ----------
def load_graph():
    if not state["months"]:
        graph_status.set("Press Find games first.")
        return
    state["graph_run"] += 1
    run, user, kind = state["graph_run"], state["user"], speed.get().lower()
    count = {"Last 3 months": 3, "Last 12 months": 12}.get(period.get())
    months = state["months"][:count][::-1]  # oldest first
    state["points"] = []
    draw_graph()
    def work():
        points = []
        try:
            for number, url in enumerate(months, 1):
                if run != state["graph_run"]:
                    return
                graph_results.put((run, "progress", f"Loading month {number} of {len(months)}..."))
                for g in get_json(url)["games"]:
                    if g.get("time_class") != kind or g.get("rules") != "chess" or not g.get("rated"):
                        continue
                    side = "white" if g["white"]["username"].lower() == user else "black"
                    if g[side].get("rating"):
                        points.append((g["end_time"], g[side]["rating"]))
            graph_results.put((run, "done", sorted(points)))
        except Exception as e:
            graph_results.put((run, "error", f"Could not load the graph: {e}"))
    threading.Thread(target=work, daemon=True).start()

def nice_ticks(low, high, count=4):
    raw = max(high - low, 1) / count
    size = 10 ** math.floor(math.log10(raw))
    step = max(1, next(m * size for m in (1, 2, 2.5, 5, 10) if m * size >= raw))
    first = math.ceil(low / step)
    return [round(first * step + i * step) for i in range(int((high - first * step) / step) + 1)]

graph = {"job": None, "picture": None, "places": []}

def graph_resized(event=None):
    if graph["job"]:
        canvas.after_cancel(graph["job"])
    graph["job"] = canvas.after(60, draw_graph)

def draw_graph(event=None):
    graph["job"] = None
    canvas.delete("all")
    points = state["points"]
    graph["places"] = []
    width, height = canvas.winfo_width(), canvas.winfo_height()
    if width < 100 or height < 100:
        return
    if not points:
        canvas.create_text(width / 2, height / 2, text="Your rating over time will be drawn here.", fill=PALETTE["muted"], font=FONT)
        return
    ratings = [r for _, r in points]
    at = 4
    for title, value in (("Latest", f"{ratings[-1]:,}"), ("Highest", f"{max(ratings):,}"), ("Lowest", f"{min(ratings):,}"), ("Change", f"{ratings[-1] - ratings[0]:+,}")):
        canvas.create_text(at, 10, text=title, anchor="w", font=SMALL, fill=PALETTE["muted"])
        canvas.create_text(at, 34, text=value, anchor="w", font=display(20), fill=PALETTE["fg"])
        at += 118
    low, high = min(ratings), max(ratings)
    pad = max((high - low) * .08, 10); low, high = low - pad, high + pad
    left, right, top_edge, bottom = 48, width - 16, 72, height - 34
    def place(number, rating):
        x = left + (right - left) * (number / max(len(points) - 1, 1))
        return x, bottom - (bottom - top_edge) * ((rating - low) / (high - low))
    for value in nice_ticks(low, high):
        y = place(0, value)[1]
        canvas.create_line(left, y, right, y, fill=PALETTE["grid"])
        canvas.create_text(left - 10, y, text=f"{value:,}", fill=PALETTE["muted"], font=SMALL, anchor="e")
    graph["places"] = places = [place(n, r) for n, r in enumerate(ratings)]
    if len(points) > 1:
        graph["picture"] = area_picture([(x - left, y - top_edge) for x, y in places], int(right - left) + 1, int(bottom - top_edge) + 1, PALETTE["accent"])
        canvas.create_image(left, top_edge, image=graph["picture"], anchor="nw")
    x, y = places[-1] if len(points) > 1 else places[0]
    canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill=PALETTE["accent"], outline=PALETTE["panel"], width=2)
    marks = sorted({0, len(points) - 1} | ({len(points) // 3, 2 * len(points) // 3} if len(points) > 8 and width > 560 else set()))
    for n in marks:
        day = datetime.date.fromtimestamp(points[n][0]).strftime("%d/%m/%Y")
        canvas.create_text(places[n][0], height - 14, text=day, fill=PALETTE["muted"], font=SMALL, anchor="w" if n == 0 else "e" if n == len(points) - 1 else "center")

def graph_hover(event):
    canvas.delete("hover")
    places = graph["places"]
    if not places or event.y < 60 or len(places) != len(state["points"]):
        canvas.delete("tip")
        return
    span = (places[-1][0] - places[0][0]) or 1
    n = min(max(round((event.x - places[0][0]) / span * (len(places) - 1)), 0), len(places) - 1)
    (x, y), (stamp, rating) = places[n], state["points"][n]
    canvas.create_line(x, 72, x, canvas.winfo_height() - 34, fill=PALETTE["muted"], tags="hover")
    canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill=PALETTE["accent"], outline=PALETTE["panel"], width=2, tags="hover")
    tooltip(canvas, x, y, [f"Rating {rating:,}", datetime.date.fromtimestamp(stamp).strftime("%d/%m/%Y")])

def copy():
    root.clipboard_clear()
    root.clipboard_append(text.get("1.0", "end").strip())
    status.set("Copied.")

def save():
    if not state["pgn"]:
        status.set("Pick a game first.")
        return
    path = filedialog.asksaveasfilename(defaultextension=".pgn", initialfile="game.pgn")
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(state["pgn"])
        status.set("Saved.")

# ---------- window layout ----------
sidebar = ttk.Frame(root, style="Side.TFrame", width=204, padding=(12, 16, 12, 14))
sidebar.pack(side="left", fill="y"); sidebar.pack_propagate(False)
brand = ttk.Frame(sidebar, style="Side.TFrame"); brand.pack(fill="x", padx=4, pady=(0, 16))
ttk.Label(brand, image=ART["logo"], style="Brand.TLabel").pack(side="left")
ttk.Label(brand, text="ChessMate", style="Brand.TLabel").pack(side="left", padx=10)
side_foot = ttk.Frame(sidebar, style="Side.TFrame"); side_foot.pack(side="bottom", fill="x")

main = ttk.Frame(root, padding=(20, 16, 20, 8)); main.pack(side="left", fill="both", expand=True)
top = ttk.Frame(main); top.pack(fill="x")
page_title = tk.StringVar()
ttk.Label(top, textvariable=page_title, style="Title.TLabel").pack(side="left")
month = ttk.Combobox(top, state="readonly", width=9, style="Bg.TCombobox"); month.pack(side="right"); month.bind("<<ComboboxSelected>>", load_month)
button(top, "Find games", find, "accent", "bg").pack(side="right", padx=(8, 8))
name = ttk.Entry(top, width=18, style="Bg.TEntry", font=FONT); name.pack(side="right"); name.bind("<Return>", find)
ttk.Label(top, text="Username", style="Muted.TLabel").pack(side="right", padx=(12, 8))
status = tk.StringVar(value=load_error or "Type your Chess.com username.")
status_label = ttk.Label(main, textvariable=status, style="Muted.TLabel"); status_label.pack(fill="x", pady=(4, 12))
status_label.bind("<Configure>", lambda e: status_label.configure(wraplength=e.width - 4))

tabs = ttk.Notebook(main, style="NoTabs.TNotebook"); tabs.pack(fill="both", expand=True)
nav_buttons = {}; page_names = {}
def show_page(page):
    if str(tabs.select()) != str(page_names[page]):
        tabs.select(page_names[page])
    page_title.set(page)
    for label, entry in nav_buttons.items():
        entry.configure(style="navon.TButton" if label == page else "nav.TButton")
def register_page(label, page):
    page_names[label] = page
for _group in (("Games", "Analysis", "Notes"), ("Rating graph", "Statistics", "Openings", "Opponents", "Profile"), ("Openings practice", "Focus areas", "Training", "Game of month"), ("Settings",)):
    for _label in _group:
        nav_buttons[_label] = ttk.Button(sidebar, text=_label, style="nav.TButton", cursor="hand2", command=lambda page=_label: show_page(page))
        nav_buttons[_label].pack(fill="x", pady=(0, 2))
    if _group[0] != "Settings":
        themed(tk.Frame(sidebar, height=1), bg="border").pack(fill="x", padx=12, pady=7)
games_tab, notes_tab, graph_tab = ttk.Frame(tabs), ttk.Frame(tabs), ttk.Frame(tabs)
for _label, _page in (("Games", games_tab), ("Notes", notes_tab), ("Rating graph", graph_tab)):
    tabs.add(_page, text=_label); register_page(_label, _page)

# Games tab
record_card = card(games_tab, (16, 12))
record_view = themed(tk.Canvas(record_card, height=54, width=200, highlightthickness=0), bg="panel"); record_view.pack(fill="x")
record_view.bind("<Configure>", draw_record); REDRAW.append(draw_record)

moves_card = card(games_tab, side="bottom", pady=(0, 8))
moves_top = ttk.Frame(moves_card, style="Panel.TFrame"); moves_top.pack(fill="x", pady=(0, 6))
ttk.Label(moves_top, text="Notation", style="Head.TLabel").pack(side="left", padx=(4, 0))
star_text = tk.StringVar(value="\u2606 Favourite")
button(moves_top, "Copy", lambda: copy(), "accent").pack(side="right")
button(moves_top, "Save PGN", lambda: save()).pack(side="right", padx=8)
button(moves_top, command=toggle_favourite, textvariable=star_text).pack(side="right")
moves_box, text = text_box(moves_card, 5, MONO); moves_box.pack(fill="x")

list_card = card(games_tab, fill="both", expand=True)
options = ttk.Frame(list_card, style="Panel.TFrame"); options.pack(fill="x", pady=(0, 6))
show = ttk.Combobox(options, state="readonly", width=11, values=["All games", "Wins", "Losses", "Draws", "Favourites"])
order = ttk.Combobox(options, state="readonly", width=12, values=["Newest first", "Oldest first", "Wins first", "Losses first"])
for _label, _box in (("Show", show), ("Sort", order)):
    ttk.Label(options, text=_label, style="PanelMuted.TLabel").pack(side="left", padx=(4, 8))
    _box.current(0); _box.pack(side="left", padx=(0, 14)); _box.bind("<<ComboboxSelected>>", refresh)
counter = tk.StringVar()
ttk.Label(options, textvariable=counter, style="PanelMuted.TLabel").pack(side="right", padx=4)
games_holder, games_table = scrolled(list_card, lambda h: ttk.Treeview(h, columns=("Date", "Opponent", "You", "Colour", "Speed", "Opening", "Marks"), selectmode="none", height=5))
games_holder.pack(fill="both", expand=True)
for _name, _width in (("#0", 78), ("Date", 86), ("Opponent", 164), ("You", 52), ("Colour", 56), ("Speed", 56), ("Opening", 110), ("Marks", 48)):
    games_table.heading(_name, text={"#0": "Result", "Marks": "", "You": "Rating"}.get(_name, _name), anchor="w")
    games_table.column(_name, width=_width, minwidth=_width if _name != "Opening" else 80, stretch=_name == "Opening", anchor="w")
games_table.bind("<Button-1>", toggle_row); games_table.bind("<space>", toggle_row); games_table.bind("<Return>", toggle_row)
games_empty = ttk.Label(games_holder, style="PanelMuted.TLabel", justify="center")

# Notes tab
notes_card = card(notes_tab, 18, fill="both", expand=True, pady=(0, 8))
note_title = tk.StringVar()
notes_top = ttk.Frame(notes_card, style="Panel.TFrame"); notes_top.pack(fill="x", pady=(0, 10))
button(notes_top, command=toggle_favourite, textvariable=star_text).pack(side="right", anchor="n")
note_heading = ttk.Label(notes_top, textvariable=note_title, style="Head.TLabel", wraplength=560); note_heading.pack(side="left", anchor="w", padx=(4, 0))
ttk.Label(notes_card, text="Notes save automatically as you type.", style="PanelMuted.TLabel").pack(side="bottom", anchor="w", padx=4, pady=(10, 0))
themed(tk.Frame(notes_card, height=1), bg="border").pack(fill="x", padx=4, pady=(0, 8))
note_holder, note_box = text_box(notes_card, 10, ("Segoe UI", 11), undo=True); note_holder.pack(fill="both", expand=True)
note_box.bind("<<Modified>>", note_changed)

# Rating graph tab
graph_card = card(graph_tab, 18, fill="both", expand=True, pady=(0, 8))
controls = ttk.Frame(graph_card, style="Panel.TFrame"); controls.pack(fill="x", pady=(0, 16))
speed = ttk.Combobox(controls, state="readonly", width=8, values=["Rapid", "Blitz", "Bullet", "Daily"])
speed.current(0); speed.pack(side="left")
period = ttk.Combobox(controls, state="readonly", width=15, values=["Last 3 months", "Last 12 months", "All time"])
period.current(1); period.pack(side="left", padx=8)
button(controls, "Load graph", load_graph, "accent").pack(side="left")
graph_status = tk.StringVar(value="Find your games, then press Load graph.")
ttk.Label(controls, textvariable=graph_status, style="PanelMuted.TLabel").pack(side="left", padx=14)
canvas = themed(tk.Canvas(graph_card, highlightthickness=0, width=200, height=200), bg="panel"); canvas.pack(fill="both", expand=True)
canvas.bind("<Configure>", graph_resized); canvas.bind("<Motion>", graph_hover); canvas.bind("<Leave>", lambda e: canvas.delete("hover", "tip"))
REDRAW.append(draw_graph)

show_current(None); show_empty()

# ---------- improvement dashboard ----------
import calendar, collections
saved.setdefault("positions", []); saved.setdefault("gotm", {})
hist = {"user": "", "games": [], "busy": False}
hist_results = queue.Queue()

def parse(g):
    """One tidy record per game, or None if data is missing."""
    try:
        result, them, side = outcome(g)
        body = " ".join(re.split(r"\n\s*\n", g.get("pgn", ""))[1:])
        body = re.sub(r"\{[^}]*\}|\([^)]*\)|\d+\.+|1-0|0-1|1/2-1/2|\*", " ", body)
        moves = [m.rstrip("!?") for m in body.split()]
        me = g[side]
        other = g["black" if side == "white" else "white"]
        ending = other["result"] if result == "Won" else me["result"]
        return {"g": g, "result": result, "side": side, "opp": them["username"], "mine": me.get("rating"),
                "theirs": them.get("rating"), "moves": moves, "length": (len(moves) + 1) // 2,
                "end": g["end_time"], "day": datetime.date.fromtimestamp(g["end_time"]), "ending": ending,
                "speed": g.get("time_class", "?"), "opening": opening(g)}
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        return None

def records():
    games = hist["games"] if hist["user"] == state["user"] and hist["games"] else state["games"]
    return sorted(filter(None, map(parse, games)), key=lambda r: r["end"])

def score(rs):
    c = collections.Counter(r["result"] for r in rs)
    return c["Won"], c["Lost"], c["Draw"], (f"{c['Won'] / len(rs):.0%}" if rs else "-")

def load_history():
    if hist["busy"] or not state["months"]:
        status.set("Still loading." if hist["busy"] else "Press Find games first.")
        return
    hist["busy"] = True
    user, months = state["user"], list(state["months"])
    path = os.path.join(os.path.expanduser("~"), f"chess_history_{urllib.parse.quote(user, safe='')}.json")
    def work():
        try:
            try:
                with open(path, encoding="utf-8") as f:
                    cache = json.load(f)
            except (OSError, ValueError):
                cache = {}
            problem = ""
            for n, url in enumerate(months):  # newest first; recent months are refetched
                if n < 2 or url not in cache:
                    hist_results.put(("progress", user, f"Loading history: month {n + 1} of {len(months)}..."))
                    try:
                        cache[url] = get_json(url)["games"]
                    except Exception as e:
                        problem = f" Some months are missing ({e}). Press again to retry."
            with open(path, "w", encoding="utf-8") as f:
                json.dump(cache, f)
            hist_results.put(("done", user, ([g for u in months for g in cache.get(u, [])], problem)))
        except Exception as e:
            hist_results.put(("error", user, f"Could not load history: {e}"))
    threading.Thread(target=work, daemon=True).start()

def poll_history():
    while not hist_results.empty():
        kind, user, value = hist_results.get()
        if kind != "progress":
            hist["busy"] = False
        if user != state["user"]:
            continue
        if kind == "done":
            hist["user"], hist["games"] = user, value[0]
            status.set(f"{len(value[0])} games in your history.{value[1]}")
            update_dashboard()
        else:
            status.set(value)
    root.after(200, poll_history)

def table(parent, columns, double=None, height=8):
    holder, tree = scrolled(parent, lambda h: ttk.Treeview(h, columns=columns, show="headings", height=height))
    for c in columns:
        tree.heading(c, text=c, anchor="w")
        tree.column(c, width=90, anchor="w")
    holder.pack(fill="both", expand=True)
    tree.rows = {}
    if double:
        tree.bind("<Double-1>", lambda e: tree.focus() in tree.rows and double(tree.rows[tree.focus()]))
    TABLES.append(tree); tint_rows(tree)
    return tree

def fill(tree, rows):
    tree.delete(*tree.get_children())
    tree.rows = {}
    for values, item, tag in rows:
        iid = tree.insert("", "end", values=values, tags=(tag,) if tag else ())
        tree.rows[iid] = item

def put(box, lines):
    box.delete("1.0", "end")
    box.insert("1.0", "\n".join(lines))

def numbered(moves):
    return " ".join((f"{i // 2 + 1}. " if i % 2 == 0 else "") + m for i, m in enumerate(moves))

def start_fen(pgn):
    found = re.search(r'\[FEN "([^"]+)"\]', pgn or "")
    return found.group(1) if found else ""

def replay(moves, fen=""):
    """The board after these moves and the last move played, or (None, None) if they can't be followed."""
    try:
        board, last, ep = {}, None, None
        fields = (fen or "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w").split()
        for down, line in enumerate(fields[0].split("/")):
            file_ = 0
            for ch in line:
                if ch.isdigit():
                    file_ += int(ch)
                else:
                    board[(file_, 7 - down)] = ch; file_ += 1
        white = fields[1] == "w"
        for san in moves:
            last = san_to_uci(san, board, white, ep)
            x, y, tx, ty = ord(last[0]) - 97, int(last[1]) - 1, ord(last[2]) - 97, int(last[3]) - 1
            piece, taken = board.pop((x, y)), board.pop((tx, ty), None)
            if piece.upper() == "P" and x != tx and taken is None:
                board.pop((tx, y), None)
            if piece.upper() == "K" and abs(tx - x) == 2:
                board[(5 if tx > x else 3, y)] = board.pop((7 if tx > x else 0, y))
            board[(tx, ty)] = (last[4].upper() if white else last[4]) if len(last) > 4 else piece
            ep = (x, (y + ty) // 2) if piece.upper() == "P" and abs(ty - y) == 2 else None
            white = not white
        return board, last
    except (ValueError, KeyError, IndexError):
        return None, None

# ---------- legal moves ----------
def new_position():
    return {"board": replay([])[0], "white": True, "ep": None, "castle": "KQkq"}

def square_name(square):
    return f"{chr(97 + square[0])}{square[1] + 1}"

def attacked(board, square, by_white):
    """Can that side capture on this square?"""
    for (x, y), p in board.items():
        if p.isupper() != by_white:
            continue
        dx, dy, kind = square[0] - x, square[1] - y, p.upper()
        far = max(abs(dx), abs(dy))
        if kind == "N":
            if {abs(dx), abs(dy)} == {1, 2}: return True
        elif kind == "P":
            if abs(dx) == 1 and dy == (1 if by_white else -1): return True
        elif kind == "K":
            if far == 1: return True
        elif far and ((kind in "RQ" and 0 in (dx, dy)) or (kind in "BQ" and abs(dx) == abs(dy))):
            sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
            if all((x + sx * n, y + sy * n) not in board for n in range(1, far)): return True
    return False

def make_move(pos, uci):
    """The position after a move such as e2e4."""
    board, white = dict(pos["board"]), pos["white"]
    x, y, tx, ty = ord(uci[0]) - 97, int(uci[1]) - 1, ord(uci[2]) - 97, int(uci[3]) - 1
    piece = board.pop((x, y)); kind = piece.upper()
    if kind == "P" and (tx, ty) == pos["ep"]:
        board.pop((tx, y), None)
    if kind == "K" and abs(tx - x) == 2:
        board[(5 if tx > x else 3, y)] = board.pop((7 if tx > x else 0, y))
    board[(tx, ty)] = (uci[4].upper() if white else uci[4]) if len(uci) > 4 else piece
    gone = {(4, 0): "KQ", (4, 7): "kq", (7, 0): "K", (0, 0): "Q", (7, 7): "k", (0, 7): "q"}
    lost = gone.get((x, y), "") + gone.get((tx, ty), "")
    return {"board": board, "white": not white, "castle": "".join(c for c in pos["castle"] if c not in lost),
            "ep": (x, (y + ty) // 2) if kind == "P" and abs(ty - y) == 2 else None}

def legal_moves(pos):
    """Every legal move, written like e2e4 (or e7e8q)."""
    board, white, found = pos["board"], pos["white"], []
    ahead, home = (1, 1) if white else (-1, 6)
    for (x, y), p in board.items():
        if p.isupper() != white:
            continue
        kind, ends = p.upper(), []
        if kind == "P":
            if (x, y + ahead) not in board:
                ends.append((x, y + ahead))
                if y == home and (x, y + 2 * ahead) not in board: ends.append((x, y + 2 * ahead))
            ends += [(x + side, y + ahead) for side in (-1, 1) if (x + side, y + ahead) in board or (x + side, y + ahead) == pos["ep"]]
        elif kind in "NK":
            jumps = [(a, b) for a in range(-2, 3) for b in range(-2, 3) if (a * a + b * b == 5 if kind == "N" else 0 < a * a + b * b < 3)]
            ends = [(x + a, y + b) for a, b in jumps]
            rank = 0 if white else 7
            if kind == "K" and (x, y) == (4, rank) and not attacked(board, (4, rank), not white):
                for right, empty, passed, rook, to in (("K", (5, 6), 5, 7, 6), ("Q", (1, 2, 3), 3, 0, 2)):
                    if ((right if white else right.lower()) in pos["castle"] and board.get((rook, rank)) == ("R" if white else "r")
                            and not any((f, rank) in board for f in empty) and not attacked(board, (passed, rank), not white)):
                        ends.append((to, rank))
        else:
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                if (kind == "R" and a and b) or (kind == "B" and not (a and b)):
                    continue
                tx, ty = x + a, y + b
                while 0 <= tx < 8 and 0 <= ty < 8:
                    ends.append((tx, ty))
                    if (tx, ty) in board: break
                    tx, ty = tx + a, ty + b
        for end in ends:
            if not (0 <= end[0] < 8 and 0 <= end[1] < 8) or (end in board and board[end].isupper() == white):
                continue
            uci = square_name((x, y)) + square_name(end)
            after = make_move(pos, uci)["board"]
            king = next((q for q, piece in after.items() if piece == ("K" if white else "k")), None)
            if king and not attacked(after, king, not white):
                found += [uci + new for new in "qrbn"] if kind == "P" and end[1] in (0, 7) else [uci]
    return found

def draw_board(cv, board, ox, oy, cell, last=None, coordinates=True, flip=False):
    """Draw a position. The last move's two squares are highlighted."""
    lit = {(ord(last[i]) - 97, int(last[i + 1]) - 1) for i in (0, 2)} if last else set()
    for row in range(8):
        for col in range(8):
            x, y, sq = ox + col * cell, oy + row * cell, (7 - col, row) if flip else (col, 7 - row)
            light = (row + col) % 2 == 0  # h1 and a8 are light squares
            colour, other = (BOARD_LIGHT, BOARD_DARK) if light else (BOARD_DARK, BOARD_LIGHT)
            cv.create_rectangle(x, y, x + cell, y + cell, fill=mix(colour, BOARD_MARK, .55) if sq in lit else colour, outline="")
            if coordinates and col == 0:
                cv.create_text(x + 3, y + 2, text=str(sq[1] + 1), anchor="nw", font=("Segoe UI Semibold", -max(9, cell // 6)), fill=other)
            if coordinates and row == 7:
                cv.create_text(x + cell - 3, y + cell - 1, text="abcdefgh"[sq[0]], anchor="se", font=("Segoe UI Semibold", -max(9, cell // 6)), fill=other)
            p = board.get(sq)
            if p:
                key=("b" if p.islower() else "w")+p.upper()
                img=analysis["pieces"].get(key)
                if img:
                    factor=max(1,math.ceil(max(img.width(),img.height())/(cell*.95)))
                    shown=analysis.setdefault("scaled",{}).get((key,factor))
                    if shown is None:  # keep a reference, or Tk shows a blank square
                        shown=analysis["scaled"][(key,factor)]=img.subsample(factor,factor) if factor>1 else img
                    cv.create_image(x+cell/2+off_centre(shown),y+cell/2,image=shown)
                else:  # no picture found: draw the piece as a symbol
                    glyph={"K":"\u265a","Q":"\u265b","R":"\u265c","B":"\u265d","N":"\u265e","P":"\u265f"}[p.upper()]
                    ink,edge=("#262421","#e9e6dc") if p.islower() else ("#ffffff","#33312d")
                    font=("Segoe UI Symbol",-int(cell*.76))
                    for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
                        cv.create_text(x+cell/2+dx,y+cell/2+dy,text=glyph,font=font,fill=edge)
                    cv.create_text(x+cell/2,y+cell/2,text=glyph,font=font,fill=ink)

def popup(title, size):
    win = tk.Toplevel(root); win.title(title); win.geometry(size); themed(win, bg="bg")
    dress_window(win)
    body = ttk.Frame(win, padding=(16, 16, 16, 4)); body.pack(fill="both", expand=True)
    return win, body

def open_game(r):
    win, body = popup(f"Game against {r['opp']}", "760x520")
    fen = start_fen(r["g"].get("pgn"))
    row = card(body, 12, side="bottom")
    box = card(body, 16, fill="both", expand=True)
    board, last = replay(r["moves"], fen)
    if board:
        picture = themed(tk.Canvas(box, width=296, height=296, highlightthickness=0), bg="panel"); picture.pack(side="left", anchor="n", padx=(0, 16))
        draw_board(picture, board, 0, 0, 37, last)
    ttk.Label(box, text=f"{r['result']} against {r['opp']}", style="Hero.TLabel", wraplength=380).pack(anchor="w", padx=4)
    ttk.Label(box, text=f"{r['day']:%d/%m/%Y}, playing {r['side']}. {r['opening']}", style="PanelMuted.TLabel", wraplength=380).pack(anchor="w", padx=4, pady=(4, 10))
    holder, moves = text_box(box, 6, MONO); holder.pack(fill="both", expand=True); put(moves, [numbered(r["moves"]) or "No notation available."])
    ttk.Label(row, text="Move", style="Panel.TLabel").pack(side="left", padx=(4, 0))
    number = ttk.Entry(row, width=5, font=FONT); number.pack(side="left", padx=8)
    colour = ttk.Combobox(row, state="readonly", width=6, values=["White", "Black"]); colour.current(int(r["side"] == "black")); colour.pack(side="left")
    group = ttk.Combobox(row, width=18, values=["Mistake", "Difficult position", "Opening", "Tactic", "Endgame"]); group.set("Mistake"); group.pack(side="left", padx=8)
    told = tk.StringVar()
    def keep():
        try:
            ply = (int(number.get()) - 1) * 2 + (2 if colour.get() == "Black" else 1)
        except ValueError:
            ply = 0
        if not 0 < ply <= len(r["moves"]):
            told.set("That move isn't in this game."); status.set("Enter a move number that exists in this game.")
            return
        saved["positions"].append({"url": r["g"].get("url", ""), "title": f"{r['day']} vs {r['opp']}, after {number.get()} ({colour.get()})",
                                   "moves": numbered(r["moves"][:ply]), "category": group.get(), "note": "", "visits": 0, **({"fen": fen} if fen else {})})
        write_saved(); show_positions(); told.set("Saved to Training."); status.set("Position saved to Training.")
    button(row, "Save position", keep, "accent").pack(side="left")
    ttk.Label(row, textvariable=told, style="PanelMuted.TLabel").pack(side="left", padx=12)
    dress_dropdowns(win)

def open_opponent(opp):
    win, body = popup(f"Games against {opp}", "700x460")
    rs = [r for r in records() if r["opp"].lower() == opp.lower()][::-1]
    box = card(body, 14, fill="both", expand=True)
    ttk.Label(box, text=f"Games against {opp}", style="Hero.TLabel").pack(anchor="w", padx=4)
    ttk.Label(box, text="Double-click a game to open it.", style="PanelMuted.TLabel").pack(anchor="w", padx=4, pady=(4, 10))
    t = table(box, ("Date", "Result", "Colour", "Time", "Opening"), open_game)
    t.column("Opening", width=240)
    fill(t, [((f"{r['day']:%d/%m/%Y}", r["result"], r["side"].title(), r["speed"].title(), r["opening"]), r, "") for r in rs])

def make_tab(title):
    frame = ttk.Frame(tabs); tabs.add(frame, text=title)
    register_page(title, frame)
    return frame

opp_tab, open_tab, prof_tab = make_tab("Opponents"), make_tab("Openings"), make_tab("Profile")
stat_tab, pick_tab, train_tab, focus_tab = make_tab("Statistics"), make_tab("Game of month"), make_tab("Training"), make_tab("Focus areas")
button(side_foot, "Load full history", load_history, "quiet", "side").pack(fill="x")
button(side_foot, "Refresh dashboard", lambda: update_dashboard(), "quiet", "side").pack(fill="x", pady=6)
scope = tk.StringVar(); ttk.Label(side_foot, textvariable=scope, style="Side.TLabel", wraplength=172).pack(anchor="w", padx=4)

opp_card = card(opp_tab, fill="both", expand=True, pady=(0, 8))
ttk.Label(opp_card, text="Double-click an opponent to see your games together.", style="PanelMuted.TLabel").pack(anchor="w", padx=4, pady=(0, 8))
opp_table = table(opp_card, ("Opponent", "Played", "Won", "Lost", "Drawn", "Avg rating"), open_opponent)
opp_table.column("Opponent", width=220)
open_card = card(open_tab, fill="both", expand=True, pady=(0, 8))
ttk.Label(open_card, text="Shaded green at 60% wins or more, red at 35% or less, once you have 5 games.", style="PanelMuted.TLabel").pack(anchor="w", padx=4, pady=(0, 8))
open_table = table(open_card, ("Opening", "Colour", "Played", "Win rate", "Usual start"))
for _name, _width in (("Opening", 250), ("Colour", 66), ("Played", 62), ("Win rate", 70), ("Usual start", 190)):
    open_table.column(_name, width=_width)

def month_games():
    return [r for r in records() if f"{r['day']:%Y-%m}" == dash_month.get()]

stats_page = {"rs": [], "mine": []}
ENDINGS = {"checkmated": "checkmate", "resigned": "resignation", "timeout": "timeout", "abandoned": "abandonment", "agreed": "agreement", "repetition": "repetition",
           "stalemate": "stalemate", "insufficient": "insufficient material", "timevsinsufficient": "timeout with too little material", "50move": "the 50-move rule"}
WHO = {"Won": "win", "Draw": "draw", "Lost": "loss"}

def show_month(event=None):
    stats_page["rs"], stats_page["mine"] = records(), month_games()
    stat_sheet.render()
    show_pick()

def draw_stats(s, width):
    rs, mine, cv, gap = stats_page["rs"], stats_page["mine"], s.cv, 12
    if not rs:
        s.card(0, 0, width, 120)
        s.text(width / 2, 60, "Find your games first, then your statistics appear here.", ink="muted", anchor="center")
        return 130
    best, run = {"Won": 0, "Lost": 0}, [None, 0]
    for r in rs:
        run = [r["result"], run[1] + 1 if r["result"] == run[0] else 1]
        if run[0] in best:
            best[run[0]] = max(best[run[0]], run[1])
    tile = (width - 3 * gap) / 4
    for i, (value, label) in enumerate(((f"{len(mine)}", "games this month"), (score(mine)[3], "won this month"),
                                        (f"{best['Won']}", "longest winning streak"), (f"{best['Lost']}", "longest losing streak"))):
        x = i * (tile + gap)
        s.card(x, 0, x + tile, 84)
        s.text(x + 16, 12, value, 24); s.text(x + 16, 54, label, ink="muted", font=SMALL, width=tile - 24)
    y = 96
    # the month as a calendar, darker for busier days
    half, top = min(330, width * .46), y
    ends = collections.Counter((r["result"], r["ending"]) for r in rs).most_common(8)
    weeks = len(calendar.monthcalendar(mine[0]["day"].year, mine[0]["day"].month)) if mine else 0
    tall = max(84 + 34 * weeks, 54 + 28 * len(ends))
    s.card(0, top, half, top + tall)
    if mine:
        year, number = mine[0]["day"].year, mine[0]["day"].month
        days = collections.Counter(r["day"].day for r in mine)
        s.text(16, top + 14, f"{calendar.month_name[number]} {year}", 14)
        cell, most = (half - 32) / 7, max(days.values())
        for i, d in enumerate(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")):
            s.text(16 + cell * (i + .5), top + 56, d, ink="muted", anchor="center", font=SMALL)
        for w, week in enumerate(calendar.monthcalendar(year, number)):
            for i, d in enumerate(week):
                if not d:
                    continue
                x0, y0, n = 16 + cell * i, top + 70 + w * 34, days[d]
                heat = .25 + .75 * n / max(most, 3) if n else 0
                tag = f"day{d}"
                rounded_box(cv, x0 + 1, y0 + 1, x0 + cell - 2, y0 + 31, 5, fill=mix(PALETTE["panel_alt"], PALETTE["accent"], heat) if n else mix(PALETTE["panel"], PALETTE["panel_alt"], .5), outline="", tags=tag)
                cv.create_text(x0 + cell / 2, y0 + 16, text=str(d), font=("Segoe UI Semibold", 9) if n else SMALL, fill=PALETTE["on_accent"] if heat > .6 else PALETTE["fg"] if n else PALETTE["muted"], tags=tag)
                played = [r["result"] for r in mine if r["day"].day == d]
                s.hint(tag, [f"{d} {calendar.month_name[number]}", f"{n} game{'' if n == 1 else 's'}" + (f": {played.count('Won')} won, {played.count('Draw')} drawn, {played.count('Lost')} lost" if n else "")])
    # how games end
    left = half + gap
    s.card(left, top, width, top + tall)
    s.text(left + 16, top + 14, "How games end", 14)
    names = min(210, (width - left) * .5)
    for i, ((res, end), n) in enumerate(ends):
        y0 = top + 56 + i * 28
        s.text(left + 16, y0, f"{res if res != 'Draw' else 'Drew'} by {ENDINGS.get(end, end)}", anchor="w")
        room = width - left - names - 70
        cv.create_rectangle(left + 16 + names, y0 - 5, left + 16 + names + max(3, room * n / ends[0][1]), y0 + 5, fill=PALETTE[WHO[res]], outline="")
        s.text(width - 16, y0, f"{n}", anchor="e")
    y = top + tall + gap
    # three short lists; click a game to open it
    wins = [r for r in rs if r["result"] == "Won" and r["moves"]]
    upsets = [r for r in wins if r["mine"] and r["theirs"] and r["theirs"] > r["mine"]]
    third = (width - 2 * gap) / 3
    for i, (title, items) in enumerate((("Shortest wins", sorted(wins, key=lambda r: r["length"])[:5]),
                                        ("Longest games", sorted(rs, key=lambda r: -r["length"])[:5]),
                                        ("Best wins against higher rated", sorted(upsets, key=lambda r: -r["theirs"])[:5]))):
        x = i * (third + gap)
        s.card(x, y, x + third, y + 268)
        s.text(x + 16, y + 14, title, 12, width=third - 28)
        for n, r in enumerate(items):
            y0, tag = y + 58 + n * 41, f"game{i}_{n}"
            cv.create_rectangle(x + 8, y0 - 4, x + third - 8, y0 + 35, fill=PALETTE["panel"], outline="", tags=tag)
            s.text(x + 16, y0, f"{r['opp']} ({r['theirs'] or '?'})", tags=tag)
            s.text(x + 16, y0 + 17, f"{r['day']:%d/%m/%Y}, {r['length']} moves", ink="muted", font=SMALL, tags=tag)
            s.click(tag, lambda r=r: open_game(r))
        if not items:
            s.text(x + 16, y + 58, "None yet.", ink="muted")
    y += 268 + gap
    pieces = {"K": "king", "Q": "queen", "R": "rook", "B": "bishop", "N": "knight", "O": "castling"}
    mates = collections.Counter((r["result"], pieces.get(r["moves"][-1][0], "pawn")) for r in rs if r["moves"] and r["moves"][-1].endswith("#")).most_common()
    tall = 60 + max(len(mates), 1) * 28
    s.card(0, y, width, y + tall)
    s.text(16, y + 14, "Piece that gave checkmate", 14)
    for i, ((res, piece), n) in enumerate(mates):
        y0 = y + 56 + i * 28
        s.text(16, y0, f"{'Your' if res == 'Won' else 'Their'} {piece}", anchor="w")
        cv.create_rectangle(140, y0 - 5, 140 + max(3, (width - 200) * n / mates[0][1]), y0 + 5, fill=PALETTE[WHO.get(res, "draw")], outline="")
        s.text(width - 16, y0, f"{n}", anchor="e")
    if not mates:
        s.text(16, y + 48, "No checkmates yet.", ink="muted")
    return y + tall + 10

row = ttk.Frame(stat_tab); row.pack(fill="x", pady=(0, 10))
ttk.Label(row, text="Month", style="Muted.TLabel").pack(side="left", padx=(0, 8))
dash_month = ttk.Combobox(row, state="readonly", width=10, style="Bg.TCombobox"); dash_month.pack(side="left")
stat_sheet = Sheet(stat_tab, draw_stats)

def auto_pick(mine):
    def value(r):
        gap = (r["theirs"] or 0) - (r["mine"] or 0) if r["theirs"] and r["mine"] else 0
        return ({"Won": 300, "Draw": 100, "Lost": 0}[r["result"]] + gap + (100 if r["moves"] and r["moves"][-1].endswith("#") else 0), r["end"])
    r = max(mine, key=value)
    why = [f"you {r['result'].lower()}"]
    if r["theirs"] and r["mine"]:
        why.append(f"rating gap {r['theirs'] - r['mine']:+}")
    if r["moves"] and r["moves"][-1].endswith("#"):
        why.append("it ended in checkmate")
    return r, "Picked automatically: " + ", ".join(why) + "."

def show_pick():
    mine = month_games()
    pick_board.delete("all")
    if not mine:
        pick_name.set("No games for this month yet."); pick_facts.set(""); pick_why.set(""); put(pick_box, [])
        pick_board.pack_forget()
        return
    chosen = saved["gotm"].get(f"{state['user']}|{dash_month.get()}")
    r, why = next(((r, "You chose this game.") for r in mine if r["g"].get("url") == chosen), None) or auto_pick(mine)
    pick_name.set(f"{r['result']} against {r['opp']}")
    pick_facts.set(f"{r['day']:%d/%m/%Y}, playing {r['side']}. {r['opening']}")
    pick_why.set(why); put(pick_box, [numbered(r["moves"])])
    board, last = replay(r["moves"], start_fen(r["g"].get("pgn")))
    if board:
        pick_board.pack(side="left", anchor="n", padx=(0, 20), before=pick_side)
        draw_board(pick_board, board, 0, 0, 46, last)
    else:
        pick_board.pack_forget()

def choose_pick():
    if state["current"] is None:
        status.set("Click a game on the Games tab first.")
        return
    g = state["games"][state["current"]]
    r = parse(g)
    if r and g.get("url"):
        key = f"{r['day']:%Y-%m}"
        saved["gotm"][f"{state['user']}|{key}"] = g["url"]
        write_saved(); dash_month.set(key); show_month()

def reset_pick():
    saved["gotm"].pop(f"{state['user']}|{dash_month.get()}", None)
    write_saved(); show_pick()

row = ttk.Frame(pick_tab); row.pack(fill="x", pady=(0, 10))
ttk.Label(row, text="Shows the month chosen on Statistics.", style="Muted.TLabel").pack(side="left")
button(row, "Use my clicked game", choose_pick, "accent", "bg").pack(side="right")
button(row, "Automatic", reset_pick, "quiet", "bg").pack(side="right", padx=8)
pick_card = card(pick_tab, 20, fill="both", expand=True, pady=(0, 8))
pick_board = themed(tk.Canvas(pick_card, width=368, height=368, highlightthickness=0), bg="panel")
pick_side = ttk.Frame(pick_card, style="Panel.TFrame"); pick_side.pack(side="left", fill="both", expand=True)
pick_name, pick_facts, pick_why = tk.StringVar(), tk.StringVar(), tk.StringVar()
for _var, _style, _gap in ((pick_name, "Hero.TLabel", (0, 4)), (pick_facts, "Panel.TLabel", (0, 4)), (pick_why, "PanelMuted.TLabel", (0, 14))):
    ttk.Label(pick_side, textvariable=_var, style=_style, wraplength=300).pack(anchor="w", padx=4, pady=_gap)
pick_holder, pick_box = text_box(pick_side, 8, MONO); pick_holder.pack(fill="both", expand=True)
dash_month.bind("<<ComboboxSelected>>", show_month)

# Training centre
train_card = card(train_tab, fill="both", expand=True)
row = ttk.Frame(train_card, style="Panel.TFrame"); row.pack(fill="x", pady=(0, 6))
ttk.Label(row, text="Category", style="PanelMuted.TLabel").pack(side="left", padx=(4, 8))
filter_group = ttk.Combobox(row, state="readonly", width=20); filter_group.set("All"); filter_group.pack(side="left")
pos_table = table(train_card, ("Position", "Category", "Visits"), height=4)
pos_table.column("Position", width=360)
pos_card = card(train_tab, 16, pady=(0, 8))
pos_board = themed(tk.Canvas(pos_card, width=264, height=264, highlightthickness=0), bg="panel")
pos_side = ttk.Frame(pos_card, style="Panel.TFrame"); pos_side.pack(side="left", fill="both", expand=True)
pos_buttons = ttk.Frame(pos_side, style="Panel.TFrame"); pos_buttons.pack(side="bottom", fill="x", pady=(8, 0))
ttk.Label(pos_side, text="Moves", style="Head.TLabel").pack(anchor="w", padx=4)
pos_holder, pos_box = text_box(pos_side, 4, MONO); pos_holder.pack(fill="x", pady=(2, 10))
ttk.Label(pos_side, text="Your explanation", style="Head.TLabel").pack(anchor="w", padx=4)
note_frame, pos_note = text_box(pos_side, 4); note_frame.pack(fill="both", expand=True, pady=(2, 0))
opened = {"p": None}

def show_positions(event=None):
    opened["p"] = None
    pos_board.pack_forget()
    put(pos_box, ["Double-click a saved position to study it. To save one, open a game from Opponents or Statistics and press Save position."]); put(pos_note, [])
    filter_group["values"] = ["All"] + sorted({p["category"] for p in saved["positions"]})
    fill(pos_table, [((p["title"], p["category"], p["visits"]), p, "") for p in saved["positions"] if filter_group.get() in ("All", p["category"])])

def review(event=None):
    p = pos_table.rows.get(pos_table.focus())
    if p:
        p["visits"] += 1; write_saved(); opened["p"] = p
        put(pos_box, [p["moves"]]); put(pos_note, [p["note"]])
        pos_table.set(pos_table.focus(), "Visits", p["visits"])
        board, last = replay([m for m in p["moves"].split() if not re.fullmatch(r"\d+\.", m)], p.get("fen", ""))
        pos_board.delete("all")
        if board:
            draw_board(pos_board, board, 0, 0, 33, last)
            pos_board.pack(side="left", anchor="n", padx=(0, 16), before=pos_side)
        else:
            pos_board.pack_forget()

def save_note():
    if opened["p"]:
        opened["p"]["note"] = pos_note.get("1.0", "end-1c"); write_saved(); status.set("Explanation saved.")

def remove_position():
    if opened["p"] in saved["positions"]:
        saved["positions"].remove(opened["p"]); write_saved(); show_positions()

button(pos_buttons, "Save explanation", save_note, "accent").pack(side="right")
button(pos_buttons, "Delete", remove_position).pack(side="right", padx=8)
button(row, "Open clicked game", lambda: state["current"] is not None and parse(state["games"][state["current"]]) and open_game(parse(state["games"][state["current"]]))).pack(side="right")
filter_group.bind("<<ComboboxSelected>>", show_positions)
pos_table.bind("<Double-1>", review)

def draw_profile(s, width):
    rs, gap = records(), 12
    s.text(2, 0, "Estimates from moves and results only, with no engine. Treat them as hints.", ink="muted")
    std = [r for r in rs if r["g"].get("rules", "chess") == "chess" and r["moves"]]
    mine = [m for r in std for m in r["moves"][r["side"] == "black"::2]]
    y, half = 32, (width - gap) / 2
    if len(std) >= 20 and mine:
        sharp = sum("x" in m or "+" in m or "#" in m for m in mine) / len(mine)
        short = sum(r["length"] <= 30 for r in std) / len(std)
        for x, title, value, detail in ((0, "Style", "Leans aggressive" if sharp > .27 else "Leans positional" if sharp < .21 else "Balanced", f"{sharp:.0%} of your moves capture or check"),
                                        (half + gap, "Positions", "Tends to be tactical" if short > .4 else "Longer and quieter" if short < .2 else "A mix", f"{short:.0%} of games end by move 30")):
            s.card(x, y, x + half, y + 112)
            s.text(x + 18, y + 14, title, ink="muted"); s.text(x + 18, y + 38, value, 18, width=half - 30); s.text(x + 18, y + 78, detail, ink="muted", font=SMALL)
        y += 112 + gap
    else:
        s.card(0, y, width, y + 60)
        s.text(18, y + 30, "Style needs at least 20 standard games.", anchor="w")
        y += 60 + gap
    for title, key, values in (("By colour", "side", ("white", "black")), ("By time control", "speed", sorted({r["speed"] for r in rs}))):
        tall = 58 + max(len(values), 1) * 62
        s.card(0, y, width, y + tall)
        s.text(18, y + 16, title, 14)
        for i, v in enumerate(values):
            won, lost, drawn, rate = score([r for r in rs if r[key] == v])
            y0 = y + 60 + i * 62
            s.text(18, y0 - 6, v.title()); s.text(18, y0 + 13, f"{won + lost + drawn} games", ink="muted", font=SMALL)
            s.text(132, y0 + 6, rate, 18, anchor="w")
            share_bar(s.cv, 210, y0, width - 228, (won, drawn, lost))
        y += tall + gap
    s.text(2, y, "Material ahead or behind isn't measured: that needs every board replayed.", ink="muted", font=SMALL, width=width)
    return y + 30

def focus(rs):
    """Patterns in lost games: (figure, what it is, what to do). A plain message if there's nothing to show."""
    losses = [r for r in rs if r["result"] == "Lost"]
    if len(losses) < 5:
        return "Need at least 5 losses to look for patterns."
    def share(test):
        return sum(map(test, losses)) / len(losses)
    found = []
    for value, limit, what, advice in (
            (share(lambda r: r["ending"] == "timeout"), .2, "of losses were on time", "Practise clock management."),
            (share(lambda r: r["length"] <= 25), .25, "of losses ended by move 25", "Review opening safety."),
            (share(lambda r: r["ending"] == "checkmated"), .35, "of losses were checkmate", "Check king threats before moving."),
            (share(lambda r: not any(m.startswith("O-O") for m in r["moves"][r["side"] == "black"::2])), .4, "of losses had no castling", "Consider castling earlier."),
            (share(lambda r: any(m.startswith("Q") for m in r["moves"][r["side"] == "black"::2][:5])), .3, "of losses had a queen move in your first five", "Develop minor pieces first.")):
        if value >= limit:
            found.append((value, what, advice))
    groups = collections.defaultdict(list)
    for r in rs:
        groups[(r["opening"], r["side"])].append(r)
    weak = [(score(v)[0] / len(v), k, len(v)) for k, v in groups.items() if len(v) >= 5 and score(v)[0] / len(v) <= .35]
    found += [(rate, f"wins with {o} as {side}, over {n} games", "Review this opening.") for rate, (o, side), n in sorted(weak)[:5]]
    return found or "No strong pattern stands out."

def draw_focus(s, width):
    s.text(2, 0, "Patterns worth checking. Blunders and missed tactics need the engine, on the Analysis page.", ink="muted", width=width)
    y, found = 32, focus(records())
    if isinstance(found, str):
        s.card(0, y, width, y + 80)
        s.text(width / 2, y + 40, found, ink="muted", anchor="center")
        return y + 90
    for value, what, advice in found:
        s.card(0, y, width, y + 78)
        s.text(20, y + 39, f"{value:.0%}", 24, anchor="w")
        s.text(116, y + 28, what, anchor="w", font=("Segoe UI Semibold", 11)); s.text(116, y + 50, advice, ink="muted", anchor="w")
        y += 90
    return y

prof_sheet = Sheet(prof_tab, draw_profile)
focus_sheet = Sheet(focus_tab, draw_focus)

def update_dashboard():
    rs = records()
    scope.set(f"Dashboard uses {len(rs)} games " + ("(full history)" if hist["user"] == state["user"] and hist["games"] else "(this month only)"))
    opps = collections.defaultdict(list)
    for r in rs:
        opps[r["opp"].lower()].append(r)
    rows = []
    for v in sorted(opps.values(), key=len, reverse=True):
        rated = [r["theirs"] for r in v if r["theirs"]]
        rows.append(((v[0]["opp"], len(v), *score(v)[:3], round(sum(rated) / len(rated)) if rated else "?"), v[0]["opp"], ""))
    fill(opp_table, rows)
    groups = collections.defaultdict(list)
    for r in rs:
        groups[(r["opening"], r["side"])].append(r)
    rows = []
    for (name_, side), v in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        rate = score(v)[0] / len(v)
        usual = collections.Counter(numbered(r["moves"][:4]) for r in v).most_common(1)[0][0]
        rows.append(((name_, side.title(), len(v), score(v)[3], usual), None, "" if len(v) < 5 else "good" if rate >= .6 else "bad" if rate <= .35 else ""))
    fill(open_table, rows)
    prof_sheet.render(); focus_sheet.render()
    months = sorted({f"{r['day']:%Y-%m}" for r in rs}, reverse=True)
    dash_month["values"] = months
    if dash_month.get() not in months:
        dash_month.set(months[0] if months else "")
    show_month(); show_positions(); count_my_openings()

# ---------- Stockfish analysis ----------
def find_engine():
    """Any Stockfish for Windows, beside the app or in a folder whose name starts with stockfish."""
    here = glob.escape(os.path.dirname(os.path.abspath(__file__)))
    return next((path for place in (("stockfish*.exe",), ("stockfish*", "**", "stockfish*.exe"))
                 for path in sorted(glob.glob(os.path.join(here, *place), recursive=True)) if os.path.isfile(path)), "")
ANALYSIS_ENGINE = find_engine()
ANALYSIS_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stockfish_analysis.log")
analysis_logger = logging.getLogger("chess.analysis")
analysis_logger.setLevel(logging.INFO)
if not analysis_logger.handlers:
    _analysis_handler=logging.FileHandler(ANALYSIS_LOG,encoding="utf-8")
    _analysis_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    analysis_logger.addHandler(_analysis_handler)
analysis_results = queue.Queue()
analysis = {"run": 0, "items": [], "index": 0, "icons": {}, "pieces": {}, "busy": False, "game": None, "moves": [], "settings": {}}
PIECES = {"K":"♔", "Q":"♕", "R":"♖", "B":"♗", "N":"♘", "P":"♙", "k":"♚", "q":"♛", "r":"♜", "b":"♝", "n":"♞", "p":"♟"}

def leaves_king_attacked(board, start, end, white):
    b=dict(board); b[end]=b.pop(start)
    king=next((q for q,p in b.items() if p==("K" if white else "k")),None)
    if king is None: return False
    for (x,y),p in b.items():
        if p.isupper()==white: continue
        dx,dy=king[0]-x,king[1]-y; adx,ady=abs(dx),abs(dy); kind=p.upper()
        if kind=="N" and (adx,ady) in ((1,2),(2,1)): return True
        if kind=="P" and adx==1 and dy==(-1 if white else 1): return True
        if kind=="K" and max(adx,ady)==1: return True
        if (kind in "RQ" and (dx==0 or dy==0)) or (kind in "BQ" and adx==ady):
            sx,sy=(dx>0)-(dx<0),(dy>0)-(dy<0); q=(x+sx,y+sy)
            while q!=king and q not in b: q=(q[0]+sx,q[1]+sy)
            if q==king: return True
    return False

def san_to_uci(san, board, white, ep_target=None):
    """Resolve ordinary PGN SAN against the current board (legal games)."""
    s = re.sub(r"[+#?!]+$", "", san).replace("0-0-0", "O-O-O").replace("0-0", "O-O")
    if s in ("O-O", "O-O-O"):
        rank = 0 if white else 7
        return f"{chr(97 + (4 if s == 'O-O' else 4))}{rank+1}{chr(97 + (6 if s == 'O-O' else 2))}{rank+1}"
    promo = ""
    m = re.search(r"=([QRBN])$", s)
    if m: promo = m.group(1).lower(); s = s[:m.start()]
    target = s[-2:]
    if not re.fullmatch(r"[a-h][1-8]", target): raise ValueError(f"Unsupported move: {san}")
    tx, ty = ord(target[0])-97, int(target[1])-1
    piece = s[0] if s[0] in "KQRBN" else "P"
    hint = re.sub(r"[x-]", "", s[1:-2] if piece != "P" else s[:-2])
    candidates = []
    for (x,y), p in board.items():
        if p.isupper() != white or p.upper() != piece: continue
        dx,dy=tx-x,ty-y; adx,ady=abs(dx),abs(dy)
        if piece == "P": ok = (dy == (1 if white else -1) and adx == 1 and ((tx,ty) in board or (tx,ty)==ep_target)) if "x" in s else (dx == 0 and dy == (1 if white else -1) and (tx,ty) not in board) or (dx == 0 and dy == (2 if white else -2) and y == (1 if white else 6) and (x,y+(1 if white else -1)) not in board and (tx,ty) not in board)
        elif piece == "N": ok = (adx,ady) in ((1,2),(2,1))
        elif piece == "K": ok = max(adx,ady)==1
        else:
            ok = (piece=="R" and (dx==0 or dy==0)) or (piece=="B" and adx==ady) or (piece=="Q" and (dx==0 or dy==0 or adx==ady))
            if ok and piece != "N":
                stepx=(dx>0)-(dx<0); stepy=(dy>0)-(dy<0); xx,yy=x+stepx,y+stepy
                while (xx,yy)!=(tx,ty):
                    if (xx,yy) in board: ok=False; break
                    xx+=stepx; yy+=stepy
        if ok and all(c in (chr(97+x), str(y+1)) for c in hint): candidates.append((x,y))
    if len(candidates)>1: candidates=[c for c in candidates if not leaves_king_attacked(board,c,(tx,ty),white)]
    if len(candidates)!=1: raise ValueError(f"Could not resolve {san}")
    x,y=candidates[0]
    return f"{chr(97+x)}{y+1}{target}{promo}"

def analysis_game():
    selected = sorted(state["selected"])
    if not selected:
        analysis_status.set("Select one game on the Games tab first."); return
    g = state["games"][selected[-1]]
    analysis["game"] = g
    body = " ".join(re.split(r"\n\s*\n", g.get("pgn", ""))[1:])
    body = re.sub(r"\{[^}]*\}|;[^\n]*|\([^)]*\)|\$\d+|\d+\.(\.\.)?", " ", body)
    sans = [x for x in body.split() if not re.match(r"^(\d+\.|1-0$|0-1$|1/2-1/2$|\*$)", x)]
    try:
        settings={"ms":max(100,min(60000,int(analysis_time.get())*1000)),"depth":max(1,min(99,int(analysis_depth.get()))),"threads":max(1,min(64,int(analysis_threads.get()))),"hash":max(1,min(4096,int(analysis_hash.get())))}
    except ValueError:
        analysis_status.set("Enter whole-number analysis settings."); return
    analysis["settings"]=settings
    analysis["run"] += 1; run=analysis["run"]; analysis["busy"]=True
    analysis_status.set(f"Stockfish: up to {settings['ms']/1000:g}s/position, depth limit {settings['depth']}...")
    def work():
        fen_match=re.search(r'\[FEN "([^"]+)"\]',g.get("pgn","")); fen=fen_match.group(1) if fen_match else ""
        placement=fen.split()[0] if fen else "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"
        board={}
        try:
            for rank,row in enumerate(placement.split("/")):
                file_=0
                for ch in row:
                    if ch.isdigit(): file_+=int(ch)
                    else: board[(file_,7-rank)]=ch; file_+=1
        except Exception as e:
            analysis_results.put((run,"error",f"Invalid PGN FEN: {e}")); return
        white=(fen.split()[1]=="w") if fen and len(fen.split())>1 else True
        initial_white=white
        initial_position=("position fen "+fen) if fen else "position startpos"
        moves=[]; ep_target=None; frames=[(dict(board),"Start",None)]; proc=None
        try:
            if not os.path.isfile(ANALYSIS_ENGINE): raise FileNotFoundError("No Stockfish found. Unzip it from stockfishchess.org beside the app, then restart.")
            for san in sans:
                u=san_to_uci(san,board,white,ep_target); x,y=ord(u[0])-97,int(u[1])-1; tx,ty=ord(u[2])-97,int(u[3])-1; p=board.pop((x,y)); captured=board.pop((tx,ty),None)
                if p.upper()=="P" and x!=tx and captured is None: board.pop((tx,ty-(1 if white else -1)),None)
                if p.upper()=="K" and abs(tx-x)==2:
                    rook_from=(7 if tx>x else 0,y); rook_to=(5 if tx>x else 3,y); board[rook_to]=board.pop(rook_from)
                if len(u)>4: p=u[4].upper() if white else u[4]
                board[(tx,ty)]=p; moves.append(u); ep_target=(x,(y+ty)//2) if p.upper()=="P" and abs(ty-y)==2 else None; white=not white; frames.append((dict(board),san,u))
            proc=subprocess.Popen([ANALYSIS_ENGINE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
            def command(s): proc.stdin.write(s+"\n"); proc.stdin.flush()
            analysis_logger.info("start run=%s exe=%s settings=%s plies=%d",run,ANALYSIS_ENGINE,settings,len(moves))
            command("uci"); engine_name="Unknown"
            while True:
                line=proc.stdout.readline()
                if line.startswith("id name "): engine_name=line[8:].strip()
                if "uciok" in line: break
                if not line: raise RuntimeError("Stockfish closed unexpectedly.")
            command(f"setoption name Threads value {settings['threads']}"); command(f"setoption name Hash value {settings['hash']}"); command("setoption name MultiPV value 3")
            command("isready")
            while True:
                line=proc.stdout.readline()
                if not line: raise RuntimeError("Stockfish did not acknowledge ready.")
                if "readyok" in line: break
            analysis_logger.info("engine ready name=%s",engine_name)
            data=[]
            started=time.monotonic()
            for i in range(len(frames)):
                if run != analysis["run"]: return
                analysis_results.put((run,"progress",f"{engine_name}: position {i+1}/{len(frames)}; time ≤{settings['ms']/1000:g}s, depth ≤{settings['depth']}..."))
                command(initial_position + (" moves " + " ".join(moves[:i]) if i else "")); command(f"go movetime {settings['ms']} depth {settings['depth']}")
                by_depth={}; best="—"
                while True:
                    line=proc.stdout.readline()
                    if not line: raise RuntimeError("Stockfish closed during analysis.")
                    if line.startswith("info ") and " score " in line and "bound" not in line:
                        bits=line.split()
                        try:
                            d=int(bits[bits.index("depth")+1]); mpv=int(bits[bits.index("multipv")+1]) if "multipv" in bits else 1; at=bits.index("score")
                            pv=bits[bits.index("pv")+1] if "pv" in bits else None
                            by_depth.setdefault(d,{})[mpv]=(bits[at+1],int(bits[at+2]),pv)
                        except (ValueError,IndexError): pass
                    if line.startswith("bestmove "):
                        engine_best=line.split()[1]; best=engine_best; break
                most=max(map(len,by_depth.values()),default=0)
                max_depth=max((d for d,v in by_depth.items() if len(v)==most),default=0); pvs=by_depth.get(max_depth,{})
                if not pvs: raise RuntimeError(f"No completed evaluation at position {i} ({frames[i][1]}).")
                kind,raw,_=pvs.get(1,next(iter(pvs.values())))
                side_to_move_white=initial_white if i%2==0 else not initial_white
                sign=1 if side_to_move_white else -1
                score_cp=raw*sign if kind=="cp" else None
                mate_white=(raw*sign if raw else (-1 if side_to_move_white else 1)) if kind=="mate" else None
                alternatives=[pvs[k][2] for k in sorted(pvs) if pvs[k][2]]
                second=None
                if 2 in pvs: second=win_chance(pvs[2][1]) if pvs[2][0]=="cp" else float(pvs[2][1]>0)
                data.append({"board":frames[i][0],"san":frames[i][1],"score_cp":score_cp,"mate_white":mate_white,"best":best,"played":frames[i][2],"depth":max_depth,"alternatives":alternatives,"forced":most==1 and bool(alternatives),"second":second,"side_to_move_white":side_to_move_white})
                analysis_logger.info("position=%d depth=%d score=%s%d best=%s candidates=%s",i,max_depth,kind,raw,best,alternatives)
            elapsed=time.monotonic()-started
            command("quit"); proc.wait(timeout=2); proc=None; analysis_logger.info("complete run=%s seconds=%.2f",run,elapsed); analysis_results.put((run,"done",(data,elapsed)))
        except Exception as e:
            analysis_logger.exception("analysis failed run=%s",run); analysis_results.put((run,"error",str(e)))
        finally:
            if proc is not None:
                try: proc.terminate(); proc.wait(timeout=2)
                except Exception:
                    try: proc.kill()
                    except Exception: pass
    threading.Thread(target=work,daemon=True).start()

# Great/Brilliant conditions and the opening book below follow Chesskit
# (https://github.com/GuillaumeSD/Chesskit), licensed AGPL-3.0. Keep that licence if you share this app.
import zlib, base64
BOOK = set(zlib.decompress(base64.b85decode(
    "c-pO<%dX`p&#>q3&1?b5-Wg}wQk1nXVNFYlSatt{KVS|v*x=OncXz3~C7uQ0Xp9f$dVl`B&EGHMy$^rB7Ju0<bAEqq_uux6e|_zTdHuH^zyC9T"
    "&0YTb`*jz+d?@ey0tM~ce3_R!?AQI@k@`J$^WSa)^)`tzP>Vaw=eo-u-(Tx#?;p6!yMUPel@a^*kGTmK%C8@LGs~B`zVEv3YQAFmP>0RsKPCVs"
    "e#hH?d2_{o(r36Ydzk$UtuwE~1k_Q|wxIE$vb)wm2I5AK^W4qXuYH-{|4e0<Q0tes0epX5#s}(LZ}R@quXBF|?yhnnl+SIoQd2Fo)Rs<x(eg{^"
    "6zlChR@Z*ldIWZT1>|mI>3sY9Kl_FO`x}u^jd$_Omb)Ia9~K7ebwcmk&_Mg=uZu%$17qHod7mHi^?ig+^7p407_kKg?AKuC^N!GUcY?bsdE45D"
    "P}QD3DfXcKo4dli+pgFT+!g2R{+%!T->>`q-x`n=KFGiSh7U5A`+VIKFHXb#eBHI&|8Wo4{U?ldY~*3ye@yH^>p%8xrN6Gb_rBcg{?@xnvwx!="
    "ya)Y1b5Ht@gUM^sl!uk!LrtL@OawxQzhd#fcMX5c71xx_Z48UVh3|<SXYmN3@*h|o_s6`wi(O!17jT1Au(U+%wSKuz7~Hps{hgrw%<Br*l?NB7"
    "B`#yAElj!-O*$6&xG;O(-=&&!HxdNj6bfHqKHn1wD!O~Z)XCa453u{!@1<|wYn-p7^Q4;YMR6nMNX)W3M42&V-^bm9p?&6+CV4X%IMRi0x~q!="
    "d~Z)X+MWg#u5te}?|agIpsv)3V`vK_d<4cGYyC9Cb;u_z;JYjQ{RLlPHiRa^pw%YY0q1yX7pVAM`x{n&rOaTY3uhyiX8j!e)S2au%<Zpx-@Uh{"
    "$hfjnY+R2fR^{Jeld<vJ?$OF0cQ0ZSzRtwT;)YStk9n63^ol1|SSB`(L72v{tKEZOZV+=9a5iG!_ZYauS=g=}>}sZr-Hq8?n~m+f!sxrOyOn-1"
    "=U&zUY3comcU57dew%v>hMsY!Pm5>YyD_)%T)tp_g-y<W-9K@6=H0Vt=Z@P#JT=R)S<%#~YwS>%WLMm^)^e(+%^oqZlZ3w8@5Az*Dpy_u_MJZK"
    "{wh+<z5ALlO_ul9@(H7TH}d|8d!@n#6pn}Gx2Y#?*?CLY<uz)5C8}H4_s)PNj{&wI>R>h?N`+nI9rjhb-`(<pjde+D``7Z{MWCHPOWPG`nFXO?"
    "IpCbA<HT$tAQw8Ah##2s_o2MtZ8%Q&Tn_*rOBYI>@6Zo<rC2q$BC4ydPIp^o`;sU7xpzB9Ws3adlKA9y!wFCo!;8e-Yvc-R#HAI2wnp3ZAp!Te"
    "x|Sjoslm7`&wr`1F6e)&w6-?w$a@s;?eC0SLzNzFA?7erok>c#Zv|<hoyU^J=P=g{H#=b;iC7p)hd**9UwH6T++M4w*{lT1K(Kyjf6lAArP?J7"
    "AKaB<H@aP@$CZw-SCF?)7f1Z=0oeFmFaJ;wpETvGUft#mP%8#rRo<*UQBRlz`LgBT(r7qfF0@ty$9>o*N-^PT5Vl4WSM6HP`CDf1mmQU&?*=YO"
    "tXL1aRPnaZh|(r*2QFVG(k7IL3s>b$7FK<fv+kb0_lmLw{a3c2I>zZzo9ENYiurh?0Ql5d5$+uBRX@qHy@02ML$ku(GNT}sjj-Wl!gmVuf&KJ8"
    "q=Qryn7v43rlX)M>U1j01D`L)4B4;>K?~sCZh<0T!ijwMI&^lp&iBXO)k`S1Kvpjxj6nKs?ni-%R~-hTGqs^U_hNdvFjk?zk??E8y28~>J5w_i"
    "l{RX~)t*R8klu{CeyG3_`d|*k{U1gs3G(-Lks#a2gB|o8?(o{L0W4^gmJ8~7bz7Hh$B5q9mU3egmpCHgEtDe;i3qdvSskD&2p!ON+94xua*GrZ"
    "`A#h&55DBdNERq|SF?pO)u1b?m5!2bauz7=(_1DC)pGL4!V+D}KKWa?)5`Wj(*PQe=Er+7G}2LJL7CcJdwFTzz0!h-m_<|&u<pYHs{>5Xr0zi!"
    "G(@@(*eGqg^BL^Z#o6|(ZEyG#wJo_S>m+w|Rh?_q4h97#oMpFY;?7Sz(aqU2tau(S>TZ{B>V^E&`Qm~sa7*U~lo1Efu^JwPPrHJuu)9dy*8%g}"
    "G*m^U<u-uAoleCRb=8gi;%dyx32hS*Cw>lxyy5~{DPiG~elMbUIf=@VsO~$0<~@jEb!|75*{BSM8;S=p!X0LKkIrNn<11((;^hsr$VpP{)X4au"
    "C2?U+2hiTv)p%=*!XkWRKRvYMJq8>YI`jh?jL@G>9DyRp*?93V@hRi(&#>G~+F_4YEzz>DtAt0B-J~rEVAG9-OPl$hohYzhS*kO=s=)n?mDxY0"
    "5POgV<9-m4dIbg|JxFBHEOf>hciQGK%cJ$j=ELt*TlH~OslJz1*<6L~_0>U)*<kNK_U60W@=56Vq_g6+Q|0PKbW*EI)AmVUeK}a{f5KviRTUoh"
    "3}{ttQN0%`x9pD%sz9H_1%Fn3qao+s$Nae~vgr=F#1rLx{sxs#*j?z0&%N0uJzIWE44Z9umGZC-J&5KfdX;hIlDxNQK8xbQaJ}v(t*2j88_T1N"
    "^5!4dZXx%uC2w&4hkt~-4;DMd;^X4c-L~@t%bbhvtroEGYML%SS?`mdP3vAYeB=ccRn{2obRSSZ57ReSOs1Z7!f?7qE5>t@B8~+;?jY?q+W3}g"
    "(kF(E$Y)tMd?JV>@n%V75=_SqircIYuZd9wu=g)AGt}dHwQQ36iU3w%_XK_Zxg7itZBFcI{;kbbANIJ`b5B~Gd5f`>`?RN8wu-q^6!u^H>*8a3"
    "qvD`@ug%NGL@n8~mR`7}WhzCvD_AX@{WIT~#MO$Zr<1=n*tIvz$K<OK0tVpe3TfmzUHQ&Mdu2(ME{faP1ieL^a7_KWeBW8|I<aG9I&T){Hl~}U"
    "iS+rZ3v%;eqF_<&DClMjcQ^}IIG<FWr}=f_H@%BOyS_r#J!3S*!if&nHQpr&SU!aC3EhAWVfz?^3ATk59K`Is=yMHBN!PT{=6bU9k=~BhV|bu*"
    "To|SVn)rON$Ikq<9GGsyFa}R*EZ_p>5!0@8si7v$lItgFMD7b+l6D*?>-biZT!<if!l>_tnPCNWK*krfZ7v2RO#v9Ty-gg&;kBJ$$r3Q!N6fp&"
    "#Oex{)DrC+<3XD)kUm~ngVN<5@gT6md6sPh8+p}dVK-|FER3N$No!3%hypkr{D#Z2TzoVe3+4oUBnN89f2nlWekfkY_bw1;ov91bcB9FX_IR0Q"
    "!YawxO0Hab&b==jzTD7E*{eh_%~<JzR`qC=%NHIin<_T9r1Hj{RWtGJ6W-$XIODU%Hkp}KELCQ&@?;ur$7%iBQ(pfp8L;Wj!H}A($Gw2x<Qvn8"
    "Xu=&Zbm?9n4d&#MG&`}%pg7s-b974vAt-!doH_cYTBxs%J|*o8Tv%*UVOom*QH4ofFvyB*<<zzv*V>-xsZBcHn#s*Vva*t5t~T(68t6vtL(HZ5"
    "C=ZW?E}x)LCVV4P4D-8pAH}bq`9NdNwe~ZTC|Nm|c9k>Rue#$D`j2Q{Y_&UAw{d80-R)r=b&`QD#@!Pv93tUduC+OCpJg!gECzZ=un2z$72~)m"
    "blS<Rnqu?MQfbRF7G=7?eZx^+-uz7ZG}j&=u03^jICbJ7w@P!-wY#xan(M%N$|>rz`PJh1$p^nYhZFOrRjHf!etbqP@3hC2{Q#bHZMq{m_5@Gb"
    "51Vb<TzJts*TaD2aAOovsjKb=;jXu|Q#rr#v0S<>MAP5+P*GIYPTYSO)MD~(tTZ_XXq=qKzf?*u-iHKQ;Oy0W=skYBAo)$%+DWan5v9K)ncYOM"
    "iC=ga$tHl7DG%RQAD-aZDvDy3dj>=fLI&*>tG8-NtoRnuQ;06AW5(TE{EK_;=x!PX!-rS2VseK#!^uY2ZfLd`>2>R=_nJadyWMs5$@+8!hxhq~"
    "ntqCy!ySnhzAyrp{kML(Y}-z&>X&PIHsBV2UD9XhW+q3n4du!Ffe*>}TxyEW?Qn3t*ez?$PQkQyy9ehW0fW<ye}thoZtj(OK)#c?LEM$1>2z>x"
    "iT5YNpHCbJf0?fzYOU5XWmj{;o;GM`#}1zH2dvON-M$^PXkjCC!T&Vq7~(l&&p3N_lctYh#8*!gaLl<ln0I<~Sm^@CINIl&vd*$Hi^{;sE0ZTR"
    "Ynmhfp@&8!JE8&^o9ia6T`RY8=Ld&{qx_xs0<GM5mj`L%id%U&)$eH={g*5}ItRfjsNp&x=X&o&dRU^XiaTXz1%y@2))`wGHagMwgX564FuF`5"
    "&?&j8YE#AO+d0+TiQL}QX9rl6r2e5h)e_i%lJ&0sx(pU+qo`=oJv+}bD~QrO>kw&95hapz-QTiGAoWcTdbE1=LJq<7G8|xW#Yac>Jx^;#gq()T"
    "&dcdI2I1YYPPE-9cC2H`T_W$%N}@_WSuJ@;HZqy3Ji*P+P@S5Fd~}}oENIuBk#BI~E%%0H)<57f5ytTy>Rgq*18z%i1Aa?oD^+neV)wvs96x!Y"
    "W9$_+Zu8#PXrb578JidW-?-TyY2b%jeTvcWr|LCdVWam_lz{{Ui@Wtt*ja)T=w-s|m3g^(lPPwC2>|=YteP?P3~DUL6U4+mn0jp$sCaE<XYkz("
    "O!PS{)V0T%tEIA=d-T80%gi$48aazAiw~=!nFrw<aY(ztm4@KxF9hJ`Zt!e}>I^h=1%X$nkAUxJ8bbW|7Y+4&GoE3ZHli1}q*$*FL^GtLJUoeC"
    "#)CItIBRIki_V#_V?jISp<gW5Ek$e`pp%W6BjF7=OO7TUKjtitROQ^7vFYS8XLoc_a`D+^GVWTzS^yr#?#t3nk4gj<d;j2&PW#rKa@Qial6%+E"
    "Q67KaTEqZ1@0pHN_6y6o4x81tpmv_hcEZy~4lmLL`xr7C@z-n!i=UQj>+Y#-U@-};lej!ftT0I!E=mizLMPPc2v)4D3YTVOKWrSRtTFp8+Nc&a"
    "Wj=!|#bJc0Sru`XsKr(?op)MWQBv7*M>O~Yoiq>(xK_-b11@Q(maog63*JN-iGicm8sY^<g0LbLI&%?Eh7q-K6&W3~KCWeDeVji{T%zO#clzFg"
    "pj&3x>-O!Z!D@QUMoM=SW53&5tU2>qY24-aLxSF}58t!2E)^`+gwwH-?8R}>?)60{g_+himoW(RlSGWRBFi`L-k@SV%HeWZ>FcAdUY@fMi%eV{"
    "NzDVJRX3<kBx&c=JxC;y(K3}n;g(QNh^29WNT*mdO=!0Z1;=hPJU8E-JQx$AkF&lW)A-!%KQKp=!V25z*dcCtu+#=vb&WDJ?5vobR#qK~jpF9f"
    "VDEwGI^`a9Wy3vaC0u*C2nhWWK+Ngbux-Z}8MsUH%;U)+#2T~z$mx0>gN|xO)ZDWnE8Fq<pfVSgV}5+SZ<sX^PwH7m-sckG<3^l%ebGT+UGuH2"
    "XQ*$Ra!+Sr3g-8qAGXxG2cNVxALJCD6YqUx?$~{@Zx-a)G$^6VW&#67p2##xZcyD%fxH>ZtsLa-BgQLar;NO_=>FuBwtC>0i<_!_3oSl5yj34L"
    "7Hvf4fXkYPFuuddfjMs<?6fSX*l7dzeWeGv?Cg-DGj<-xg$kA6NFoQLfbJoE_z?zrG~5jJuqtVwyG`SbqtK`}fHw}@;@XhT!Pev$5nd;aC*P$@"
    "aW9FnIt^0MCYz13##Grm1^kTK7gk@ELXo~(Coo>sUA32%s=Bi}UIOb%PGG9AyechEs4G*uJ%_4Y33HPdtRdL1VjcGnpNFx|?Xsmny13W!HPjyS"
    "l)K6SAwWZ?XxH=znJ6RIWH<V{e{y3LLCG1FeC0x2ZheZgltMF<S1eN7f}`q!^WM;PATVq3`}fgP@JL^F{BS{*5`tECczsFY%8DbYG(A|nCi_?("
    "h6gSJz>R!ZLkqYZlvP>57X7&5$uAJqcQ8C1MXlN^_<uGJx(07*ZD^vAv7ErY7jz!1g8gC3ATtRIP6fpV#OTo{twb2w)n0bo)a)2ZLo4(4BN-H2"
    ">1GYZ{&46WS++b)AbBtfUS{vJ#v%?9V`EjrVONLkQ|v+k+ocF*EQK4n*07NVix3n$@*!<Cby@UXHj0P%ZR)i{VA}r6unD!<!<IIAV3fF*W2G=V"
    "0#$El42PY7Xy7>>s&886GKCW6a&_+ur`|<em<{8@*izNSV=Z2&+4u1fxtWU|{W8v9PK=<-F<lR4H~B$5*jcWIgzxLQ2JdDEc{ihViGE&#As+is"
    "^&U!(s3%nwpC%o1TI`|NbfC`bN~r0cvLz%$IBE~GbC-zTkIB(E*6bKLG##q5EjUcor!~r?AU|se@RNd0R2wMs>Yi&VR72Fpli_j`@dQ)p47#c;"
    "Anj!h<S-)$tp!@DYv)n}*VV`hkYRx`TS^dQ9yD$P8Ra@_C)iy?u4nJFn7Vh$w=M2M;YB_RHz}^UZ79Z(qX@T4_g-k5cjt>3HD}Y5gP(lSH5TTP"
    "eV2&@k>R9i)cQmu7r)o~W#l8cafo<Dhlth~R;US<6Qr@IrW%7ULTfO}>=2Ytct+-^V$h(htfaCC2A7xoWZgjS^2s!?k7F$%e#z#mZ}RxwF58y4"
    "TeX{0FbwDrFsHxrC60)<?6^j0Giv*GWSY@9xbYw5i{=FRNx#e~2-JW%<PHxxM>Z0bxcxRHg*zs{NgKhxV8j5wm8Gq)I|H>MRf_`g(NQnPY(rKV"
    "9oK$Xes;zNnsT)AN*#nkAtV)4(JS5)WckmLpwq4)Zn=4dZ;BRd_fXx(ElT>vj8%Q4zI2b`7QInJWl<$_gs`~L3Gw8`((>-RUNO9<8)m1X5c2Kn"
    "Cla$k3)I@qbp^GOn-wuUqf~FsZAC3LN7h&7e+GLMGBes7>CT;q3r1PvSnJntHYs&VQUF26*kk2YW4>m5v(nOY^+1h3Aw$;06P)^#U~5;a8AVEV"
    "*8E!X*#yu&u+PZT3{PMQ96T6}z|)qL4KI_0CUZ>5QD(In_iVnd6I(io@e0L-fIVrTI|TEYUM)j7MJg*6tIze>e$*U_iCqq(ch)kZ1c8J46n4}C"
    "bp9*U40O()!7*>$6Io0BOx*)0v|Q1^<i#177@?xI?$F>psho)or=5xc+hg0p)69Pc*_k-8ec@iRa8E$ej9Bws@G3!wI0q2R8f7e@`}Ih?D(vPx"
    "l=~Y%->fw)cvq|m>Z66QAl4W@88Ve#ykOjNZ#=z~dkcPRKVf_xF^zIW0fFZW`xe+v?!;Wny?@zPG|Onb$-4D$O)W)g%OIm(dUr^#WHdnt_XYqI"
    "WGu@MhnwUy(qaxjmAR63Acaq5OpYj~RJqDf<Kk$$no87Fo1+}eo`@T6&D1q~rf;bFyl+k{U-VN$1a-|!gY9yRq2=ql@fbz|NzM6fQlBJiU}a_5"
    "3V|3CjD*V(C)=eo)Wis3j=5*8Y`}pqIs^wI<&e`4!`OVmh}9`Kx*kh|@Gq3RCWasb?m>?*RIlFdp)FZ+%s=aDDw<AYo0P%+Ct3}qGpRS^pjBD4"
    "|NI}YqRq>on{lGuh?$T+ITa};Rc3xt<mNN>eLM>dtMKZfm>BuGkeP{Cm&>uloew5t%P`kvhKRSXIh#2p)<rOT<khl0fN~ekhT5f_-{er%-%M=p"
    "ZkubUEq)!&6Ew!ch2buDx)jyKDXI9<57_bu@(_XiT=Xq0=0uOa3#c3+bWE-3_>6fxgJ#rn7DW=_MS_SfYf)RnOiDfXvRvSb0kO#9+e+8`-L9M+"
    "Y1%NnQxwSHn>df<sc>ngLeL=}(fi0kLK6c|L83QGhLC<RFrcwpMSUH{;)=Lpc<`go$Jy7Fu23<lG-%%?n|=n^s>1#-ysR8ET-zG3KBQKv5rkh{"
    "aGp8mk}s=a#wmh0ME*AyBfTFhift){%w#(Xo3laT@v~om5c>j{g{1yYdA#}5-#ihz{O6beU8e9&3xs$vkywSy;+R=eQWX_ZjM0**mQOn2Cdx~F"
    "OW>%K4mhWkJFIwn63A$zu%N`=#BY!RUFKZE4t`)eOF|OiiGQtAfP$^vgiN^y`{d<QGBU2DSys2UyKm3y<TJ|mo5&R8tQaTccwtLi)2)i89*&y>"
    "Q*hI5Ta~i8nfr@4{yOfgW%6FcM!LQKzLtwyo<mkl+zK`wgiZ|?-vSRKsLv9UPMRZi$JolUVdw>42W2C_vPp<)(T+=*caHopYEMOFopx*9!u(nP"
    "MkU*^f1pOn&IVi2KD$n#t4@piPJiSV)J4`i)Wr2ytP378xwL0ImaQwRv8he3^I{`C)#IAp@v%KUC^B>zZHP6^!0qcW%_lK!%lQFnG`fCfSb;*Z"
    "=w4l55i?=ji&4t9Ta5KMb41yAg#aczlOjN#=pGPW)D2HXnf^gHRH&MmjzqVXN!7R<tj37L#88b!TUFC|?efgNJoqBCVWO8ssh%Zn=8PF4Ux~N%"
    "VB2V;*a3~gr9C0%$V#S;6=qJjHKcSpzF1|M!G`S8Uh+uLOAwsYB`_m)W-+bant>pZ+_!=X*U0`v6X#B5@<YQiUkt9Xb9WjUiOtb~lV0~~A1Twq"
    "Tm*E)dJ{>=qe<Z=2K8oGSGAry)V<!M$2*izysPeuv~|glcDHknoCJo<3vDP<rWZQKZJXQrkC@@+?OOkZ`Iv%SlSh>#GO$BA4^DItQc|ezC52sE"
    "it*dQA^7ZL_xu61)!a;~<`oGAL81`fF}_CH74Pl^I^9(y|ClcFED1Noiu}#MJ2=l-0b6pg!QMJfuIse=2HK+<Lc6(cE?W%mWN(-}urUVf4!s}B"
    "7tjtPl^x<#w{4y;SGHHQa*qL|uq|XU_fJi{F~QHwNL^Aa*X_V?y+h)q+AH2&T1s#q5o$uo0j%QDUCb&ld2VdDWgc%wq9CDP)M{9KM>%9}ZU;l4"
    "R?93ZvQeP5WokBqiKzbw)_AU$N!covYN<dq1R{|vhoZy8rQ9kIWA|%OGncK;1(Rzu52-8K)5F9zLzcK=??X3vXJmWT7tWc{tBO6iaxdZEaIOWT"
    "czUq)l7!EC+xWIs;tovbLXMqR=XR2Rsm896%{gowu}I+DnIqokh8jJoQO|JPT=CvJpQyCiBDT_@8&Qi|&_Y<u0+cO?tYAP?kd>+!=2I)GKvu|0"
    "h4XIWux~t9x_+xey*2}VOeoE8`TAXt8@N7@1Z&91B^!}W?2~$z5RzzZaC|gAAwonyJA{;`ULrU@QkC4ex^K`xOm{14fxa*lKWNncyt)OO!MWN}"
    "3!6hgL(NWb!bsjNqYflNMXb6WSF16*svf<Z+Zo|c{aGep+wtbmapyABw@KVot1f`^yA97hS}=OiwfBV}`60Cvxy`xs9Gt#3h+J_ZG>^bE4)$4v"
    "C5Qc!mTE;2ft#o~SnA=jZK#)cT^zoFJs9+9FuDO(#z0%)_bdh~!>I3L8fa3{nG{A(CZy`|tR?*Oc?fsR<>jbzk2DEuC`41ebQID-;V$=xx`ie-"
    "V3s^{i(d!lMkEc?T939%eY91dYChcf1mnzY$Ba^|LY;$n_06EmGo)S_Yn-gt{FSZ{*OIiGo4%H--fNdf)Z*<cy*SbK8BrFvmTWPvu4=7G!;Vq1"
    "DUrHPg`NEaP_A(4DN*m3B5EPwei%5FQXyt^uw`_<3tD5i6?}P9^ZY!yx?E4<w06)k3u4|APfoatj+agW4%Ak!M%!%5^v#h2JElGRIPNU5p^hG$"
    "P#$;MH+KXG4CwX1*Y32bZD!oI>-$RQ)2NoKjq2)TFSy#xEH$$=XrQ!{kCFrdlHOX9Q`-D}>!O}z3wB6b<$DQ_O`WI)*yt7{W1|E90VP!BSDgo&"
    "1kGFLP~-0HOWPI6UnRsHtPPZ-Fv!%rg~buj4gCPyy6TDTH5(;O*0--355SA}SbIYKq{H`8F}AM7dtcdqo*{X7=TO=C?)Gu%6x-G7J#tc;0*p7-"
    "@SbrY2dNmbN6UZ$^Ztg*>&As~b5itJrM!09*gF2#$c>Fa#iu1EY5Z>Xef#P{ZB@udpB^cEF{!0^e;EH@MuTBif`W2knM{J@j1c?zE`HdepJOkL"
    "7qNnl^CrFU4sOB>BuB2&VWRW=h#H917crb(i^bSBI4%hg*4yD`<+1T|$j-5huG>t4#_Xv!Ftp(EGb&^Zo>8`Kt#(^80&HjxSK@2xfSibP)vN(Z"
    "ap@b4G(L#i=2BKiC_B1m9`wRS#1J>CrQA>+^jk5EUd4=4a!p){%|Tyx)Y|H6hm3M55N5#-g5#M$DE0j5sP6Sf%^Zrcwc^munEJ%Yq!(nF4d?FE"
    "3~bh2Vh>UJ9?}!8_;sA-RCIuP0oC&U*|gcdeqLRZjPTjp*R>Cp4!hni<5dD%1%BdsN!B3dR1|+WO(GJ{zeyEA-Y_}kYOp@(Qu+$h#G<JcP21O;"
    "C9nkSZhET{@jg2rb&H0OaRlbu6F(%ckLaO?vWT&Wx5&hNEC3M0?_?pJzuPc@$~j8mF*TxA%CPNQwf5TrG_sncNVGli59>)#It7t?@(5Z|=GSGo"
    "z-j{F`ws1$LP9Ba&RP{vG6AV#<5Vw`f|h0hK&j0^=C)v-76su42z4T|=MzTM19AkKGOQ|;XU@l86PX1Yx>Lh&kr{8wgg86n#xbEWA{QC;xNK>?"
    "Y@@|b$|r+!W&bAMBz;#!Ky@G`q{ePnc5d>OQcZfB9Q&5IjW6fDT_V}Y@Z$kFs4p|TVm2!ur=gCnPp#26-#X+Rk7wjzW=x6UzbMp+0yeueG*;Mb"
    "EKt7la1e3DbY>W$shHQJ+cYeB)IEzrBwEj&gUQe^_&6K34fJRwf{2^7teD$A86Ll=Y~ETXC!3mV=oDDy8vzBjvfSW(X8iFg3#KL`c$EMrlf}Va"
    "7W8v&Uk3U)P@_Z6AFY2x%RQK3u1qkW0v&wMZeodvdq$g<Q(l@iv$?F_<(VvEP4!^K-d1~TTxm;BC*O40!&^oBtUH}87}J<~_LR<kiE^ObH7TTx"
    "x{+(L^$dsAR*$M<Sksc~xi2>>wjCK$4^Bk{`I6AJtICd`dqQ|Sw2N-3Emw3So?66oTN^{=KsvUI{U;#aFt#^bO*TX{j#&*(I=Z7ykN4@tKiTG}"
    ">Q<$9Vwkxs)|+HKXxu6vKr#~LP{nzIRMArl=!-GlDyM@{)DVO0t8}Bi;np~&|A2bX&(-R79oUNS)XZ>JrY6eU&akX^mzdY2li(O;dW12Ie#$-D"
    "^*d^+SY|2h0@vCONz{{Vp=Ea6WCeuuf~FpY3Y%lLW(yt?A!M34zrW(A7)fbBnIM_{oJrcWnp(EBp`3f^XQN?KyA;Gm^UaG-ryb(E4l~0_p6&0!"
    "i_G+a{zu=T(EQT!NuH40xftU0utmB{Z-+eCl%_V*9FXU_n@@E`&UA@U$uyaWQ5~{Nhq9K}&;0o%0l_@*!Iy8?pjCOmX5H9%P1T$k2o~t<iDKmP"
    "i~gXifO0}@NvwGE)l1V)^GddfheTKUTIX7zT>N?<fJW2cJ=tD8Kp>y*(~8Q?UL&>&#Nc$I#HP@k7t`qQDJM!cKK&9vg2F+g+-xC@xuk&U8@L>$"
    "CniElA)pT!gXjSgwk@R?PNAc9Tr~2aCPpdb5=Je4_LN2_Y$%obATw*8+|$F$VV%vOd2NqhWM7^tD}4$xWW81DpE9vVad6X!#FY@IbkFowK2ssz"
    "<I6R-4va`-p|ee7xDSc%RQ^<z&%<Gq<;&xl(U#YY9+je0BSDCX?EooXXU94D{p;t^2gl;0)?9!8n6LPl1s0&$WDo*n+`t}k3ANksUvpEC3FsY7"
    "R1GAE4=?3E>2hkKYP!w8o=C_loT61mlU*>J3+NdI;@!~rJrT4i!!nmg;<OMIDlU3Mv*$z@5~P=C@2+IgHoL(ADQwePn)W>fZs^l*_n5=kmTisw"
    "4-vV{v73|Y9T{8!I|Zx><Wn-knU{^h$oDw>_P<~EORy$i-pht;plgYw%w(ebdjScf(Z;iYpe!$l9Fwd2*uT)1IraHF=SvTlWt1@8kW^xSU8F)q"
    "Z&L!Pe!hLU(%CaO%jNv+ub^Pg)nTp%VEz1zG5g0P&z`rb;flajskJ%=mG3>3{-(b8)Oa9KIUoDuH1CpK&Xg!!Ffr}N<mcx<yU#NcsUq{M-WxjO"
    "F8}9Bt=ntT@E_vXZC*_SKe2%!DcU>Plbe+IqUgr*(%BDKI%VAz_+Qptg3+2aZ%32O<a7FXac$;Td+O5yJDMwN$i}DD3L6Fd{@2fS>0`q^?trgd"
    "2hFvlkKS+x%7V;2Fc(?$33D)}Zx1m`qpv`G<i5Wws>b$L+JhI2-EGU;{Tl*r;$SprQ?tLcKA&e%N#0;;jR`e5Gnm<bEn!oBx|mA7c>gsucAps5"
    "@SDVi9PbziBTFBLtt<<_Y)=oVUl&ipLNN!64eMSyS_l{)RL0{l0aFYouNc4rdZ^Kr=(CoDYOr*EhJAa#`z5@!Mbp!=vq8VOgC7Lg?adW4P<*ZL"
    "XdjuQImLApY+#H?CJEtM&YV*D9{3#w-VJJW`FOGWj?P?R^e}R7r^*Qi*b*`}hX`#cjN`88kHn;nTZP1^RzV~<ZI0M_)?lR_6pnQ0_~bB<hU<9k"
    "C=hfz`4g2Ve;O{$8g0n9wqXTKNsH!VJ~wkxaeCeEzq0HMHNc_}<Rs5#n-9=G`UCX+7i3m?qSS<e<+@pot8#UJOg0lqLXSxg{y9vINjA?%?w&L?"
    "D;V1e#&2=0yvsxKayDlI3%v|aSq=hQ=9Fm}i7sulXbvmcei64w*xU4+lPUW*N-!z$=o{tWit!SXZn*f-<%1`4FmPd#ri15&4lLImS3srHDrG?&"
    "W~?itZKLD$`#nq~n$H~*rD>peA?e;-QKB|W6Ag|)B3(JIH=l6$^K>$qr8y!CdLhZ^jVgT6II8pm8OeyGDlDtcymVZ@T+Jg;=ujCOe4ay-Wru87"
    "3&{?{&6eb>7>@jR48Qqvf@$c>q@*o-6i&<jo*@uZym<i8sP6a19MhtQBiy`bNca?KJcB;$uGx^%Kw$1G%o3WDt(jj8=K!;3;<#<rVw>Fi_8LC("
    "?ShvnIEr9hPY0a<IoS9-6V$Fl>Zt>pWwIoS!Y{}srY77doMZaqJ?)Ql$nCR`qIfoPXJfjMcBq|_^D1NZ(l<>Ut4Q)`OHS#xnP+UqtAHexhAS-y"
    "v+jI%@2aMDX_M*s4bcLJ2?h%l1VkDS!pe@twoQE6ZL_Y4a%ORt%sI<;<(y-7y$L98dmMKKy&pK7q#LhM)_8fEDQHrkC&78&MzBy$n17ot?cgAV"
    "MoTRv^VAX34)S>=Im#vI5OQVOl40nr&yk~qXxa$Nr|=0|`Y^(-9i$7gRjzE^iY=S>WjWq9rhZASG&*ceRLMgkbA3h;;UYqYEGLpkiDrU$4j{~`"
    "g=pm~l*HKS-rUqxq+f%>%1-uI5(qdd7V`aUJxLqm>&*yC8ipn@gouIHN$8BN3FcUk62!*jP#V?;zv<Y4a3ofJS^cU$j?Fv9MqwWCTIiia%S6qB"
    "W;ZUJK7dfd{M(ZUk}W-t;04`whtFr4(g_n`IcJ!K_yq<(*`NJsQNv0EamT%jWQQ{NnP#Q*OwbXybIM@<*q5bVd++={Yg>QPdw+MYrMPU^#w3T9"
    "-yjfMb|XI65n((C>uPPS{3R&tj|^p63gpTYY}M{<2=)_CmXD$1Q9Q8TZtCA-dABX|o+PueqAL-6l&-P>#hM;8(7zqhV$`?|d%Km;%l@iydg-y^"
    "y9BFlmDe|QMTy2SoMg~elwCyv^<BHJbt|{+JED1y9ukr6_3s;AQPKu^#rs>mJ4YMNs1G$DE#Ws9msKY4z?4ThTyjb#oVX>MdSp9#QMt>8i;Dfg"
    "g{bqj$rXVV?~+U%#H3G@=hA~`4oq33@n2V|kHv}3V`^r<GWlOY$>Op|orSr$MSK>{69~61hD3VjN<K$yT1i8m)DH00;j)PI!6H(L0U{{2T$`gO"
    "wkxXT{n3~+S<<woyH`zTd;ht>Q6!w1_x0SwsKQYegE#b||Bo{eQ#C8NkHXPWGH;vCA>Os8pXZHYO|GR4p72?SIMke76bKu)yQ+kd{p{2FcJPw_"
    "xo?@K+74XgJu+w{;)A56YhlT<+MnnqW8TO86Q9*bYlHjxmz^u<_$=_k_KA9h6htv!aDMxTIZGIHMFAl#hTdJNn(G%aAA{dn+wY2QLwgDBiW(SB"
    "{!iLhqJE|%>}wa1Mb$MAC7&g}4?w({{C;s`c~M*@z376C0kzz4NKI^VuE=t<Wpu&yVXKB5RpCFNf)Xh+Vcw-DM~iathOH%Te&wD{tMd8XIbkI0"
    "2>YzSkPebOo5noB;jDEC%Yt6mnq$E3Sl<O_Tz=Yg9rdnMe%O4qZM1C@yFNiLx2_58F~KxF!g1?CbFri)!%(gaz;d)1T;#ecbu2R~3Z&_g(bhM{"
    "pl95BJ!8d^Nr|_R`31>M?cKhuup!ZvR!eGM%35-XkBw323i(ql&DnE{4j>s<%w^?;gUj%HKd-dR;XZtCMuwYamCX0(_m1z;P4K~vdoQ_XM%vqo"
    "CH<|rk~wB4#WrS7n8aHPdbFfZ(=xfHx5pO+o1DoA1MltG7k0H-IOgm--lmr;98x82w8g?Kf?TpUMJjDn)0^+hx*)dsa)^Rru+{NtZ;uzqsOXBP"
    "kN90h!c6^d^Aj$To|_{dQKdHw$oBZz&}3WR+8_CK&7jT5{{(rqZbxCH_vD^r5tghM!gJ~{him<^n}P%DjgPub)CVP|MACfc-4fb|c4yOe#{kQV"
    "+cx3Z5cVb*ISS&NYIfGbSaYi4oaybAjPyu4<_v%_eOqX!oWG57rNZy{R9^#e<X8j~Y@>s1=`9OE?V)-hIU`RID^tVMQ9+F-qxL}UdR_x5Dk|wm"
    "TD3sN$i@$P*LRM96&)0pImVn9j$LFW^`MVi)OUO(^j#t~SB^Cd;jPrxoz!$&2V6CCWOIki045t8zS+9QdcdCC^LnNnSlGXpvU#lKDc?4cM>4ZS"
    "q!*DLjXP%k(?BcPH|_(XV+LEBX-9ZKtz0w_#Q4P6wslSLnT+(Cp`C4^BkbiG<&;rzf=WxK!nEtLwz514$<{ku$qnX`!C$;$tet2)!2~h9qdcZo"
    "A$H)1O2#tnXPJgcCP$#qO4;e7DvNunnPMrm)!v^b3e2AWRND*tiOx8j{Ym|CQC;3Qb5I?=@;>-JSMp}+Fo;zWE6jqQ8iZ$l8)Ve0p0&H-Wr)gk"
    "2fMO9dJKYpL$(WP+yzJAS`PP9S_VC&*iCrqpS~?{3z?eCE(9KPaR@Frn3(rKx+^0l9Pp>bq12?U{GA-l!sJSGWZs4Ob-Lt8l_Omv20fkoqdZoc"
    "Ced$0S$H$^-PJMa!0Jo*(Q-wP8npN1q0`cbJ)X+?hWL~n=HYH|Yz3nPqnv+A(~1S-87$q+I4tZWE{JDO8;Ze44J`_lrw!#_VW>PusbW~LB)bA}"
    "tr0967P#Y|Fxehq&P}!i!i5=aApv!=Fk88^qhsJz3LB+44YI`YL8GLoC47&?isR`Qg|q33&*Ak+q0JH5QY$i6K`L>v*Za$lYHp+#Vu;b1t`%;i"
    "1Yt0EgvBq*(x)|8a*s%XD1`kxL$Ir2&EshYcM_R%-DN??aX}Zx)bz$cscrnK&roSz5zJ|+JR4!L*po!Yn`7J)b4M+2_%5&5yc4qSbmFf~u5h*k"
    "!E8q|5SlTt*8p@=b7*<i3kstm4bymU^GNBr)ZMzqCF)+ejiHpCRaPCi&J<(AJmb{k8yD4{a<+1|Tp~5dAwOW)isa_SS*|(z3FC-Kp)4kjpvf0)"
    "=@O@!uoi^TlqKDrZ=}*%glcTICW#ib<O$<^nf}&yVcTh!GDIcUFg5{Wp|bsi%faz>$8|VnJY*KT*(E$&od%MQmbkU=bkV3YC_|tn`5pyODCOzp"
    "*Du0-0SR=}%<emx7mW`Zj)AB%XqIw~D>opQ9%S-WQaYRx1}36+ciUnE$b?5HL~h%6w!Yt(Q1UFXjiL~CM9RU*jEp&i@-ZyO_GQj4Fh?m}uW-vO"
    "B~WFunCISb6$=8*H<%SVzH2+gotZ#}h+`xKVn3ukgAl<C&Ap4+0x?gWV9gcEo~JM@4Ykmh%r@ALjKwCtpENN@k>Su;Am)m+LOTWy{jKWiRg62!"
    "bTdjs3SU2FCd+_jS_4uMfdfv6L0tj#2Cp#B6u8m}(dx+V!a4<L@p0ZH<KgHEmIQ<&1c_woLgMMxT(HEsN*H1?*~Yu+nB^T+c)kl4A|qS&BZII&"
    "eJo0mNDl$ujj`^W;etDfL@$P!Ap<`9Rg%?wP2NYgMt^1oM3!>&En6N=0M-K5Ob{d-j#qUdwrrw2`+5kIztphc-k=y_h7%#O5$4;}!1AjsOEy9L"
    "LFjO3tL_3C_gJy;UT5>n<`r|VZTpIkZlKpZaf}@a5))E&h3WoeUaZl5OTplW$YbB<4r6c6K^M#A8*u;^-)dpU|Mt7F-<}AX1Q-WyW|<VYwIPf^"
    "K+g{H^;{;z5X#otw<!L$zP{lE<Dlx_o;7hcn}B=<1}D7@h!xa}=Cdbnt`!}B*-V0?KJF;zKY6XMliqf^IO~f|u;9^BAaqyzEbaBPU6ma4gKl_O"
    "J3}b!b7MYM<8xE7PdNbLC0EX1UKr?#n^Z_Pwpj`vxUdbcx-Oc4nKY4t=~J3YuF)MuW5I~LO|;2!=_(mJ!T9$YUS7;Anl<7~R>_JrQQm#3m=f+E"
    "!CD0Aw+)03tM7T4TT(wf<#LMBxVxvc!}dcWW!2u`ppVJa`ES(PFo(?eB(X)vooYr~Q3%%ZS(4!^@8`mN(!2d6X);YHcG3<RVT&CyDfvu$yAYX8"
    ")Y<U}*vrfQmjmo^hbLnSx1X$nW(Y|Z7y~GUprYO<^9DYj5*;>Ny*(yuv}0-^A6AdJF_pW~HX`bXI&HdlHM;N#vmT8;X<QMF;L!vum$10O7(t^n"
    "Vx$1r1Lz<23TpDD+bn)k^t4U8LVh5H5_o86i74&RC!&4^*<@X3o6e52VUa$jSosI+yNRFiY5eP3ELV1}L-pc}n(RuHDtlSBd~oy~VUDrB{0eU6"
    "%$sKz|2!&FbZe^i-eax~_ILnXiS)3q^*XoT108$NNTq`$9L!y#$H_uBO$oZ2m4(w2##&raIaY4eBF39=_}8b+PLZrhF_xVhLJZ$CAT&-qPoy*<"
    "?;z2=%7tL31~irNF$C~d?&$UtjTAhn4;*-w{5OH%b8<=>Cwx#2;~y^f=3`1`q_q*#jmWK~wn<M^1ae8)4}ab3iJ0gqMBe?dM}Tdp4}@wn=h7#8"
    "YF}_F_Mx}YJo&~u^T*a1tC)L#!!`C3?5SSp-s=lvj>dpd1LcbTGo_;F*Abm24R{?#e}oV*&BVvoS3P>sMq8=ktBeD!$yD^uG&m0KS@P(~fp8OC"
    "&YtLLls7Wb>Ni7m)&In?$~&KBge!}Dz4M#*J)itCm=!4cRSdSDs#*FtFh@hAN|t+a6hzQwQ)-Jo!O>nH^2)y6(5nATQykm#onhJ1d$OUYQ(``u"
    "F^6IFEh8f7XUs|S_b3qiGISBSDYEqOd9;KyC@g`qisDnn=41wFJ3Z-ky0p9Lh!IW{i#Dr;y71T>exQ}R-sXUrY>Jgbc%TNoEc1L=5hntl1pL|z"
    ")M#GqCh&>DybJ`;GrtzMtWqDt2WfQex=is3Oo}-6G00p_7Nmhnu@P(vKZ)&NJD;@#SsG8lmLLq7149Bwt4dLfKmj(jxkXUYWr3eS*q3U0-PRPP"
    "rJ{z;U?-CPaiTDmR1}q2X2;o``nxR!v0>?Wv!Z&=_3LB7qA!^AfXL9VK+J4G2oJ~dC0@yjr6B}W{1~F^rETj*%As*eeePOw2g_B4s2VT&B=(Ta"
    "Ld0);+{AT4=e0W6k&IDnUt%Y?E85G%jm3XxUajQ9gc+ZX{3vFHBs-Vs4QwiqTxmbSas#|?(-~yR14jkG!(mNUJn)p%%YcT1ey;xmb2sf~R&R&j"
    "4@)-LOikp|jC_)`dAKq`Yiuaf_Sgr4n^}mNxBA}plSJ-`;PrxvZ1z9y(}>`DdcE^^(ic!0CM*PJ)1sVL?M9~Ge>J<D8)f&yL|N3L6^n@c<ZOMb"
    "un&|60TZ^UCF|*PKoa^WY&xnuBP_^(=P=A7YfT+K3(A&bMlJJjPu*tAm;`c3NPoo=%7^yECxD+X(`Tiu<>}qI2zT-)1Mq>UQ}<!BM&bF02CKao"
    "L5vzc;N34<8*s#i(#wmDs;}mW;NE8Y(m^`E8)HE{QT+Vpr}}4}=ab^YUkAY~J+Z4+M7oxwEPe2v=}3f6gEx>7Qeq+hH!n|aJ*FFG3Y@V5gUYup"
    "ibvEvXnPDC7<Zd*q<LVrn`$7iDK{we5YGp->W0JS4LxZ#Mq)DemN=0^C1ku0#FO^k)<5acIL_%ti;yr2&-@)`m%al7kh=SD<0=*az!42q@#4>="
    "c*O2;(8Ct8O6l84`6w`aEXfo9BFY>Mq^oBG$^O$Lp%(KWi)5(;Nf?}5(nAhpvhR95<oY-hSVh-<O*`p1X0lF_?DMg+)X@V*NYC66-ybu|jc%C1"
    "fi-!T{`v43*SO+fhVl{e2Mfgg8U042AXHzzr4-YjY#Ci`bvnT2zCChU$;pB*#LDKb93s&K%CkueXGm0EPTQ5&N!cW9Q6gBrc*yj*YI-)FpW7sv"
    "C<n|EgAyi)-yt>lD|Rnw6H=n$;;Bh+_d4_4%Lu<;_l2bvFV=O;M*yJT;V3{X_@s6B!INCIBM>5(o6pt}5*pHktwHEoiQ(gmI6S*Ld~%W{Q@szv"
    "wP-g@AetOWZpk12A<?s3R27wrTA!<=_Sz7X<B>fFizZwL)-+&wPS~<1{VC@pToH{&`ub&99QK%<E1wLeK447~{adz@SSFb59IdX6<RpxSRwx3("
    "pzkaf1TH*xKjG3F!ZZY2p{n{dOhohESx4BWuHBT!a`(x`W8BNI{YwlNgO3pS+g0t-(kSORBn47)UDQg~Qno(QrYyW67+v5l@MQfjoKfpBhOPwJ"
    "5feY&Rr5LXB45-s?SsOuu@flmqkjxNJmPlZkt)6Td;MpjO`n`#(*D7It~+;X+5s^*m`hg4kOK3^$LC)sp9O94Wry?9(DJ4$f3Hg$fV{JJXNOpx"
    "ZB5(yS{x3h+@qFSej?xxoUhTRtvf7>Qm~fyf6@hb<k5DQ|5MbIWs=8-nJd1JQ{z5V4a8ZsI2!CUVqL``hM&P(5@^%*>dRYSf@oCNOf6|u#Z+n*"
    "_N1fTlZF9dog5CffaDywcis8XQ%R32{f1Mrnv?7&|CO0rYP?4$MtiIj$vJFK)HxR0p%^rEIntF#<UL5guq4Z}G*=eRBkE`t(IGm?K&oM*u12ml"
    "M&izq0mDqck{+`;XY7miF5#~F4)Ta}C7QaPYXc>b*Cd%tB7$jGm!YeRtYyTx2NMrr%k)4gNE-txhgoE^)gX=!KlECgh*JkgEjclcin25S+Ivk>"
    "OcznhHT|)WxM_oLql>9%{Xqf>adVK3LvMN}Q^jJE#QZvBDoR`DDD23T6XH*@Tz*_X4FoF@KdrlFXt!P&-J9^!h9NyB7ZSo~FYa6_P_<k`bmk~#"
    "yBMT7JOG>)Y&;<0aCkS6J~M0*HB9r94oV4BO^t>d?_trba%m*=Q9NlmBq)z*x0UAhQ7$bx7bbt0^_XN+$u}~`r#xLetj+AOZaMFChkVDa4@XV`"
    "vK`ZM%E6=9{4C)yWHw&IWRIH}4F~>ZAkw`KRk=vpOcR!yCd78aqOEt_eCtwnCHMnfOH6vCC#v_y=wu~CiUFyZQx3101qpzu7wlp9ZV<t-<d{G%"
    "%fkN`tmzbnQp}5v+7zpdLh!6^HS->W@f66DUNr>acJgq&G+eh_1}$v^=Q}Z|JcZ)xb`IkKCZfeiiK!!HCCrgNp?TlUYePo_nf?}?4%YsIttHBL"
    "L`^k3uiYa(6-TKBUUd0%`FO`s!sQjsYcHo8PQsQ(Y!b6}%s_ohTT;{1PAzBW_o~Y6*q%*~!7a{KmG?7HdvBy%j5gH;ut%=3getvBTFL2N71+Fy"
    "90$#m?ns%-Q5-HV7F0jr!A~9bNUznVl(Y}#T6~VAqnKM*CRmWgwO~@ngSd@$(vKoHlCoq>(<MdZ38R#quJ_KwQlgXsIfEewE_E9#_Mjs-Q65n?"
    "(&DpsI^G*MYRp;1Q8ns*J$ENvk{mvZ<E+zli6erzaw=CWuT!V%$*o?VPx<nUGu*gh_M82q4>KO^B8J06&U11($Dg*MYpfYOP(8uqMap5Csl1ZQ"
    "cAJ%+xj3_2sjZJ!FyW>W3PWi(Sag4)cJgK?VLe1{D{2z#Z$7GR%Sq?x^f#~P%*!O>B{@%%LeJ4a{z3P}SI<j%`y^U^clI|7>5LJ%*`8{fGxVQ0"
    "av8;-eZZ-|@5vQb4QkuznkOulTm0kwAbHBR`4&txB$d^#*~s&4*+^4X1R9<GOs6bhdlM4h9CJ#}$suv6GtNDR)g0Cpa|yhcS58o}60=<v*&u#a"
    "z9TQA8?wLN*po0Gf$o%C37ZsZU^0*eRdeFK%JBWbXynB_UMi|{JfA_6X~9ynSwWyYxP}bwu0djy3z0}SR(vO)@4vp@bL9(pyXGM^)|wvI!H^;x"
    "d2CdcN<qq!cbu~WH_nf%wg~QR;HJ5RYa2CosC&wvyHK`;{rmOv{#uT^s%(r`EJ6+0z;5UrRUk?Eu^cA5W!jE$8Tkt@m?Z+Rg-B1X2J>ycJ~C^K"
    "^5iwqno^!W{M<@hQw<I&g?cVyo;-fKa}Yyh#7F^$8s<BtJOouR8wocfOVPN6^1j+Rt=)<%fk%ojbLs1C)GBY%M2i|kP~C_zq&{s7srN7#Szl9C"
    "o{!@?aY%h8k@hMca`>()O#%UW)H=;1pv)v-&4)yWv8PKn&G*8)d!q6&BrCi|p3zLMbvEa#si9<w5kPk4ZQW-CY7)`ugQJYZnHIxfuA+fF1-wb2"
    "KjeHsGLbx7@czLNHTpz&yzd<D@k6|fEz>a_K~EZ3-r&_$je=@)2n6p4zF;0qCMHALFv^C#ai|&X*Ssy%V|=0p-;+*;5<r#2FfqMB;|P;1;u~lw"
    "Vddor@e(s~v1F0c>}Dt=^iY(O{6Nt~kuCLtJwi<JAX9*2py9VUIE<4_n?xl!ypf#VSJQP}O5msUDEBO$8ZUE}ks{E^(0ud8>IA<~Z##2NKB-cg"
    "PXY(}_mZrS^LjXq^f?xE{?4ON9_N>P8Fam=Zj%#iCD4n3Jc`H+;^~QAiCHFxp#mQq(RqR)VwmKG3G!r^e#-$|-{z!#BX(R7Fv+Ya2m3R64BpDy"
    "gx3PLB+n(?IfmmoFFAA&4eV=%HFeZKRV5yoEHpi2Fr_}yad5IYlTP!F)y(=K2l1LqLAAU`$CwaZtcAcZEq#i?0St{?Q#8sA_K4xTs_=w-(+lCs"
    "nlSOo8q>&=rv_&2IW$qDmzr*-1}v_+cg#<_csYa&VM5p0=z8YSPAqK<;4Qku=vzS`eupLdYT|IWy`5c5V+^>c(W&7%<qv{*bKgXrI27_rgu0ny"
    "+(!;+cXqMrnI52w6`kXrFibUR>A-yZhRh&+r~-zd*MWhc&?9Ux{1ymlYs%*9x`r76${Tj}n|T0f*EL7A9y)sFHJZ^4({EHWW~%FGk>y0O9lPWM"
    "GUepJ5(8#_<hRUxucpL?VlB$@7-bIEjOh4d);x1OABK-boL7mYUGT^>L9Jr06$bjuD5eb{#SESaD$*faZWrq*%M_2XK;LEPZ#fgTv-BXy1NXJ2"
    "rXF$Q?gbr6uHrs-r5bD*^V4di0RPtcL}MVeXkoYGu6(?`eW$xy%v^OIY(Q{?v<`{0<&FT|#iJuSE%LMu!GUgEejxKSKpr|bt{|O_nj;96AAi7K"
    "gCcBR<^>UQQP!I_J}zQTLnLJT^7PFLF)^xXkh)4F)Y!CPEYwQzp-{PSh8&Z<P|NddR!Z6;g4h~2(G{nkeeDts8cL*xJIGR~c)3dydUo<Zvv`xA"
    "oJ58CKTV(QG#I1l7*bM9LW-@?*$Rs!>16FJ*CQ6)t+KUa(CEb{-DQ^o1|kZ1Tdk8PKMW;zuvF7J{V<%m{hnFz_p6ZMIuRo=Z>&I7&5iO96JF$O"
    "H9eOkRNKDYq)#%JQ+!n8J_c%a$$N}pi1XNJ7EUlX`>=-kmnKe@S4Sx(Q^V*d6T;xyVvc2S4eg+~Lyw}LQYOD37YLtz?P82;G5Mrj<rH6KJF7l;"
    "G<ZUx%!bE#GMjYvegk!7=h5MWkGi482f;()+L+lryrvs!9)L0W27=zUcFXNC9R-n;n^zDsh2l&KpJm0d5+LDqf<^9vIg^iww60k*gHQ%TZc>i5"
    "*BdjuYZYd|!Y>EtkTmiLppUP~iF`R*>z5p{yf(}1$RlXQj~R6GxZW>q8CiC-)I!s;Iz{^wZcZ$e@&q^Ev^U=b-bUfjwaPOWJqdyrTU51$UCfA;"
    ";QcYL1Ra7c!p3{T0y~1*jigfPTa34gukjFHKSsIQy3mJ~D_*q0$v+}Rk6~?w87fH)my;jp7-$^vy+w8_yf@0VB&5H6$w=!YqN=Ark87Hw<$eay"
    "wbnDqfSDZo-EP2O0~@fOk?ez6qNHedgJewwx$0Y9dW0~u^FBJ_bnheLtrs()ZSK{im9f2<i2aK_cucW!jK|!4_F%IDrXLvZm_;#2Bc~d1#WpS-"
    "JNxiz#!%}rXN18T`M5~?<3m@KF$AW{t~O9bEzOyyf>wIu89j77?1_<(!7~f8Ea&F>z|BY5;lnI^B6FIW>-3hkjH>TkjGBoOHy9=52ANBz7@z7&"
    "McMKAB4?r}>%RBXd5rbx5wKbQ02^3E52?vzlcm1fGlU&y65&8O5exG&Z1YB4k;0iS-Oedi6!%)kS-f)ycA3%jKo=%&8Sh2kow3d$4NEeHF)<HP"
    "{BYar<J&`51vTGZtZou<-s?#Se}@T3(DYU}%*N+#Hh^5OK(^K7W_|W8Wf;rL7!lSCgGANhSv<EHn~eTMx7ckvX$#!`FVxVEe2hu28ax#*%Wui3"
    "#bWa#cNJ&oWarhJVA<AQN%Yn3JDhqPDI{v!7(QNZ5Tk3r{GixeG7@Lplc_+iBCM&B<$F%V^p#cJrIl2df)my3VBo2-ZdLNUTGbsNj)u4HXuwpw"
    "2tORJ?}&KK@n6!#+4r6U8MZl5%rQcivE@a>fSsI+5@EFX5;c&B@zl0%(BGG#0X=6{;)zO5O5Up9vL3sx<$P<V86|~Mp!ErJXH7A0PVvIjVk?18"
    "9Ry<C+DzAD#>^f#cxJY6c?hBvh^i|Va@}Q90S(`xWMnX1S?0Ao?d|l$b3Exdy0xm14OKEDENa(V+`si+hy;Mm2fwnO&BKnFW5sCXWjZr1o{H-7"
    "l%k-wS7;e{;M#5V_N#g*u_Ab_vNKCA9wRT#=2TV|_XStv6lp<N?8XW6VRn_^d_RE+SKqxgH=03DD>_EnLa^@%m!c)uqX(14uDiQhg!#S8^ZVUo"
    "fg2chT4YDGlE{`b&8NrrLWl+uYjN^YB{xYDp}_R{Is{5HFby%%I6+!X<F8^@(ps-{(KreN2|Sndg1rc?O679^g9K;c)g+n$G(I5QDa3FpeFWhk"
    "fOE3uVdUZg6gq@`{k9_}1fn_7n}|^~uYKxNHZMUbOYOs|7D<;jf>uG3Hf5}8m_+8+j2X`VNT_E?V{{pHe=o>HW<Jqf$&DRl<FK17bZ`w@S>}9R"
    "zts<&F$=>Pcnt{%JXZ0E`F^Ks!#%Q&>ltx>;Xewc`i1p0?LH<!aAInjS`{Oh4h)#_y1@2+5M#B(owC`g-Ljp)GLzYWnPNGvWx_|Kip&fO%OWHf"
    "51HYD9(JWdd)M1J^YfBl8OJY59OSS^DC29Gm=e(;v@m9^6!KQG#MUa448PDjXej4rhJMb{rZ;U7OFt%tmLF=m0_195X>&xI3vY?PPS<IPIMG%o"
    "S^lEpFa^$;^`Jy7B#)&6Sn=gkMQA?abh?jTAh#)Ggh<_5{8RdHF_Br(ZejeQ+BPZk4SP%$n0YB=#ZyGL#emhGN%G?TKj%^{zJ)PKmVS`GVVVQG"
    "VZd6~RFj0!N@-1l6|0y_-7rzYNLYN7leM8DHkV5UtlimF(6b)g+S`qJK%EO@u$kB8(oGkVURiAuzjO4qtX`KEVPpJlJKJx=FT{phju^tacpnU>"
    "M|^OCPm6-j=?4n-0(EO^9qumaURBo??DKf;vK`nk1D6e!P#i&pS#fd`RV|tLms+;!$26F%J|{jmS9+Y1JWwKGFH=J>RSQ^qMmgIY((FmT18a62"
    "2#+S)Y>Q}J2NJc=7j6kF&I4dwuqtaqJ_kLt_fSe~Zt>XaptWh=*0k;zFiX;dj1C(H30K{%*}i7X`tWlSGZZy=W^2{LIz(JW9kERpQHMkg?>5>{"
    "9hm|4Ox_(6$vk1`YrL81n;^4UOw9xf)*Pk;9bZ`kXM&w^@!2D`(0LsME7t1kik-1WWu=Y!WKoA0fwio;)BB~{6uN#RK0av!8pr)ETpFktpRbt9"
    "NFIg>f=vNN7mSc63TTEy3A`oEI-!WC&v1q}t}QN`;I88xlJTOclh1Iz$Q-6wf{j0nJ&*q6GXr24;En(*v?&eItWn;S(NT&d8Tz>b7oTGWPUQuO"
    "k=;sKCB?niX9cmjzSCq4>V9+1CaNbBZYpB5ghs^ZnSsYDAz*aiV^rN%m>6Ltok8|Im5lD{!c&UH-B9x*pJi0zlL-|4%bfB8?HKKtuJ}2k*rFR{"
    "&rM=1FpTOrW{|A~#2$z}=GRA+Y&l-SIuNWfu$3u&F9&6ZZ6(g<<#ZF^ZqjwSVx%=_R+L~<UxkA=#LhD)oK$e|W7}r&HiZ-F*_2ODI7S#wbBC{-"
    "&pXd1*wE4Pjg7I{?a5oOOt40&%~66A9k1M%pz+I+M2(c;L&lE#8#A*9pUkvY%p>VEBR;LwWqzjG6lWHt<?|_u=j$8|PsyHk1TT|SG^!~~Ikg<V"
    "Y;XaHc*ITj>z3F?fod3}TER~)stxvJwKkY`vG&+R;l@J)!ylfSgbnGTyt_^w@C4{dPbeQ?T8Joo?LRP1i5yMz6y~<kBJ-!AmbuTD(l(>$xNH_M"
    "Hc*q9nUK{m52g>iN+_Z{bCBvHgpq6+vGE4l91!>U^`x=(2CY(EoiYIJUoP#3uh;}-8;c~p46B;S712-2!bGVjOvtz;X3c{cR`p<yFTg02QxACX"
    "5zjky5tPU6@=#4ydNMJcTE-PQd3wIBmwj@&Bf?FrStVw+gdK=%hNe(SUyt?697kRMw~;+LOHCtNh}6JmP+&I2fg?bo>*;`6$0u*YpbSF8IT3>s"
    "WGx|1oH*_G7#`lD$F8v&!7&-XCy)3Xq>>E;Y(7{FrkS`Ei;m0_M+lJ`2D<1e{psznT$}v4(#-}E*$6X(O15s~IWT2VmP(%SHm3mFhC&Z1Kfif8"
    "WU{cwv?EiCMhR*UZ;@&8Mz~4aqV9bEe$q0pwa#n^m2GCvXs*H>GrkCmgdI*~M9eS2eU4-0_JJ7Pi9)pTb7M6X!gbh!o>H|-k_LuR?t~N)lO6Pg"
    "${T!)sXwV)o|C9(WSOkP9(P5OfI^0&6Et#GF;a!H37Q-w6tm~9ofKIC@#?<I$rWjZM~5GQcCVb?Ndk^fs_T3eEhQmLi7pfat4QfFhgf!`$458i"
    "E>kqRD>@Xhk8^YQB#SW|B_)b+aEn+3*#}Xf-wcEnRZ~mK@v3hh3ac^>=)+M>Vj=M$ZmDV9h#}S=FRI$cssRQXCF*D(8~xvtfz0e)O{nD-jO(tM"
    "4!}d~LK25<EJhPTy<_$i^RQ&3Z(8xA!u<8Kr&5TI2ThEWEs}~oC({CB#VIz_Wwg}L?{q-TPY?;4+`I*BtaD?b*^Qlt#^ygf^xc_O%Fvd@<gp%_"
    "A}ak;LU0rkWxvr}zp4eFk@$?UX)B4_`K8*<qalGwzBe;%T?KqLFmsQX2PYa~v^|D3s0#DWo{77{Hl1aZnP~+ZLiOt2G33T$h675Vhu!8*PLDjV"
    "W`3>|O>#`(nMQ~U#?~S6lx*+r$KdlbqMgu%cr?!tqx$-_c`8%`b2V}UWbN*GJ}H07+F)G1(Y)k2Y;}-IDj=HYVGan9(Jp<W;Z`l<s;#bahq4ng"
    "^t2OP+?LX+3^zSp`>Gs}LjxHlH8CS%nHcEdG(-8Of!vO>P{}JAGfRu?3PiW0`*(=>22Gg~ZPO?r<t?LSbQ^R=CP{HvCfo<(tgGLnfu=467|~i*"
    "HVD{_V0*_QqJF;b8IANv35_s}iHV6mEuZv@e*D(SAUG?>cx4vCKdHkH6D-S!dg6zKK=o=JRb2BSB*@EXKK^BxK{P@wTM_0}r#TegG-js_p*_ns"
    "h^O~Jh}p`?TtidOjxxe%PqLVv>6*)9_CSK=!sIh+f4&Aej2oRl<XlKSal{Z|dlyHMMYarF1vqRrEbIUj)K6`<m16Fl@by_Jlkdp3O5u<RO4D5x"
    "p*cvcit)kCgBAEkkR!hGqFTFylo}8on_S5oNOxDV<mPvnXFaa6xoH5+T5gDQn0J$7;uZT?o_vYQpd00(J@@$KTjM}t4gqkl6!*OOdL!47JX~Yw"
    "k;yKD5mbr%bW)Km*=DcfI3*Opd!^L?G~&CeSqqNp$z&%Nh|@f5)`L-}z-u;yki#L~^;gE(h@C6RHO%-D@PHaliHy?Dw;`N*YhjRqsAC^xR~SLM"
    "Lx$vJ=u?GT4W@Ycv7@XEW;A{Jv<&*bSe~66+(V^qbk&OK5wi<dU&>5kcZ<yY?%Oh_Mwn-z2XnkI6B}d>n%D}^c(aaZkkrt_MY|<OqKUy-L#WI}"
    "IOf5;*4|{TK0%2@Jebkirxr?REPYX&-F<;<r&6Zk4#<|8+fcVc%j@o#J(B`&ni{TC%^Y_A?O_0iiC#NGYlJ5wlidOk2v1q^&vW5G8A$C{-B1st"
    "`obV%U7Ty@P%tQ%>X3m8hkiQ4a#^lCH)pekrVV<Lv_Tp~^Br3nm)!`WYO`J3m*<c$2yzkH-Ot<`f`t#XD&{W4pCan9FrxhU8Z5xoSOMF3nRQH;"
    "q>HU7Dngdzs;Th)0@rnzFrcaMR8zrBWr~b*LwCscVV)u0Jc)VGV;VyMoK*H({fLypD_m=e2s?XlMyXdH+(0S?kJQ)n9kdc#vLl;njGGwi-9wd;"
    "YbiQ*eU}kvYmr$!&7vM7n>MUO3u#^i+gRL+cl|zmw|RXxir^{oWH>kF?SV$TP`)5Gkme@PAg6LRuhouyl=i)2v^q;1;`^2!dc+JGwx|P`@zgrg"
    "r?Ajz$1*1ewcRjh&Z%tMGS9{*?uNEVL*|qpky}cAAas;&VXs)%t6V^YnLPDV!j<iVyzNdH%|m+6Y$(&RhR_JOlu<_T;HlG&<zfz+Is>tkLON=g"
    "xn{CwQqr3z6=|*q3^TFd!Nkix+~r~bvb&<V5)65LA24O#*<CqC%%r>`N)^Yb_o*%24aBTHA~AbhBE%Upoh1u?`Fe~Q=btUL4YUu_D>x?N-6*Ss"
    "xJ<8v32~onyiZ)(&)?wGy|kz92FB*A5B5i?Rc=aX-(ebJ8u3N|US=ktWy0>4(FxC)aF@}_bQpQ?9qy%h<st+cZ}XZXJ~-tOdEQJu{mI3igLIOX"
    "%pButW*O`n<U0kUg`5QI#P%XnVP9c~rme+3$ne54t|WLtiJIAJve<n0neUgdNcgC7(TTHHoo90kgj`y^&zJI=Fj}a%aw{zXu3#vXx66joJOVMy"
    "Tng=(*)~B4hg?=hHhCQNb0)}YY65M>^kKL{YD>O~Y_KFxgGOlnMe!Mc_c0zb8eJ<!7Jt@S;*mEXN|z}VKp{9QO^BqJIGCwvZ}DznL?(@m9VGLU"
    "n6}eI=3c2KCDP=`59Po8^=Pf_c^9}8*W|Ei#9!AsK;%&37NUl!)+O<)n+Ny7!~>07h3@s+9pK|?ASSU(G5uwWhz4;u9-x_ZS%SXPYoQt0{dUYa"
    "+du>8Z2B7{tlO=+>P>r0J0DwQE+F>ERPWs(ihZI*^s^EHLvfnA%PCcnt&iQ@xSm0#w)G98P+wvo^lq4yFei;>PO8k^330}y5;wltw}1QVVQ+2V"
    "EqGqLoonvHHW|yq!BzBIb~L+Ugns+=<F(zJ!xX1j^fOzlO5`-WaYXDCX&jl%sVJZKVH)C_Q-O4dqIZ#E=DTjFqY*>|oG13we8#3#A7i5A1~96w"
    "-I5-7Lt5ZDq0;6ygldZ?#LUx;mRIeGNNy~z!AAGhN=<R&Z=qV@lsN69R$-A*+baE1qHd#$w!CWpSgVC{8{&KhDD=S%F>`~&<*QewZV<lFePVQZ"
    "tHhRL0jjqS*lwEg!x~E5K%=Z6cdE8Q-~9>6Ht6T7Vxgk_vABN7VsZV5ZP|f%Rqm3T+83CVuj6I3fZ}0<0=f<=#g8B5&nJ!QWz}7jt?jifg5&nG"
    "=Uj1FoQ&=b_|k5`Q2w&J@<87jOMZ60z95HhG<At#6Kk^3O|ZaZ5m(cbavILU<n+QdO~=SHfyHLm<PK7QPz7cI*d*jZ56s+a7+@C8lOR8!d)CyE"
    "ri)K`*W^1mE`L`5=`3s>4s(tM5ku;c$B=T|F@gfr>KiwIaF(E9Hedl7DlP?PBq>agU7VRcLEgcKwagziJ0N;Y4c?J@z@sh}moZB0{9vLrlyWe0"
    "GTI-7J2eON>3BQ9mesHE_~4j{55h%L*Se`*lmW)lF#&$68ORLCo6-*m9Y2j0LM}cQv%2DA84(wch4sH4i%);u)=3c)?oHeuu9^cl^dw|c91oYp"
    "qm`2SjS1HP^Ps0PG&({lg7O^ordSlKJ*Hi)CGYH3vd)gL?>sZQkhjFQW>e^i@z8kKtWwHK<)%Q=xVouk0TbOMla_2Dwo(h2dq{eomieAO$|k~Q"
    "TN3XryBsCLTh+_*Me?G4Pt^;3`RN|flpo)Nx$=`ug``6Lp4?OW@?%9+UtZroP=0)~?aS-?Czr393voe^^0WT5IRWCDY=`Ib&eo|NBN|WTqnxd?"
    "j=;E2aq%MS%GYxNnaGkE+3H?9BXS1OHSL-+cgxCz?F>~jmOm4-k%Xh8opZ^>@4h{(9|S18NY2X@Ho?jBB*)BD-7GUvc5{qoR4}utw%VGz(&con"
    "6W`RHQr-_cN+q{<)clZY3DpIWrN(x`G9|0SL}n`6aFljF0Fxq>srycM9pjMk1-=klieWu|dFO~HA77b~#dAyOc5_NV5}({(ma|phpl2Nh=`6;l"
    "MlBD!TG*k}>Xa0O4fAN^39=4$=bFWKO?E?y`51{UCBRS)d|^(5<ws2|kx+Cn7!8@!E`{Ez<kkgh{U=8I{o!5w$3H~!!BLLEft1k_GvSk#S00*}"
    "&>fkCm<hPFylyhq@=HuCvbEyNkeEwvJ)t;G8e;G&$phni3@tyGqpPyn?Be{hJfV?^abDUWdqAk@W^Wr3`stmC^{n&TXn=1RHzQw9dP28?wwhsD"
    "w8-eoKUr}b63=uiZbP}KW%~-Am?>y_Lbs~7lE3fCbkgqvTiRXqyFejcX5dK05&69_PFYPA`i*9LBDc20xjvX4PY$9=eD^oRNgY4O!zy&!Ut9ja"
    "k_Sdt{!q7P@ZQY>=MVB1oPU8r4kl@0W{R1%JW<S;-)VXMfdb`6_8WcqTN(wc23-eDO!jE;O)p$m!mE@FO?h}5F`5?nym4Dq`II!lFB8GNmiIa2"
    "wWhf9V?Y1Cyy_Z3im#7;eh^NnEe)HTx@%%_KfN@O@_sz9IU&4DSw}RAwwguWsxk*%IN`c&Q*iRW;vJ(fb%1Bf@bin$8K1XVqq3Uu%!xN9f?GwV"
    "InW2?<<p;*-)4sgD(=A!GbzOxH<=DtbV68*l+@~0-cnm;{=UQ^lXou;QI7@y6Mb(3XlHthEI76xvmG;t9PeHt)bmR9qTdoKixvTTSuyaL2rVZP"
    "NR_Rd$d?rPE^@VUtzf}G1)TBDWkz~O3{0&rIpWENqR1rB5{JnNZfDzW1s2bag@pXPK#RD4H&+(1Z(}|^Kg_4s6W(QS7pob+5_nR(XKf|nu$1+&"
    "10Eev3YSiaSk+Z5$<Z{=4>LymqOt=><>SkoR%26<2M<6LQt3Y_qI@dpp<xtiftlV_F`~IP)bc9RxCT&Z<U2ywzsWb|^tzdnE&=P%tBaNgl~uV5"
    "*jcY)WL3#BNk8OkZd_$0fWXmd*(eMQq85G%pp#^>7D~M_6d(_V)r^JnM`NEcsUSvs9Yi~5fG5)4mUI7_C-X^>7>Xw*mhv4@ly6qjy|uuDkw~JE"
    ";(3~3zQ;NQLQEV(C%`_~GD~@-^tGk@$Xdy0qjv|VDLwHX?aTX+L-njdtj(~403ja0;~oNFuGqlk;~2+ik4DxLSKweBYiRpphU(CS#k={{6-uWp"
    "(~3~}JfslPdS))CAtr_(^^@f5EfnP<B(E*=dNi@l2Ml(Vm!VY=B)lmfK4YEgbZdF9NJzsY>S0O9cM0<nHU%^Oj>f;h@nV`QlC3VPV}+8OhVA<7"
    "aOy(^zIv=Fiu-2^1u@$3pvX)Hp@>R7!Xfa^Bda19W+r&b$YF*Hi!u`(2_=*^T^Nc7ZFyl<&46?^Pj5pF12Ma|=0b3ck!5zGFvOFQQJvETh#FM?"
    "U?PKx#D@=`-Gy3a8Ae;9NZeW$W_~f{w_*qBmCGv%G&Gqko9m__7Lssca+-7!@1%24dCdyhy8XdT%9mU3bkQ#8a5oTP34(^1^oAs?!pwR5;DiU0"
    "G!V{8ytS!`X+weZ=t}lj!!O2;njR~O*iui-Vma{4leSe#aZ~CT#bJS%IDLYn@E{HvW#S0UFUF+2>Sl~H)hq8lBvn0Baw5s_5G&cz``3zM@QOF;"
    "hS4?*8s%f?sEJA(7x(IM2js^W1>-tCAyL9{m4cC!SD559<uwZnC3w@A<TS+Gz@`DFRwGUMseDe#D{LZa>eDmH!ZXctmn?OeX<HDn=*;FCVjO3v"
    "CuT8yI6`4T))5m6vZlOtdT%J7`jej3o&&6Y!<>^TzNwO^^MoTA)cJFU5`$dmJTO(qb%bv3*t8F?q`b;<t|O)|1s$Q=JaT#M<^kpBo_B5e`qF9@"
    "<rNRJr2NnM_4AuIv$DAwvHUE?5Kl}@)SB}3rCgM|8=}N;Fxoaf*utgqzh+ooB|B7Lr=2v}mCm2oBBT0(EyaHx#o6u&=H+@&yk5wRu0;YMbZSnR"
    "_@DxRPA%cu;<FoNTV8qaY)V18#tiavtCzO?#N-7Pe<nt5Iqdo<mj@4=%k(0U%5QV~6IA+Ty3X&<KKs!6Edz@t6WT@7yf5I+=}q?tXMX=PJfp7!"
    "<({6tVx!_Z-#rSbT=QEdg^aLboO~9VFCPNvq>%<uXgV2WB9Rb4Ctx(lI3di{=EM%Ny{}Q0?X;Fn=N?HCj;j{PLwkpg&=1Bug8$WI0^jt5SG1v1"
    "<tZ({O|K@kxcc_fAPOBKgJ@RLLSFF3XAuE(x~3lKLa~`CGClNqL^r1h0zN2D2=y#czI;$ZWiZeq3WL%XQtvz&Q5X(jK=mR~0Z3Eobvw_39)^{("
    "S1Z;bK&Qe)fXenJr@%G4$;p|=56C!=uR9i12UTs8@<iIYRMBqOrKtSm#*2!tUf(^ry!O{sZ|gPv@G{9@#uoSLp;8&b;L;&O?<hla4@55ocvQ5L"
    "1*x}d!R1wUEfjb%zWL>6n6m8Zl17Kkv8Jk<ezrF73netp91Y=;vc+gyr9G>+oQ_<h7o>#pw5sK29#^FN19^ATrAHSC{gl#04<Y4s&p|DbQf?tV"
    "+@MJ+4G;y+?=vfO%<vl)?F%>t7WKKdLEc>MBs4OC)5W^kimS1Sme5IdzJ5}a9G&Evv%XC|1ZeU2y#|Y*Rztx0JkH5Z))Kl#MN{CSd^DOmG}gly"
    "SPr^VPK(pUHY=|4il9i?@*`me-Q>!pS{qcbVbaCM;u{3lxji(!bYvv#8&#s&jkGR8c}Uf0lM~Q3uV5)=8>%~ptH!94e1Nt5`4fYE+7cjT^e*D>"
    "4WgvqW0YZS1wJV4e|#!G)r3L7^O%E1eO?2z<s^uw_oh84tV{#}Edx#(2@E{=j;M#7<`3ft%^6P#&H0##=!Ev<Gh*~35R~Tw-XRm&8WSKcw-%_Q"
    "W-TH2A8M6RAr{@NMe(#_rUFYQwlWc!YV3@eDwtb@`TjvA(LW+=Sfz{2q<r}F7akHbDPKRrO{Pgy>FsTKGwRy3VoT4u!T7~Z?XX@w-63q3R!>}j"
    "O+P{6X0wFoW#P{D-J2;NJo4io)ZvTE=%TnIRbn|6ehD7O8`N2)U_!mCBSNEPZHbv8mqblem^IMyy2(*ANGh|2mY6@7wZts)SO?56dMz=H2h<Ty"
    "rc*8d5>*qlyz1C1<uz6TD3iK)9kw$>x8}CAMpdU|)rf7%$+|V_S2O?UcrWZfz{oWu<;^g8K%d|HK^Hv|1rebLhSm|<ZKe{sZDvzHiPEIz3WKf|"
    "m_MPmgnBYPI2OxA@4?Pj3GL2@h*>DKj!17;$_e;jcikR58+XKMHJcd%UiQI4)o;gbc`@3WQ2tPV@+^2-18DbqD6dlkw#3YO50}^2zR~itxcP1Q"
    "H0_M`_fz>p`}_J6anWi$8z4>UFp1`KD9Dn>itOIzUocmz;_{*N_N4sJ*Y8hlj~SH@!CJc0Twar#>bZ)R*2@anNMvH-hl-!Zy9a0BhTpf`Y<A}7"
    "JoWjs38IVq`>*zEM_r$s&Q~cLcwb)e(AE^68b~zdr&`CRyz(Sg#oa@tL95bUmq*2I*#@oZ=M@h|P5FFYE2jOEi*hahvf4!(%jb)b(|vA=imGi*"
    "I;E#O=EmM0RHbEAHCy~JkD4yOc9Y^Squ(p<yUD=?A8ngs({*n>t;SZRmIv=hg?Uzw%%u7Tm_Bk5Ah@)&{w8M1=o}RrNU^72Kxfy~A#+K(B^07`"
    "K-Rbs*?dPHn#C4CXLidKAIXTNxHhp3MIL<gmJN0ul!t!O1Pvn$h%4RjnPY~`RVW=Y)em4o>1d1@of8)&RM%@ls19{RfcIqWE~8>}rh*+azce?5"
    "Zs8)}*_2dW?`(Bm)``OvPznao-+A>`tH4C%RoAKHPYq&?;($W_*NQv^q`XpbMhI;4WK@Jg4Mxf<4ou>6u3D&s&{$Qq#N6AmCB94iDQ&AD9FG~?"
    "HyU7iERphx;~SM%F3^V1Er(oQv7k|T?Axg6QkC|Fl-Dm$C_fE$kIE~(x-+oxmeGpR0~3&1{1%r_v|*ds&nsQPT43e^Rx&j`l1eG0nbrwN;d0w&"
    "Dz1tea6-3(;Q$qyg;~q%mQ5`mT3^+EMoFZ+6=E1J0^A!BQbd|Lpj$e)yk_YjYZ3JrWLpvK7-SO;?HE9Ll_HpwpSyA6^17|Amj5|Rad|D*;`-s*"
    "&=i_BCt7pm?x9ADLJi6OD+Z^TMe_6|bDDb1<l@Tjt+o`}UysE}Bt1JVuI$XTPHsS>Q%CVeHqFdWr4{k>N@=D22g<&pkw&X}S+&B;X}74qQa@YL"
    "RMD;NR9d-GQ)%5gEnd+Y`K9-v9tpLm^tr0LTlLO_N-tg7@lk2r+AO6{s~#NfQp=^29#+?ovg9=*S&m=L(40SQWCyYEU33!)|22P1j0yJ+w#eqn"
    "xnr<GAXwx<gNh;H7=u`oPpH$P+6*yt{Fpy)gMtBGHn4BF+Z-<l6n+M$xqvwsjnCV}ZZJ8+so$@dsP_2A<^dK3q5FTxE`bC"
)).decode().split("\n"))

def placement(board):
    rows=[]
    for y in range(7,-1,-1):
        row="".join(board.get((x,y),"1") for x in range(8))
        rows.append(re.sub(r"1+",lambda m:str(len(m.group())),row))
    return "/".join(rows)

ANALYSIS_CATEGORIES = ("Brilliant", "Great", "Best", "Excellent", "Good", "Book", "Inaccuracy", "Mistake", "Miss", "Blunder")

def win_chance(cp):
    """Expected score (win + half draw) using an Elo logistic approximation."""
    return 1.0 / (1.0 + math.exp(-0.00368208*max(-1000,min(1000,cp))))

def expected_white(item):
    if item["mate_white"] is not None:
        m=item["mate_white"]
        return 1.0 if m>0 else 0.0
    return win_chance(item["score_cp"] or 0.0)

def eval_text(item, perspective="white"):
    if item["mate_white"] is not None:
        m=item["mate_white"] if perspective=="white" else -item["mate_white"]
        return f"M{m:+d}"
    cp=(item["score_cp"] or 0.0)/100.0
    if perspective=="black": cp=-cp
    return f"{cp:+.2f}"

def build_review(items):
    counts={side:{name:0 for name in ANALYSIS_CATEGORIES} for side in ("white","black")}
    move_scores={"white":[],"black":[]}; last_loss=0.0; labels={}; details=[]
    # moves made while the game is swinging count for more (Lichess's method)
    chances=[100*expected_white(i) for i in items]; size=max(2,min(8,(len(items)-1)//10))
    windows=[chances[:size]]*max(0,min(size,len(chances))-2)+[chances[i:i+size] for i in range(max(1,len(chances)-size+1))]
    weights=[max(0.5,min(12.0,(sum((v-sum(w)/len(w))**2 for v in w)/len(w))**0.5)) for w in windows]
    for ply in range(1,len(items)):
        prior,after=items[ply-1],items[ply]; side="white" if prior["side_to_move_white"] else "black"
        before_w,after_w=expected_white(prior),expected_white(after)
        before_p,after_p=(before_w,after_w) if side=="white" else (1-before_w,1-after_w)
        played=after["played"]; best=prior["best"]; forced=prior["forced"]
        loss=0.0 if played==best else max(0.0,before_p-after_p)
        is_sacrifice=False
        reply=after["best"]
        if played and len(reply)>=4 and reply[2:4]==played[2:4]:
            square=(ord(played[2])-97,int(played[3])-1); values={"Q":9,"R":5,"B":3,"N":3,"P":1}
            moved=after["board"].get(square,"K").upper(); taken=prior["board"].get(square,"").upper()
            is_sacrifice=values.get(moved,0)>=3 and values.get(moved,0)>values.get(taken,0)+1
        second=prior.get("second")
        alt=second if played==best else before_p   # best line that was not played
        square=(ord(played[2])-97,int(played[3])-1)
        recapture=ply>1 and prior["played"][2:4]==played[2:4] and square in items[ply-2]["board"]
        sound=alt is not None and before_p-after_p<=0.02 and after_p>=0.5 and alt<=0.97
        turned=alt is not None and after_p-before_p>0.10 and before_p<0.5<after_p
        if placement(after["board"]) in BOOK: label="Book"; loss=0.0
        elif forced: label="Best"
        elif sound and is_sacrifice: label="Brilliant"
        elif sound and not recapture and (turned or after_p-alt>0.10): label="Great"
        elif played==best: label="Best"
        elif last_loss>=0.10 and loss>=0.10 and after_p<=0.6: label="Miss"
        elif loss>0.20: label="Blunder"
        elif loss>0.10: label="Mistake"
        elif loss>0.05: label="Inaccuracy"
        elif loss>0.02: label="Good"
        else: label="Excellent"
        # forced mates: the win-chance curve alone barely notices these
        sign=1 if side=="white" else -1
        had=(prior["mate_white"] or 0)*sign; has=(after["mate_white"] or 0)*sign
        if played!=best and not forced and label!="Book":
            if had>0 and has<=0:
                label="Miss"; loss=max(loss,0.10)
            elif has<0 and had>=0:
                bad=(prior["score_cp"] or 0)*sign>-800
                label="Blunder" if bad else "Mistake"; loss=max(loss,0.20 if bad else 0.10)
        last_loss=loss
        move_scores[side].append((max(0.0,min(100.0,103.1668*math.exp(-0.04354415*loss*100)-3.166925)),weights[min(ply-1,len(weights)-1)]))
        counts[side][label]+=1; labels[ply]=label
        cp_loss="mate position" if prior["mate_white"] is not None or after["mate_white"] is not None else f"{max(0,((prior['score_cp'] or 0)-(after['score_cp'] or 0))*(1 if side=='white' else -1)):.0f} cp"
        depth_info=f"d{prior['depth']}→{after['depth']}"
        line=(f"{ply:>3}. {side.title():5} {after['san']:<8} | eval {eval_text(prior,side)} -> {eval_text(after,side)} | "
              f"loss {loss*100:.1f} pp ({cp_loss}) | {depth_info} | best {best} | {label}" + (" [forced]" if forced else ""))
        details.append(line)
        if sys.stdout is not None:
            print(line,flush=True)
    accuracy={side:((sum(a*w for a,w in v)/sum(w for _,w in v)+len(v)/sum(1/max(a,1.0) for a,_ in v))/2 if v else None) for side,v in move_scores.items()}
    return counts,accuracy,labels,details

def off_centre(img):
    """How far to move a picture so its visible part sits in the middle."""
    cache=analysis.setdefault("offsets",{})
    if str(img) not in cache:
        width,height=img.width(),img.height()
        def clear(x,y): return root.tk.getboolean(img.tk.call(str(img),"transparency","get",x,y))
        def visible(x): return any(not clear(x,y) for y in range(height))
        left=next((x for x in range(width) if visible(x)),0)
        right=next((x for x in range(width-1,-1,-1) if visible(x)),width-1)
        cache[str(img)]=round(width/2-(left+right+1)/2)
    return cache[str(img)]

def show_view(view):
    """Switch the Analysis page between its hint, the summary and the board."""
    for other in (analysis_hint, summary_box, analysis_body):
        if other is not view:
            other.pack_forget()
    view.pack(fill="both", expand=True)

def show_summary():
    show_view(summary_box)
    summary_sheet.cv.yview_moveto(0)
    summary_sheet.render()

def start_review(index=None):
    if index is not None:
        analysis["index"]=index
    show_view(analysis_body)
    show_analysis()

def step(to):
    if analysis["items"]:
        analysis["index"]=max(0,min(len(analysis["items"])-1,to))
        show_analysis()

def arrow_key(event):
    """Left/Right/Home/End walk through the game while the board is showing."""
    if not analysis_body.winfo_ismapped() or event.widget.winfo_class() in ("TEntry","TCombobox","TSpinbox") or event.widget.winfo_toplevel() is not root:
        return
    step({"Left":analysis["index"]-1,"Right":analysis["index"]+1,"Home":0,"End":len(analysis["items"])-1}[event.keysym])

def pretty_move(uci):
    return f"{uci[:2]} \u2192 {uci[2:4]}" + (f" ({uci[4:].upper()})" if len(uci)>4 else "") if re.match(r"[a-h][1-8][a-h][1-8]",uci or "") else "none"

def player(side):
    username=(analysis.get("game") or {}).get(side,{}).get("username",side.title())
    return username, "you" if username.lower()==state["user"].lower() else "opponent"

ANNOTATIONS={"Brilliant":("!!","win"),"Great":("!","win"),"Inaccuracy":("?!","muted"),"Mistake":("?","loss"),"Miss":("?","loss"),"Blunder":("??","loss")}

def draw_position(event=None):
    """The board, an evaluation bar on its left, and the players' names."""
    cv=board_view; cv.delete("all")
    if not analysis["items"]: return
    item=analysis["items"][analysis["index"]]
    cell=max(24,min((cv.winfo_width()-26)//8,(cv.winfo_height()-60)//8)); size=cell*8
    ox=(cv.winfo_width()-size-26)//2+26; oy=(cv.winfo_height()-size)//2
    draw_board(cv,item["board"],ox,oy,cell,item["played"])
    share=expected_white(item); split=oy+size*(1-share)
    cv.create_rectangle(ox-24,oy,ox-10,oy+size,fill="#403e3a",outline="")
    cv.create_rectangle(ox-24,split,ox-10,oy+size,fill="#f4f3ec",outline="")
    cv.create_rectangle(ox-24,oy,ox-10,oy+size,outline=PALETTE["border"])
    cv.create_line(ox-24,oy+size/2,ox-10,oy+size/2,fill=PALETTE["accent"])
    for side,y in (("black",oy-15),("white",oy+size+15)):
        username,role=player(side)
        who=cv.create_text(ox,y,text=username,anchor="w",font=("Segoe UI Semibold",11),fill=PALETTE["fg"])
        cv.create_text(cv.bbox(who)[2]+8,y,text=f"{side}, {role}",anchor="w",font=SMALL,fill=PALETTE["muted"])
        value=analysis["accuracy"][side]
        if value is not None: cv.create_text(ox+size,y,text=f"{value:.1f}% accuracy",anchor="e",font=SMALL,fill=PALETTE["muted"])
    icon=analysis["icons"].get(analysis["labels"].get(analysis["index"],""))
    if icon and item["played"]:  # the verdict sits on the corner of the piece that moved
        x=ox+(ord(item["played"][2])-96)*cell; y=oy+(8-int(item["played"][3]))*cell
        cv.create_image(min(x-3,ox+size-12),max(y+3,oy+12),image=icon)

def show_analysis():
    if not analysis["items"]: return
    i=analysis["index"]; item=analysis["items"][i]
    draw_position()
    verdict=analysis["labels"].get(i,"")
    icon_label.configure(image=analysis["icons"].get(verdict) or "")
    quality_label.set(verdict or "Starting position")
    move_label.set(f"{item['san']}, position {i} of {len(analysis['items'])-1}" if i else f"Position 0 of {len(analysis['items'])-1}")
    eval_label.set(eval_text(item)); depth_label.set(f"depth {item['depth']}"); best_label.set(pretty_move(item["best"]))
    move_list.tag_remove("now","1.0","end")
    where=move_list.tag_ranges(f"m{i}")
    if where:
        move_list.tag_add("now",where[0],where[1]); move_list.see(where[0])

def fill_moves():
    """The clickable list of moves beside the board."""
    move_list.configure(state="normal"); move_list.delete("1.0","end")
    items=analysis["items"]; number=1
    for i in range(1,len(items)):
        white=items[i-1]["side_to_move_white"]
        if white or i==1: move_list.insert("end",f"{number}.\t"+("" if white else "\u2026\t"),"number")
        mark,_=ANNOTATIONS.get(analysis["labels"].get(i,""),("",""))
        start=move_list.index("end-1c")
        move_list.insert("end",f" {items[i]['san']}{mark} ")
        move_list.tag_add(f"m{i}",start,"end-1c")
        if mark: move_list.tag_add(ANNOTATIONS[analysis["labels"][i]][1],f"end-{len(mark)+2}c","end-2c")
        move_list.tag_bind(f"m{i}","<Button-1>",lambda e,i=i: step(i))
        move_list.insert("end","\t" if white else "\n")
        if not white: number+=1
    move_list.configure(state="disabled")

def tint_moves():
    for tag,key in (("number","muted"),("win","win"),("loss","loss"),("muted","muted")): move_list.tag_configure(tag,foreground=PALETTE[key])
    move_list.tag_configure("now",background=PALETTE["selected"])

def draw_summary(s,width):
    if not analysis["items"]: return 10
    cv,gap,items=s.cv,12,analysis["items"]
    # both players side by side, one row for each kind of move
    s.card(0,0,width,436); mid=width/2; reach=min(mid-40,330)
    for side,sign in (("white",-1),("black",1)):
        username,role=player(side); value=analysis["accuracy"][side]; x=mid+sign*reach; anchor="nw" if sign<0 else "ne"
        s.text(x,18,username,14,anchor=anchor); s.text(x,44,f"{side}, {role}",ink="muted",font=SMALL,anchor=anchor)
        s.text(x,62,f"{value:.1f}%" if value is not None else "N/A",28,anchor=anchor)
    s.text(mid,90,"accuracy",ink="muted",anchor="center")
    for n,cat in enumerate(ANALYSIS_CATEGORIES):
        y=136+n*29
        if n: cv.create_line(mid-reach,y-14,mid+reach,y-14,fill=PALETTE["grid"])
        if analysis["icons"].get(cat): cv.create_image(mid-54,y,image=analysis["icons"][cat])
        s.text(mid-34,y,cat,anchor="w")
        for side,sign in (("white",-1),("black",1)):
            count=analysis["counts"][side][cat]
            s.text(mid+sign*reach,y,str(count),12,"fg" if count else "muted",anchor="w" if sign<0 else "e")
    # who was winning, move by move
    y=436+gap; s.card(0,y,width,y+214)
    s.text(18,y+14,"Who was winning",14); s.text(width-18,y+18,"Click a point to open that move",ink="muted",font=SMALL,anchor="ne")
    left,top,w,h=18,y+48,int(width-36),146
    chances=[expected_white(i) for i in items]
    points=[(w*i/max(len(items)-1,1),h*(1-c)) for i,c in enumerate(chances)]
    cv.create_rectangle(left,top,left+w,top+h,fill="#403e3a",outline="")
    if len(points)>1:
        s.pictures.append(area_picture(points,w,h,"#f4f3ec",1,1)); cv.create_image(left,top,image=s.pictures[-1],anchor="nw")
    cv.create_line(left,top+h/2,left+w,top+h/2,fill="#8d8a82")
    s.text(left+8,top+8,"Black ahead",font=SMALL); s.text(left+8,top+h-8,"White ahead",font=SMALL,anchor="sw")
    cv.itemconfigure(cv.find_all()[-2],fill="#f4f3ec"); cv.itemconfigure(cv.find_all()[-1],fill="#403e3a")
    for i,verdict in analysis["labels"].items():
        if verdict in ("Brilliant","Great","Mistake","Miss","Blunder"):
            px,py=points[i]; key="win" if verdict in ("Brilliant","Great") else "loss"
            cv.create_oval(left+px-5,top+py-5,left+px+5,top+py+5,fill=PALETTE[key],outline="#403e3a",width=1)
    cv.create_rectangle(left,top,left+w,top+h,fill="",outline="",tags="plot")
    def near(event): return min(max(round((cv.canvasx(event.x)-left)/w*(len(items)-1)),0),len(items)-1)
    def hover(event):
        i=near(event); cv.delete("tip")
        cv.create_line(left+points[i][0],top,left+points[i][0],top+h,fill=PALETTE["accent"],tags="tip")
        x,yy=left+points[i][0],top+points[i][1]
        cv.addtag_withtag("line","tip"); cv.dtag("line","tip")
        tooltip(cv,x,yy,[items[i]["san"]+(f", {analysis['labels'][i].lower()}" if i in analysis["labels"] else ""),f"Evaluation {eval_text(items[i])}"])
        cv.addtag_withtag("tip","line"); cv.dtag("line","line")
    # the plot area is found by position, so the line and dots never block the pointer
    inside=lambda e: left<=cv.canvasx(e.x)<=left+w and top<=cv.canvasy(e.y)<=top+h
    s.on_motion=lambda e: (hover(e),cv.configure(cursor="hand2")) if inside(e) else (cv.delete("tip"),cv.configure(cursor=""))
    s.on_press=lambda e: start_review(near(e)) if inside(e) else None
    y+=214+gap
    head=s.text(18,y+14,"Move by move",14)
    cv.create_window(14,y+46,window=diagnostics_holder,anchor="nw",width=width-28,height=230)
    s.card(0,y,width,y+290); y+=290+gap
    head=s.text(18,y+14,"How this is worked out",14); body=s.text(18,y+44,rules_text,ink="muted",width=width-36)
    bottom=s.below(body,18); s.card(0,y,width,bottom)
    return bottom+10

def poll_analysis():
    while not analysis_results.empty():
        run,kind,payload=analysis_results.get()
        if run != analysis["run"]: continue
        if kind=="progress":
            analysis_status.set(payload)
            done=re.search(r"position (\d+)/(\d+)",payload)
            draw_progress(int(done.group(1))/int(done.group(2)) if done else 0); continue
        analysis["busy"]=False; draw_progress(0)
        if kind=="error": analysis_status.set("Analysis failed: "+payload)
        else:
            items,elapsed=payload
            analysis["items"]=items; analysis["index"]=0
            analysis["counts"],analysis["accuracy"],analysis["labels"],diagnostics=build_review(items)
            diagnostics_box.configure(state="normal"); put(diagnostics_box,diagnostics or ["No moves to report."]); diagnostics_box.configure(state="disabled")
            fill_moves()
            depths=[item["depth"] for item in items if item["depth"]>0] or [0]
            analysis_status.set(f"Finished in {elapsed:.0f}s, reaching depth {min(depths)} to {max(depths)}. Accuracy is approximate."); show_summary()
    root.after(100,poll_analysis)

def draw_progress(share):
    analysis["share"]=share
    progress.delete("all")
    if share: progress.create_rectangle(0,0,progress.winfo_width()*share,4,fill=PALETTE["accent"],outline="")

analysis_tab=make_tab("Analysis")
analysis_controls=card(analysis_tab,(14,12,14,8))
line=ttk.Frame(analysis_controls,style="Panel.TFrame"); line.pack(fill="x")
button(line,"Analyse selected game",analysis_game,"accent").pack(side="left")
analysis_time=tk.StringVar(value="2"); analysis_depth=tk.StringVar(value="20"); analysis_threads=tk.StringVar(value="2"); analysis_hash=tk.StringVar(value="128")
for title,var,low,high,width in (("Hash MB",analysis_hash,1,4096,4),("Threads",analysis_threads,1,64,3),("Depth",analysis_depth,1,99,3),("Seconds",analysis_time,1,60,3)):
    ttk.Spinbox(line,textvariable=var,from_=low,to=high,width=width,font=FONT).pack(side="right")
    ttk.Label(line,text=title,style="PanelMuted.TLabel").pack(side="right",padx=(12,6))
analysis_status=tk.StringVar(value="Select a game on the Games page, then analyse it.")
ttk.Label(analysis_controls,textvariable=analysis_status,style="PanelMuted.TLabel").pack(anchor="w",padx=4,pady=(8,4))
progress=themed(tk.Canvas(analysis_controls,height=4,width=100,highlightthickness=0),bg="panel"); progress.pack(fill="x")
REDRAW.append(lambda: draw_progress(analysis.get("share",0)))

for cat in ANALYSIS_CATEGORIES:
    try: analysis["icons"][cat]=tk.PhotoImage(file=os.path.join(os.path.dirname(os.path.abspath(__file__)),"icons","analysis24",("blunder" if cat=="Miss" else cat.lower())+".png"))
    except tk.TclError: pass
for key in ("wK","wQ","wR","wB","wN","wP","bK","bQ","bR","bB","bN","bP"):
    try: analysis["pieces"][key]=tk.PhotoImage(file=os.path.join(os.path.dirname(os.path.abspath(__file__)),"pieces",key.lower()+".png"))
    except tk.TclError: pass

# before any analysis: the starting position and what to do
analysis_hint=ttk.Frame(analysis_tab,style="Card.TFrame",padding=20)
hint_middle=ttk.Frame(analysis_hint,style="Panel.TFrame"); hint_middle.place(relx=.5,rely=.5,anchor="center")
hint_board=themed(tk.Canvas(hint_middle,width=320,height=320,highlightthickness=0),bg="panel"); hint_board.pack(pady=(0,16))
draw_board(hint_board,replay([])[0],0,0,40,coordinates=False)
ttk.Label(hint_middle,text="Review a game with Stockfish",style="Hero.TLabel").pack()
ttk.Label(hint_middle,text="Click a game on the Games page, then press Analyse selected game.",style="PanelMuted.TLabel").pack(pady=(4,0))

# summary
rules_text=("These are estimates and will not match Chess.com. The opening book and Great/Brilliant rules come from Chesskit (AGPL-3.0); accuracy is a stricter version of its method. "
            "Points of win chance lost: Excellent up to 2, Good to 5, Inaccuracy to 10, Mistake to 20, Blunder above. "
            "Great: a sound move far better than the alternative, or one that turns the game. Brilliant: a sound piece sacrifice. "
            "Miss: failing to punish an error or to finish a forced mate.")
summary_box=ttk.Frame(analysis_tab)
summary_top=ttk.Frame(summary_box); summary_top.pack(fill="x",pady=(0,10))
ttk.Label(summary_top,text="Game review",font=display(16)).pack(side="left")
start_review_button=button(summary_top,"Start review",start_review,"accent","bg"); start_review_button.pack(side="right")
summary_sheet=Sheet(summary_box,draw_summary)
summary_sheet.on_motion=summary_sheet.on_press=lambda e: None
summary_sheet.cv.bind("<Motion>",lambda e: summary_sheet.on_motion(e)); summary_sheet.cv.bind("<Button-1>",lambda e: summary_sheet.on_press(e)); summary_sheet.cv.bind("<Leave>",lambda e: summary_sheet.cv.delete("tip"))
diagnostics_holder,diagnostics_box=text_box(summary_sheet.cv,12,("Consolas",10)); diagnostics_box.configure(state="disabled")

# board
analysis_body=ttk.Frame(analysis_tab)
analysis_side=ttk.Frame(analysis_body,style="Card.TFrame",padding=16,width=264); analysis_side.pack(side="right",fill="y",padx=(12,0),pady=(0,8)); analysis_side.pack_propagate(False)
board_card=ttk.Frame(analysis_body,style="Card.TFrame",padding=10); board_card.pack(side="left",fill="both",expand=True,pady=(0,8))
board_view=themed(tk.Canvas(board_card,highlightthickness=0,width=300,height=300),bg="panel"); board_view.pack(fill="both",expand=True)
move_label,eval_label,depth_label,best_label,quality_label=(tk.StringVar() for _ in range(5))
line=ttk.Frame(analysis_side,style="Panel.TFrame"); line.pack(fill="x")
icon_label=ttk.Label(line,style="Panel.TLabel"); icon_label.pack(side="left",padx=(0,8))
ttk.Label(line,textvariable=quality_label,style="Hero.TLabel").pack(side="left")
ttk.Label(analysis_side,textvariable=move_label,style="PanelMuted.TLabel").pack(anchor="w",pady=(2,12))
for title,value,extra in (("Evaluation",eval_label,depth_label),("Best next move",best_label,None)):
    line=ttk.Frame(analysis_side,style="Panel.TFrame"); line.pack(fill="x",pady=2)
    ttk.Label(line,text=title,style="PanelMuted.TLabel").pack(side="left")
    ttk.Label(line,textvariable=value,style="Head.TLabel").pack(side="right")
    if extra is not None: ttk.Label(line,textvariable=extra,style="PanelMuted.TLabel").pack(side="right",padx=8)
button(analysis_side,"Back to summary",show_summary).pack(side="bottom",fill="x",pady=(8,0))
nav=ttk.Frame(analysis_side,style="Panel.TFrame"); nav.pack(side="bottom",fill="x",pady=(10,0))
for n,(icon,move) in enumerate((("first",lambda: step(0)),("prev",lambda: step(analysis["index"]-1)),("next",lambda: step(analysis["index"]+1)),("last",lambda: step(len(analysis["items"])-1)))):
    button(nav,None,move,"accent" if n==2 else "quiet",image=ART[icon],padding=(6,9)).grid(row=0,column=n,sticky="ew",padx=(0 if n==0 else 6,0)); nav.columnconfigure(n,weight=1,uniform="nav")
moves_holder,move_list=text_box(analysis_side,6,FONT,tabs=(30,104),cursor="hand2",state="disabled"); moves_holder.pack(fill="both",expand=True,pady=(12,0))
tint_moves(); REDRAW.append(tint_moves); REDRAW.append(draw_position)
board_view.bind("<Configure>",draw_position)
for key in ("Left","Right","Home","End"): root.bind(f"<{key}>",arrow_key)
show_view(analysis_hint)
root.after(100,poll_analysis)

# ---------- openings practice ----------
import random, unicodedata
OPENINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "openings.json")
saved.setdefault("opening_progress", {}); saved.setdefault("opening_favourites", [])
TOP_LEVEL, REST_DAYS = 5, (0, 1, 3, 7, 14, 30)  # days before an opening is due again, by level
KINDS = (("Gambits", "gambit"), ("Attacks", "attack"), ("Systems", "system"), ("Defenses", "defense"))
PIECE_NAMES = {"K": "king", "Q": "queen", "R": "rook", "B": "bishop", "N": "knight", "P": "pawn"}

def plain(words):
    """Lower case without accents, so "reti" finds Réti and "defence" finds Defense."""
    letters = unicodedata.normalize("NFKD", words.lower().replace("\u2019", "'"))
    return "".join(c for c in letters if not unicodedata.combining(c)).replace("defence", "defense")

def load_openings():
    """The openings from openings.json, and a message if something is wrong with it."""
    try:
        with open(OPENINGS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        found = []
        for o in data:
            sans = [m for m in o["moves"].split() if not re.fullmatch(r"\d+\.+", m)]
            found.append({"name": o["name"], "eco": o["eco"], "white": o["practise_as"] == "white", "sans": sans, "first": "1. " + sans[0],
                          "kinds": [k for k, word in KINDS if word in o["name"].lower()] or ["Other"], "find": plain(f"{o['name']} {o['eco']}"), "mine": {}})
        return found, ""
    except FileNotFoundError:
        return [], "openings.json is missing. Put it in the same folder as the app."
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        return [], f"openings.json could not be read: {e}"

OPENINGS, openings_problem = load_openings()
practice = {"o": None, "mode": "learn", "line": [], "at": 0, "picked": None, "mark": None, "missed": False, "helped": False, "wrong": 0, "done": False, "flip": False, "job": None, "square": None}

# progress
def progress_of(o):
    return saved["opening_progress"].get(o["name"], {"level": 0, "due": "", "runs": 0, "bad": 0})

def is_due(o):
    kept = progress_of(o)
    return bool(kept["due"]) and kept["due"] <= datetime.date.today().isoformat()

def keep_progress(o, days, **changes):
    due = datetime.date.today() + datetime.timedelta(days=days)
    saved["opening_progress"][o["name"]] = {**progress_of(o), **changes, "due": due.isoformat()}
    write_saved(); update_opening_row(o)

def note_miss():
    """Counts once per run, straight away, so stopping halfway doesn't hide it."""
    if practice["missed"]:
        return
    practice["missed"] = True
    kept = progress_of(practice["o"])
    keep_progress(practice["o"], 0, level=max(0, kept["level"] - 1), bad=min(5, kept["bad"] + 1))

def finish_run():
    o = practice["o"]; kept, name = progress_of(o), o["name"]
    practice["done"] = True
    if practice["missed"]:
        keep_progress(o, 0, runs=kept["runs"] + 1)
        say(f"That's the whole line. {name} will come back soon so you can try it again.")
    elif practice["helped"]:
        keep_progress(o, 1, runs=kept["runs"] + 1)
        say("That's the whole line, with a hint. Try it from memory tomorrow.")
    elif kept["due"] and not is_due(o):  # already learnt for now, so an extra run doesn't raise the level
        saved["opening_progress"][name] = {**kept, "runs": kept["runs"] + 1}; write_saved(); update_opening_row(o)
        say("No mistakes again. This one isn't due yet, so its level stays the same.")
    else:
        level = min(TOP_LEVEL, kept["level"] + 1)
        keep_progress(o, REST_DAYS[level], runs=kept["runs"] + 1, level=level, bad=max(0, kept["bad"] - 1))
        say(f"No mistakes! Level {level} of {TOP_LEVEL}. Due again in {REST_DAYS[level]} day{'' if REST_DAYS[level] == 1 else 's'}.")

def practice_weight(o):
    """How likely an opening is to come up next: missed ones most, ones not due yet least."""
    kept = progress_of(o)
    return 2 if not kept["due"] else 3 + 3 * kept["bad"] if is_due(o) else .3

# choosing an opening
def listed_openings():
    words = plain(find_opening.get()).split()
    side, kind, first, only, order_ = (box.get() for box in (side_filter, kind_filter, first_filter, only_filter, opening_order))
    shown = [o for o in OPENINGS if all(w in o["find"] for w in words)
             and (side == "Both sides" or o["white"] == (side == "Play as White")) and (kind == "All types" or kind in o["kinds"])
             and (first == "Any first move" or o["first"] == first)
             and (only != "Favourites" or o["name"] in saved["opening_favourites"]) and (only != "Due now" or is_due(o))
             and (only != "Not started" or not progress_of(o)["due"]) and (only != "In my games" or o["mine"])]
    firsts, kinds = first_filter["values"], [k for k, _ in KINDS] + ["Other"]
    keys = {"Name": lambda o: o["find"], "White first": lambda o: not o["white"], "Black first": lambda o: o["white"], "Type": lambda o: kinds.index(o["kinds"][0]),
            "First move": lambda o: firsts.index(o["first"]), "Needs practice": lambda o: -practice_weight(o), "My games": lambda o: -sum(sum(c.values()) for c in o["mine"].values())}
    return sorted(shown, key=keys[order_]) if order_ in keys else shown

def opening_values(o):
    kept, played = progress_of(o), sum(o["mine"].values(), collections.Counter())
    games = sum(played.values())
    return (("\u2605 " if o["name"] in saved["opening_favourites"] else "") + o["name"], "White" if o["white"] else "Black",
            "\u25cf" * kept["level"] + "\u25cb" * (TOP_LEVEL - kept["level"]) if kept["due"] else "New", f"{games} ({played['Won'] / games:.0%})" if games else "")

def update_opening_row(o):
    row = str(OPENINGS.index(o))
    if opening_table.exists(row):
        opening_table.item(row, values=opening_values(o))
    show_opening_facts()

def fill_openings(event=None):
    shown, top_row = listed_openings(), opening_table.yview()[0]
    opening_table.delete(*opening_table.get_children())
    for o in shown:
        opening_table.insert("", "end", iid=str(OPENINGS.index(o)), values=opening_values(o))
    here = str(OPENINGS.index(practice["o"])) if practice["o"] else ""
    if opening_table.exists(here):
        opening_table.selection_set(here); opening_table.focus(here)
    opening_table.yview_moveto(top_row if event is None else 0)
    opening_count.set(f"{len(shown)} opening{'' if len(shown) == 1 else 's'}")
    if shown:
        opening_empty.place_forget()
    else:
        opening_empty.configure(text=openings_problem or "No openings match these filters."); opening_empty.place(relx=.5, rely=.5, anchor="center")

def sort_openings(*orders):
    """Clicking a heading sorts by it; the Side heading swaps between White and Black first."""
    now = opening_order.get()
    opening_order.set(orders[(orders.index(now) + 1) % len(orders)] if now in orders else orders[0]); fill_openings("sort")

def opening_clicked(event=None):
    chosen = opening_table.selection()
    if chosen and OPENINGS[int(chosen[0])] is not practice["o"]:
        choose_opening(OPENINGS[int(chosen[0])])

def choose_opening(o, mode=None):
    practice["o"], practice["mode"] = o, mode or practice["mode"]
    line, pos = [], new_position()
    for san in o["sans"]:  # work the line out once: (position, move, san) for each step
        try:
            uci = san_to_uci(san, pos["board"], pos["white"], pos["ep"])
        except ValueError:
            uci = ""
        if uci not in legal_moves(pos):
            practice["o"] = None; say(f"{o['name']} has a move that isn't legal ({san}), so it can't be shown."); draw_practice()
            return
        line.append((pos, uci, san)); pos = make_move(pos, uci)
    practice["line"], practice["end"], practice["flip"] = line, pos, not o["white"]
    row = str(OPENINGS.index(o))
    if opening_table.exists(row) and opening_table.selection() != (row,):
        opening_table.selection_set(row)
    if opening_table.exists(row):
        opening_table.focus(row); opening_table.see(row)
    show_opening_facts(); restart_line()

def random_opening():
    pool = [OPENINGS[int(i)] for i in opening_table.get_children()]
    pool = [o for o in pool if o is not practice["o"]] or pool
    if pool:
        choose_opening(random.choice(pool))

def practise_next():
    pool = [OPENINGS[int(i)] for i in opening_table.get_children()]
    pool = [o for o in pool if o is not practice["o"]] or pool
    if pool:
        choose_opening(random.choices(pool, [practice_weight(o) for o in pool])[0], "practise")

def toggle_opening_favourite():
    if practice["o"]:
        names, name = saved["opening_favourites"], practice["o"]["name"]
        names.remove(name) if name in names else names.append(name)
        write_saved(); update_opening_row(practice["o"])

# playing through a line
def say(message):
    practice_message.set(message)

def set_mode(mode):
    practice["mode"] = mode
    if practice["o"]:
        restart_line()
    else:
        show_practice_buttons(); say("Choose an opening from the list first.")

def stop_reply():
    if practice["job"]:
        root.after_cancel(practice["job"]); practice["job"] = None

def restart_line():
    stop_reply()
    practice.update(at=0, picked=None, mark=None, missed=False, helped=False, wrong=0, done=False)
    show_practice_buttons()
    if practice["mode"] == "learn":
        say("Press Next to play through the moves.")
    else:
        say("Your move. Click a piece, then the square it goes to." if my_turn() else "White starts.")
        wait_for_reply()
    draw_practice()

def my_turn():
    return practice["at"] < len(practice["line"]) and practice["line"][practice["at"]][0]["white"] == practice["o"]["white"]

def wait_for_reply():
    if practice["at"] < len(practice["line"]) and not my_turn():
        practice["job"] = root.after(550, app_reply)

def app_reply():
    practice["job"] = None
    side, san = "White" if practice["line"][practice["at"]][0]["white"] else "Black", practice["line"][practice["at"]][2]
    say(f"{side} played {san}. Your move.")
    play_on()

def play_on():
    practice.update(at=practice["at"] + 1, picked=None, mark=None, wrong=0)
    if practice["at"] == len(practice["line"]):
        finish_run()
    else:
        wait_for_reply()
    show_practice_buttons(); draw_practice()

def learn_step(by):
    if practice["o"] and practice["mode"] == "learn":
        practice["at"] = at = max(0, min(len(practice["line"]), practice["at"] + by))
        if at == len(practice["line"]):
            say("That's the whole line. Press Practise to try it from memory.")
        elif at:
            side = "White" if practice["line"][at - 1][0]["white"] else "Black"
            say(f"{side} plays {practice['line'][at - 1][2]}.")
        else:
            say("Press Next to play through the moves.")
        show_practice_buttons(); draw_practice()

def can_play():
    return practice["o"] and practice["mode"] == "practise" and not practice["done"] and my_turn()

def board_clicked(event):
    if not practice["square"] or not practice["o"]:
        return
    if practice["mode"] == "learn":
        say("Press Practise to play the moves yourself.")
        return
    if not can_play():
        return
    ox, oy, cell = practice["square"]
    col, row = (event.x - ox) // cell, (event.y - oy) // cell
    if not (0 <= col < 8 and 0 <= row < 8):
        return
    square = (7 - col, row) if practice["flip"] else (col, 7 - row)
    pos, uci, _ = practice["line"][practice["at"]]
    piece, picked = pos["board"].get(square), practice["picked"]
    if piece and piece.isupper() == pos["white"]:
        practice["picked"] = None if square == picked else square
    elif picked:
        move = square_name(picked) + square_name(square)
        if not any(m.startswith(move) for m in legal_moves(pos)):
            say("That piece can't go there. The dots show where it can move.")
        elif uci.startswith(move):
            say("That's it.")
            play_on()
            return
        else:
            practice["picked"] = None; practice["wrong"] += 1
            note_miss()
            say("Not quite, this opening plays something else here. Have another go." if practice["wrong"] == 1 else "Not that one either. Press Hint if you'd like some help.")
    draw_practice()

def give_hint():
    if can_play():
        pos, uci, _ = practice["line"][practice["at"]]
        start = (ord(uci[0]) - 97, int(uci[1]) - 1)
        practice.update(helped=True, mark=uci[:2], picked=None)
        say(f"Look at your {PIECE_NAMES[pos['board'][start].upper()]} on {uci[:2]}."); draw_practice()

def show_answer():
    if can_play():
        _, uci, san = practice["line"][practice["at"]]
        practice.update(mark=uci[:4], picked=None); note_miss()
        say(f"The move is {san}. Play it on the board to carry on."); draw_practice()

def flip_board():
    practice["flip"] = not practice["flip"]; draw_practice()

def draw_practice(event=None):
    cv = practice_view; cv.delete("all")
    cell = max(20, min(cv.winfo_width() // 8, cv.winfo_height() // 8))
    ox, oy = (cv.winfo_width() - cell * 8) // 2, (cv.winfo_height() - cell * 8) // 2
    practice["square"] = (ox, oy, cell)
    at, line = practice["at"], practice["line"] if practice["o"] else []
    pos = new_position() if not line else line[at][0] if at < len(line) else practice["end"]
    draw_board(cv, pos["board"], ox, oy, cell, line[at - 1][1] if line and at else None, flip=practice["flip"])
    def corner(square):
        return (ox + (7 - square[0] if practice["flip"] else square[0]) * cell, oy + (square[1] if practice["flip"] else 7 - square[1]) * cell)
    def ring(square, colour):
        x, y = corner(square); cv.create_rectangle(x + 2, y + 2, x + cell - 2, y + cell - 2, outline=colour, width=4, tags="mark")
    if practice["picked"]:
        ring(practice["picked"], "#2f6fb5")
        for move in legal_moves(pos):
            if move.startswith(square_name(practice["picked"])):
                to = (ord(move[2]) - 97, int(move[3]) - 1); x, y = corner(to)
                if to in pos["board"]:
                    cv.create_oval(x + 4, y + 4, x + cell - 4, y + cell - 4, outline="#2f6fb5", width=3, tags="dot")
                else:
                    cv.create_oval(x + cell * .36, y + cell * .36, x + cell * .64, y + cell * .64, fill="#2f6fb5", outline="", tags="dot")
    if practice["mark"]:
        ends = [(ord(practice["mark"][i]) - 97, int(practice["mark"][i + 1]) - 1) for i in range(0, len(practice["mark"]), 2)]
        for square in ends:
            ring(square, "#d9731a")
        if len(ends) == 2:
            (x0, y0), (x1, y1) = corner(ends[0]), corner(ends[1]); half = cell / 2
            cv.create_line(x0 + half, y0 + half, x1 + half, y1 + half, fill="#d9731a", width=max(4, cell // 9), arrow="last", arrowshape=(cell * .32, cell * .36, cell * .15), tags="mark")
    show_line()

def show_line():
    """The moves: all of them in Learn, only those already played in Practise."""
    box, at, line = opening_moves, practice["at"], practice["line"] if practice["o"] else []
    box.configure(state="normal"); box.delete("1.0", "end")
    for i, (_, _, san) in enumerate(line if practice["mode"] == "learn" else line[:at]):
        box.insert("end", f"{i // 2 + 1}. " if i % 2 == 0 else "", "ahead"); box.insert("end", san, "now" if i == at - 1 else "" if i < at else "ahead"); box.insert("end", " ")
    box.tag_configure("now", background=PALETTE["selected"]); box.tag_configure("ahead", foreground=PALETTE["muted"])
    box.configure(state="disabled")

def show_opening_facts():
    o = practice["o"]
    if not o:
        return
    kept = progress_of(o)
    opening_title.set(o["name"])
    when = "" if not kept["due"] else "due now" if is_due(o) else f"due {datetime.date.fromisoformat(kept['due']):%d/%m/%Y}"
    opening_facts.set(f"{o['eco']}, play as {'White' if o['white'] else 'Black'}. " + (f"Level {kept['level']} of {TOP_LEVEL}, {when}." if when else "Not started yet."))
    def tell(side):
        c = o["mine"][side]
        return f"{sum(c.values())} as {side.title()} ({c['Won']} won, {c['Draw']} drawn, {c['Lost']} lost)"
    opening_mine.set("In your games: " + ", ".join(tell(s) for s in ("white", "black") if s in o["mine"]) if o["mine"] else
                     "Not in your loaded games." if state["games"] or hist["games"] else "Find your games to see your results with this opening.")
    opening_star.set("\u2605" if o["name"] in saved["opening_favourites"] else "\u2606")

def show_practice_buttons():
    learning = practice["mode"] == "learn"
    learn_button.configure(style=f"panel.{'accent' if learning else 'quiet'}.TButton"); practise_button.configure(style=f"panel.{'quiet' if learning else 'accent'}.TButton")
    for b in (back_button, next_button, hint_button, answer_button, again_button, more_button):
        b.pack_forget()
    for b in (back_button, next_button) if learning else (again_button, more_button) if practice["done"] else (hint_button, answer_button, again_button):
        b.pack(side="left", padx=(0, 8))
    at, end = practice["at"], len(practice["line"]) if practice["o"] else 0
    back_button.state(["!disabled" if at else "disabled"]); next_button.state(["!disabled" if at < end else "disabled"])

def practice_key(event):
    if practice_view.winfo_ismapped() and event.widget.winfo_class() not in ("TEntry", "TCombobox", "TSpinbox") and event.widget.winfo_toplevel() is root:
        learn_step(1 if event.keysym == "Right" else -1)

def count_my_openings():
    """Which openings your games began with. A game counts for every opening whose moves it follows."""
    clean = lambda moves: tuple(m.rstrip("+#") for m in moves)
    lines = {clean(o["sans"]): o for o in OPENINGS}
    lengths = sorted({len(k) for k in lines})
    for o in OPENINGS:
        o["mine"] = {}
    for r in records():
        if r["g"].get("rules", "chess") != "chess" or start_fen(r["g"].get("pgn")):
            continue
        moves = clean(r["moves"][:lengths[-1]]) if lengths else ()
        for n in lengths:
            o = lines.get(moves[:n]) if n <= len(moves) else None
            if o:
                o["mine"].setdefault(r["side"], collections.Counter())[r["result"]] += 1
    fill_openings(); show_opening_facts()

practice_tab = make_tab("Openings practice")
practice_tab.columnconfigure(0, weight=10, uniform="half"); practice_tab.columnconfigure(1, weight=11, uniform="half"); practice_tab.rowconfigure(0, weight=1)
choose_card = ttk.Frame(practice_tab, style="Card.TFrame", padding=14); choose_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12), pady=(0, 8))
search_row = ttk.Frame(choose_card, style="Panel.TFrame"); search_row.pack(fill="x", pady=(0, 8))
ttk.Label(search_row, text="Search", style="PanelMuted.TLabel").pack(side="left", padx=(4, 8))
find_opening = tk.StringVar(); opening_search = ttk.Entry(search_row, textvariable=find_opening, font=FONT, width=10); opening_search.pack(side="left", fill="x", expand=True)
find_opening.trace_add("write", lambda *_: fill_openings("search"))
filters = ttk.Frame(choose_card, style="Panel.TFrame"); filters.pack(fill="x", pady=(0, 6))
def filter_box(values, row, column):
    box = ttk.Combobox(filters, state="readonly", width=8, values=values); box.current(0)
    box.grid(row=row, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0), pady=(0, 8)); box.bind("<<ComboboxSelected>>", fill_openings)
    return box
filters.columnconfigure((0, 1), weight=1, uniform="filter")
side_filter = filter_box(["Both sides", "Play as White", "Play as Black"], 0, 0)
kind_filter = filter_box(["All types", "Defenses", "Gambits", "Attacks", "Systems", "Other"], 0, 1)
first_filter = filter_box(["Any first move"] + [m for m, _ in collections.Counter(o["first"] for o in OPENINGS).most_common()], 1, 0)
only_filter = filter_box(["All openings", "Favourites", "Due now", "Not started", "In my games"], 1, 1)
opening_count = tk.StringVar()
count_row = ttk.Frame(filters, style="Panel.TFrame"); count_row.grid(row=2, column=0, sticky="ew", padx=(4, 0), pady=(0, 8))
ttk.Label(count_row, textvariable=opening_count, style="PanelMuted.TLabel").pack(side="left"); ttk.Label(count_row, text="Sort by", style="PanelMuted.TLabel").pack(side="right")
opening_order = filter_box(["List order", "White first", "Black first", "Type", "First move", "Name", "Needs practice", "My games"], 2, 1)
pick_row = ttk.Frame(choose_card, style="Panel.TFrame"); pick_row.pack(side="bottom", fill="x", pady=(10, 0))
button(pick_row, "Practise next", practise_next, "accent").pack(side="left")
button(pick_row, "Random opening", random_opening).pack(side="left", padx=8)
opening_holder, opening_table = scrolled(choose_card, lambda h: ttk.Treeview(h, columns=("Opening", "Side", "Level", "Mine"), show="headings", selectmode="browse", height=5))
opening_holder.pack(fill="both", expand=True)
for _name, _title, _width, _orders in (("Opening", "Opening", 110, ("Name", "List order")), ("Side", "Side", 48, ("White first", "Black first")), ("Level", "Level", 66, ("Needs practice",)), ("Mine", "My games", 72, ("My games",))):
    opening_table.heading(_name, text=_title, anchor="w", command=lambda orders=_orders: sort_openings(*orders))
    opening_table.column(_name, width=_width, minwidth=_width, stretch=_name == "Opening", anchor="w")
opening_table.bind("<<TreeviewSelect>>", opening_clicked)
# in a narrow list the names matter more; the same results are shown beside the board
opening_table.bind("<Configure>", lambda e: opening_table.configure(displaycolumns=("Opening", "Side", "Level") if e.width < 360 else "#all"))
opening_empty = ttk.Label(opening_holder, style="PanelMuted.TLabel", justify="center", wraplength=260)

play_card = ttk.Frame(practice_tab, style="Card.TFrame", padding=16); play_card.grid(row=0, column=1, sticky="nsew", pady=(0, 8))
opening_title, opening_facts, opening_mine, opening_star, practice_message = (tk.StringVar() for _ in range(5))
title_row = ttk.Frame(play_card, style="Panel.TFrame"); title_row.pack(fill="x")
button(title_row, command=toggle_opening_favourite, textvariable=opening_star, width=2, padding=(8, 5)).pack(side="right", anchor="n", padx=(8, 0))
_labels = [ttk.Label(title_row, textvariable=opening_title, style="Head.TLabel"), ttk.Label(play_card, textvariable=opening_facts, style="PanelMuted.TLabel"), ttk.Label(play_card, textvariable=opening_mine, style="PanelMuted.TLabel")]
_labels[0].pack(side="left", anchor="w"); _labels[1].pack(anchor="w", pady=(4, 0)); _labels[2].pack(anchor="w", pady=(2, 0))
mode_row = ttk.Frame(play_card, style="Panel.TFrame"); mode_row.pack(fill="x", pady=(10, 10))
learn_button = button(mode_row, "Learn", lambda: set_mode("learn"), "accent"); learn_button.pack(side="left")
practise_button = button(mode_row, "Practise", lambda: set_mode("practise")); practise_button.pack(side="left", padx=8)
button(mode_row, "Flip board", flip_board).pack(side="right")
step_row = ttk.Frame(play_card, style="Panel.TFrame"); step_row.pack(side="bottom", fill="x", pady=(8, 0))
back_button, next_button = button(step_row, "Back", lambda: learn_step(-1)), button(step_row, "Next", lambda: learn_step(1), "accent")
hint_button, answer_button = button(step_row, "Hint", give_hint), button(step_row, "Show answer", show_answer)
again_button, more_button = button(step_row, "Start again", restart_line), button(step_row, "Practise next", practise_next, "accent")
message_row = ttk.Frame(play_card, style="Panel.TFrame", height=40); message_row.pack(side="bottom", fill="x"); message_row.pack_propagate(False)
_labels.append(ttk.Label(message_row, textvariable=practice_message, style="Panel.TLabel")); _labels[-1].pack(anchor="w", fill="x")
opening_moves = themed(tk.Text(play_card, wrap="word", height=2, width=10, font=FONT, bd=0, padx=0, pady=2, highlightthickness=0, state="disabled", cursor="arrow"), bg="panel", fg="fg", selectbackground="selected", selectforeground="fg")
opening_moves.pack(side="bottom", fill="x", pady=(8, 4))
practice_view = themed(tk.Canvas(play_card, highlightthickness=0, width=200, height=200), bg="panel"); practice_view.pack(fill="both", expand=True)
play_card.bind("<Configure>", lambda e: [label.configure(wraplength=e.width - (90 if i == 0 else 36)) for i, label in enumerate(_labels)])
practice_view.bind("<Configure>", draw_practice); practice_view.bind("<Button-1>", board_clicked)
for key in ("Left", "Right"): root.bind(f"<{key}>", practice_key, add="+")
REDRAW.append(draw_practice)
opening_title.set("Choose an opening"); opening_star.set("\u2606")
opening_facts.set("Pick one from the list, or press Practise next."); say(openings_problem)
show_practice_buttons(); fill_openings()

# Appearance settings
settings_tab = make_tab("Settings")
theme_choice = tk.StringVar(value=saved.get("theme", "Dark") if saved.get("theme", "Dark") in THEMES else "Dark")
theme_descriptions = {
    "Dark": "Charcoal with a fresh green accent.",
    "Light": "Soft white with clear dark text.",
    "Midnight": "Deep navy with a clear blue accent.",
    "OLED": "True black with minimal borders.",
    "Forest": "Deep green with a brass accent.",
}
settings_card = card(settings_tab, 20, fill="both", expand=True, pady=(0, 8))
ttk.Label(settings_card, text="Colour theme", style="Head.TLabel").pack(anchor="w")
ttk.Label(settings_card, text="Changes apply straight away and are remembered.", style="PanelMuted.TLabel").pack(anchor="w", pady=(2, 16))
theme_grid = ttk.Frame(settings_card, style="Panel.TFrame"); theme_grid.pack(anchor="nw")
theme_previews = {}

def choose_theme(name):
    theme_choice.set(name); apply_theme(name)

def draw_previews():
    """A tiny picture of the app in each theme, with a ring around the one in use."""
    for name, cv in theme_previews.items():
        t = THEMES[name]; cv.delete("all")
        rounded_box(cv, 1, 1, 218, 128, 11, fill=PALETTE["accent"] if name == theme_choice.get() else PALETTE["border"], outline=mix(PALETTE["accent"] if name == theme_choice.get() else PALETTE["border"], PALETTE["panel"], .5))
        rounded_box(cv, 4, 4, 215, 125, 9, fill=t["bg"], outline="")
        rounded_box(cv, 4, 4, 58, 125, 9, fill=t["side"], outline="")
        for n in range(5):
            rounded_box(cv, 11, 18 + n * 16, 51, 28 + n * 16, 3, fill=t["selected"] if n == 0 else mix(t["side"], t["fg"], .10), outline="")
        rounded_box(cv, 66, 14, 206, 44, 5, fill=t["panel"], outline="")
        for x0, x1, key in ((74, 142, "win"), (144, 158, "draw"), (160, 198, "loss")):
            cv.create_rectangle(x0, 26, x1, 32, fill=t[key], outline="")
        rounded_box(cv, 66, 51, 206, 116, 5, fill=t["panel"], outline="")
        for n, w in enumerate((70, 92, 60)):
            cv.create_rectangle(74, 61 + n * 12, 74 + w, 65 + n * 12, fill=mix(t["panel"], t["fg"], .55 if n == 0 else .28), outline="")
        rounded_box(cv, 168, 98, 200, 110, 3, fill=t["accent"], outline="")

for _n, theme_name in enumerate(THEMES):
    choice = ttk.Frame(theme_grid, style="Panel.TFrame"); choice.grid(row=_n // 3, column=_n % 3, sticky="nw", padx=(0, 20), pady=(0, 20))
    cv = theme_previews[theme_name] = themed(tk.Canvas(choice, width=220, height=130, highlightthickness=0, cursor="hand2"), bg="panel"); cv.pack()
    cv.bind("<Button-1>", lambda e, name=theme_name: choose_theme(name))
    ttk.Radiobutton(choice, text=theme_name, value=theme_name, variable=theme_choice, style="Theme.TRadiobutton", command=lambda: apply_theme(theme_choice.get())).pack(anchor="w", pady=(6, 0))
    ttk.Label(choice, text=theme_descriptions[theme_name], style="PanelMuted.TLabel", font=SMALL).pack(anchor="w")
REDRAW.append(draw_previews)
ttk.Label(settings_card, text="The chessboard, pieces and move icons look the same in every theme.", style="PanelMuted.TLabel").pack(anchor="w")

pos_note.bind("<KeyRelease>", lambda e: save_note())
last_seen = {"key": None}

def tab_changed(event=None):  # recalculate only when the games have changed
    key = (state["user"], id(state["games"]), len(state["games"]), len(hist["games"]))
    if key != last_seen["key"]:
        last_seen["key"] = key
        update_dashboard()

tabs.bind("<<NotebookTabChanged>>", tab_changed)
tabs.bind("<<NotebookTabChanged>>", lambda e: show_page(next((k for k,v in page_names.items() if str(v) == str(tabs.select())), "Games")), add="+")
update_dashboard()
poll_history()

apply_theme(theme_choice.get(), persist=False)
show_page("Games")
poll()
root.mainloop()
