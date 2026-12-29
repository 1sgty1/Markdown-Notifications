import sys
import re
import os
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs, unquote
from urllib.request import urlopen, Request
import markdown
import keyboard
import win32gui
import win32con
from PyQt6.QtWidgets import QApplication, QTextBrowser, QWidget, QVBoxLayout
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QUrl
from PyQt6.QtGui import QCursor, QImage, QTextDocument
import logging
import ctypes

# Config
HOST = "0.0.0.0"
PORT = 22867
DEFAULT_TIME = 5.0
DEFAULT_SCALE = 1.0
DEFAULT_IMG_SCALE = 1.0
DEFAULT_IMG_ALIGN = "left"
OPACITY = 0.85
MARGIN = 20
# TBR
MAX_IMG_BYTES = 122 * 1024 * 1024
LOG_FILE = 'notify_server.log'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8')
    ]
)
# Hides the console window on windows only (TBU)
if sys.platform == "win32":
    whnd = ctypes.windll.kernel32.GetConsoleWindow()
    if whnd != 0:
        ctypes.windll.user32.ShowWindow(whnd, 0)


class NotificationSignals(QObject):
    show_msg = pyqtSignal(str, float, float, float, str)
    hide_msg = pyqtSignal()
    img_loaded = pyqtSignal(str)


signals = NotificationSignals()
IMAGE_CACHE = {}
LOADING_URLS = set()


# Downloads images
def fetch_image_async(raw_url: str):
    try:
        qurl = QUrl(raw_url)
        img = QImage()

        if qurl.isLocalFile():
            img.load(qurl.toLocalFile())
        elif qurl.scheme() in ("http", "https"):
            req = Request(raw_url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=5) as resp:
                content_len = resp.headers.get("Content-Length")
                if content_len and int(content_len) > MAX_IMG_BYTES:
                    return
                data = resp.read(MAX_IMG_BYTES + 1)
                if len(data) <= MAX_IMG_BYTES:
                    img.loadFromData(data)

        if not img.isNull():
            IMAGE_CACHE[raw_url] = img
            signals.img_loaded.emit(raw_url)
    except Exception:
        logging.exception("[IMG ERROR] %s", raw_url)
    finally:
        LOADING_URLS.discard(raw_url)

# QTextBrowser, which displays the html
class RichNotifyBrowser(QTextBrowser):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_scale = DEFAULT_SCALE
        self.current_img_scale = DEFAULT_IMG_SCALE
        self.setOpenExternalLinks(False)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QTextBrowser.Shape.NoFrame)

    def loadResource(self, res_type: int, url: QUrl):
        if res_type == QTextDocument.ResourceType.ImageResource.value:
            raw_url = url.toString()
            if raw_url in IMAGE_CACHE:
                return IMAGE_CACHE[raw_url]
            return QImage()

        return super().loadResource(res_type, url)


def render_github_markdown(
    md_text: str,
    window_scale: float = 1.0,
    default_img_scale: float = 1.0,
    default_img_align: str = "left"
) -> str:
    # NMD to html
    def pre_parse_img(match):
        alt = match.group(1)
        url = match.group(2).strip()
        attrs_str = match.group(3) or ""

        ind_scale = default_img_scale
        align = default_img_align if default_img_align in ("left", "center", "right") else "left"

        s_match = re.search(r'scale\s*=\s*([0-9.]+)', attrs_str)
        if s_match:
            try:
                ind_scale = float(s_match.group(1))
            except ValueError:
                pass

        a_match = re.search(r'align\s*=\s*(left|center|right)', attrs_str, re.IGNORECASE)
        if a_match:
            align = a_match.group(1).lower()

        if url in IMAGE_CACHE:
            img = IMAGE_CACHE[url]
            effective_scale = window_scale * ind_scale
            max_container_w = max(40, int(400 * window_scale))
            target_w = min(int(380 * effective_scale), max_container_w)
            target_w = max(16, target_w)
            return f'<span style="margin: 4px 4px 4px 0; vertical-align: top;"><img src="{url}" width="{target_w}" alt="{alt}"></span>'

        if url not in LOADING_URLS:
            LOADING_URLS.add(url)
            threading.Thread(target=fetch_image_async, args=(url,), daemon=True).start()

        parsed_path = urlparse(url).path
        filename = os.path.basename(unquote(parsed_path)) or url
        return (
            f'<span style="margin: 4px 4px 4px 0; vertical-align: top;">'
            f'<span style="color: #8b949e; background-color: #21262d; padding: 2px 6px; border-radius: 4px;">⏳ '
            f'{filename}</span>'
            f'</span>'
        )

    md_text = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)(?:\{([^}]*)\})?', pre_parse_img, md_text)

    md_text = re.sub(r'~~(.*?)~~', r'<del>\1</del>', md_text)
    html = markdown.markdown(md_text, extensions=['fenced_code', 'tables', 'nl2br', 'sane_lists'])

    # checkboxes
    html = html.replace('<li>[ ] ', '<li style="list-style-type: none;">☐ ')
    html = html.replace('<li>[x] ', '<li style="list-style-type: none;">☑ ')
    html = html.replace('<li>[X] ', '<li style="list-style-type: none;">☑ ')

    # alerts
    alert_styles = {
        'NOTE': ('#58a6ff', 'Note'),
        'TIP': ('#3fb950', 'Tip'),
        'IMPORTANT': ('#a371f7', 'Important'),
        'WARNING': ('#d29922', 'Warning'),
        'CAUTION': ('#f85149', 'Caution'),
    }

    def replace_alert(match):
        alert_type = match.group(1)
        body = match.group(2)
        color, title = alert_styles.get(alert_type, ('#8b949e', alert_type))
        return (
            f'<table width="100%" cellspacing="0" cellpadding="8" style="margin: 6px 0; background-color: #1c2128; border-left: 4px solid {color};">'
            f'<tr><td><b style="color: {color};">▎ {title}</b><br>{body}</td></tr></table>'
        )

    html = re.sub(
        r'<blockquote>\s*<p>\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\](?:<br\s*/?>|\s)*(.*?)</p>\s*</blockquote>',
        replace_alert,
        html,
        flags=re.DOTALL
    )

    # Quotes
    html = re.sub(
        r'<blockquote>(.*?)</blockquote>',
        r'<table width="100%" cellspacing="0" cellpadding="6" style="margin: 4px 0; border-left: 3px solid #30363d; color: #8b949e;"><tr><td>\1</td></tr></table>',
        html,
        flags=re.DOTALL
    )

    # Tables
    html = html.replace('<table>', '<table border="1" cellspacing="0" cellpadding="5" style="border-collapse: collapse; border-color: #30363d; margin: 6px 0;">')
    html = html.replace('<th>', '<th style="background-color: #21262d; border-color: #30363d;">')
    html = html.replace('<td>', '<td style="border-color: #30363d;">')

    return html


class NotifyWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.current_scale = DEFAULT_SCALE
        self.current_img_scale = DEFAULT_IMG_SCALE
        self.current_img_align = DEFAULT_IMG_ALIGN
        self.current_md_text = ""
        self.init_ui()

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.hide)

        self.track_timer = QTimer(self)
        self.track_timer.timeout.connect(self.update_position)
        self.track_timer.start(100)

        signals.show_msg.connect(self.display_notification)
        signals.hide_msg.connect(self.hide)
        signals.img_loaded.connect(self.on_image_loaded)

    def init_ui(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool |
            Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowOpacity(OPACITY)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.browser = RichNotifyBrowser()
        layout.addWidget(self.browser)
        self.apply_scale(DEFAULT_SCALE, DEFAULT_IMG_SCALE)

    def apply_scale(self, scale: float, img_scale: float):
        self.current_scale = max(0.3, min(scale, 5.0))
        self.current_img_scale = max(0.1, min(img_scale, 5.0))
        self.browser.current_scale = self.current_scale
        self.browser.current_img_scale = self.current_img_scale

        base_width = int(440 * self.current_scale)
        base_font = max(6, int(14 * self.current_scale))
        pad_v = int(12 * self.current_scale)
        pad_h = int(16 * self.current_scale)
        radius = int(8 * self.current_scale)

        self.browser.setFixedWidth(base_width)
        self.browser.setStyleSheet(f"""
            QTextBrowser {{
                background-color: #161b22;
                color: #ffffff;
                border: 1px solid #30363d;
                border-radius: {radius}px;
                padding: {pad_v}px {pad_h}px;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
                font-size: {base_font}px;
            }}
        """)

        self.browser.document().setDefaultStyleSheet(f"""
            body {{ color: #ffffff; font-size: {base_font}px; }}
            code {{
                background-color: #21262d;
                color: #ff7b72;
                font-family: Consolas, monospace;
            }}
            pre {{
                background-color: #0d1117;
                padding: {int(8 * self.current_scale)}px;
                font-family: Consolas, monospace;
            }}
            a {{ color: #58a6ff; text-decoration: none; }}
            del {{ color: #8b949e; text-decoration: line-through; }}
            h1 {{ font-size: {int(22 * self.current_scale)}px; margin-bottom: 4px; }}
            h2 {{ font-size: {int(18 * self.current_scale)}px; margin-bottom: 4px; }}
            h3 {{ font-size: {int(16 * self.current_scale)}px; margin-bottom: 4px; }}
        """)

    def make_click_through(self):
        hwnd = int(self.winId())
        ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        ex_style |= win32con.WS_EX_TRANSPARENT | win32con.WS_EX_LAYERED | win32con.WS_EX_NOACTIVATE
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)

    def refresh_content_and_size(self):
        html = render_github_markdown(
            self.current_md_text,
            self.current_scale,
            self.current_img_scale,
            self.current_img_align
        )
        self.browser.setHtml(html)
        doc = self.browser.document()
        doc.setTextWidth(self.browser.viewport().width())
        doc_height = int(doc.size().height()) + int(28 * self.current_scale)
        self.browser.setFixedHeight(doc_height)
        self.adjustSize()
        self.update_position()

    def display_notification(self, md_text: str, duration: float, scale: float, img_scale: float, img_align: str):
        self.current_md_text = md_text
        self.current_img_align = img_align
        self.apply_scale(scale, img_scale)
        self.refresh_content_and_size()
        if not self.isVisible():
            self.show()
            self.make_click_through()
        self.hide_timer.start(int(duration * 1000))

    def on_image_loaded(self, url_str: str):
        if self.isVisible() and url_str in self.current_md_text:
            self.refresh_content_and_size()

    def update_position(self):
        if not self.isVisible():
            return
        cursor_pos = QCursor.pos()
        screen = QApplication.screenAt(cursor_pos) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        x = geo.right() - self.width() - MARGIN
        y = geo.top() + MARGIN
        if self.x() != x or self.y() != y:
            self.move(x, y)


class RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if 'text' in params:
            raw_text = params['text'][0]
            decoded_text = unquote(raw_text)

            try:
                duration = float(params.get('time', [DEFAULT_TIME])[0])
            except ValueError:
                duration = DEFAULT_TIME

            try:
                scale = float(params.get('scale', [DEFAULT_SCALE])[0])
            except ValueError:
                scale = DEFAULT_SCALE

            try:
                img_scale = float(params.get('img_scale', [DEFAULT_IMG_SCALE])[0])
            except ValueError:
                img_scale = DEFAULT_IMG_SCALE

            img_align = params.get('img_align', [DEFAULT_IMG_ALIGN])[0].lower()
            if img_align not in ("left", "center", "right"):
                img_align = DEFAULT_IMG_ALIGN

            client_ip, client_port = self.client_address
            logging.info(
                "New notification from: %s:%s\n"
                "Time: %.2fс | Масштаб: %.2fx | "
                "Image scale: %.2fx (%s)\n"
                "Text:\n%s\n"
                "%s",
                client_ip,
                client_port,
                duration,
                scale,
                img_scale,
                img_align,
                decoded_text,
                "-" * 50
            )

            signals.show_msg.emit(decoded_text, duration, scale, img_scale, img_align)
            self.send_response(200)
            self.send_header('Content-type', 'text/plain; charset=utf-8')
            self.end_headers()
            self.wfile.write(b"OK")
        else:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"Missing 'text' parameter")

    def log_message(self, format, *args):
        pass


def run_server():
    try:
        server = HTTPServer((HOST, PORT), RequestHandler)
        logging.info("Notify server listening on http://%s:%s", HOST, PORT)
        server.serve_forever()
    except Exception:
        logging.exception("Notify server error")


def setup_hotkey():
    keyboard.add_hotkey('insert+right shift', lambda: signals.hide_msg.emit())


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = NotifyWindow()
    setup_hotkey()
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    sys.exit(app.exec())
