import time
import os
import ctypes
import sys
sys.dont_write_bytecode = True
import threading
from urllib.parse import urlparse
import re

def is_domain_match(rule: str, url: str) -> bool:
    if not url or not rule:
        return False
    # Use regex to ensure the rule is matched as a full word/domain boundary
    # This prevents "x.com" from matching inside "netflix.com"
    pattern = r'(?:^|[^a-zA-Z0-9_-])' + re.escape(rule) + r'(?:$|[^a-zA-Z0-9_-])'
    return re.search(pattern, url, re.IGNORECASE) is not None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


if sys.stdout is None:
    class DummyStream:
        def write(self, text): pass
        def flush(self): pass
    sys.stdout = DummyStream()
    sys.stderr = DummyStream()

# from win_utils import is_window_cloaked
import uiautomation as auto

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
WRITABLE_DIR = os.path.join(ROOT_DIR, "authenticated_users_kakikomi_true")
os.makedirs(WRITABLE_DIR, exist_ok=True)

# ログファイルによる権限エラーを防ぐため、書き込み可能なフォルダにログを配置する
auto.Logger.SetLogFile(os.path.join(WRITABLE_DIR, "@AutomationLog.txt"))
CONFIG_FILE = "config.json"
STATUS_FILE = "status.txt"

from data_manager import UsageManager, load_config


class URLMonitor:
    def __init__(self, manager, config):
        self.manager = manager
        self.config = config
        self.white_list = config.get("WHITE_LIST", [])
        self.time_limits = config.get("TIME_LIMITS", {})
        self.block_list = config.get("BLOCK_LIST", [])
        self.url_cache = {}
        
        self.config_path = os.path.join(BASE_DIR, CONFIG_FILE)
        self.last_config_mtime = os.path.getmtime(self.config_path) if os.path.exists(self.config_path) else 0

    def _perform_block(self, hwnd):
        try:
            fg_hwnd = ctypes.windll.user32.GetForegroundWindow()
            if fg_hwnd == hwnd:
                import uiautomation as auto
                auto.SetGlobalSearchTimeout(1.0)
                try:
                    win_ctrl = auto.ControlFromHandle(hwnd)
                except BaseException:
                    win_ctrl = auto.WindowControl(searchDepth=1, Handle=hwnd)
                win_ctrl.SetFocus()
                win_ctrl.SendKeys('{Ctrl}w')
            else:
                ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)
        except BaseException:
            pass

    def _extract_url_from_title(self, title):
        if not title:
            return None
        title = title.lower()
        if "youtube" in title:
            if "shorts" in title:
                return "youtube.com/shorts"
            return "youtube.com"
        if " / x" in title or " - x" in title or "x" == title.strip():
            return "x.com"
        if "tiktok" in title:
            return "tiktok.com"
        if "instagram" in title:
            return "instagram.com"
        if "pornhub" in title:
            return "pornhub.com"
        if "xvideos" in title:
            return "xvideos.com"
        if "missav" in title:
            return "missav.ai"
        if "duckduckgo" in title:
            return "duckduckgo.com"
        if "yahoo!知恵袋" in title or "yahoo! chiebukuro" in title:
            return "chiebukuro.yahoo.co.jp"
        if "yahoo" in title:
            return "yahoo.co.jp"

        # 動的マッチング：設定されたブロックリスト・制限リストから推測する
        all_domains = list(self.block_list) + list(self.time_limits.keys())
        title_no_spaces = title.replace(' ', '')
        
        # 一般的すぎるため、タイトル単体での推測に使ってはいけない単語リスト（ストップワード）
        STOP_WORDS = {'app', 'web', 'mail', 'search', 'video', 'net', 'com', 'site', 'link', 'blog', 'news', 'info', 'shop', 'store', 'online', 'free', 'tv', 'live', 'cam', 'chat'}
        
        # 一般的なサフィックス（トップレベルドメインなど）のリスト
        KNOWN_SUFFIXES = {'co', 'ne', 'ac', 'or', 'go', 'com', 'org', 'net', 'jp', 'uk', 'au', 'tw', 'cz', 'io', 'ai', 'tv', 'link', 'app', 'xyz', 'cc', 'to', 'is', 'me', 'ws', 'cr'}

        for domain in all_domains:
            if 'notion' in domain.lower():
                continue
            
            has_path = '/' in domain
            clean_domain = domain.split('/')[0]
            parts = clean_domain.split('.')
            
            # 1. ドメイン解析・キーワード抽出ロジックの高度化
            main_part = ""
            if len(parts) >= 2:
                # 後ろから見ていき、サフィックスではない最初の部分を採用する
                for i in range(len(parts) - 1, -1, -1):
                    if parts[i] not in KNOWN_SUFFIXES:
                        main_part = parts[i]
                        break
                # 全てサフィックスだった場合（例: app.link）は先頭を採用
                if not main_part:
                    main_part = parts[0]
            else:
                main_part = parts[0]
                
            # googleなどの汎用ドメインで、サブドメインが指定されている場合はサブドメインをマッチング対象にする
            if main_part in ['google', 'yahoo', 'amazon', 'bing', 'naver', 'yandex', 'baidu'] and len(parts) > 1 and parts[0] != main_part:
                main_part = parts[0]
                
            # 2. タイトルマッチング条件の厳格化
            if len(main_part) < 4 or main_part in STOP_WORDS:
                # ドメインからサフィックスを除いた構成要素がタイトルに含まれているかチェック
                required_parts = [p for p in parts if p not in KNOWN_SUFFIXES]
                if not required_parts:
                    required_parts = parts
                
                # 全ての必須キーワードがタイトルに含まれていれば推測成功とする
                # 誤検知を防ぐため、1パーツあたりの最低文字数は3文字(len>2)とする
                if all(len(p) > 2 and p in title_no_spaces for p in required_parts):
                    if has_path:
                        return clean_domain
                    else:
                        return domain
            else:
                # 十分な長さがあり、ストップワードでもない場合は単体マッチング
                if main_part in title_no_spaces:
                    if has_path:
                        return clean_domain
                    else:
                        return domain
                
        return None

    def _extract_url(self, hwnd, title):
        import uiautomation as auto
        auto.SetGlobalSearchTimeout(0.2)
        try:
            try:
                window = auto.ControlFromHandle(hwnd)
            except BaseException:
                window = auto.WindowControl(searchDepth=1, Handle=hwnd)

            if 'firefox' in title.lower() or 'mozilla' in title.lower():
                urlbar = window.ComboBoxControl(AutomationId="urlbar-input", searchDepth=10)
                if urlbar.Exists(0, 0):
                    try:
                        val = urlbar.GetValuePattern().Value
                        if val:
                            return val
                    except BaseException:
                        pass

                doc = window.DocumentControl(searchDepth=10)
                if doc.Exists(0, 0):
                    try:
                        val = doc.GetValuePattern().Value
                        if val and ('http://' in val or 'https://' in val or 'about:' in val):
                            return val
                    except BaseException:
                        pass
            else:
                edit = auto.EditControl(searchFromControl=window, AccessKey="Ctrl+L")
                if edit.Exists(0, 0):
                    try:
                        val = edit.GetValuePattern().Value
                        if val:
                            return val
                    except BaseException:
                        pass

                edit = window.Control(
                    ControlType=auto.ControlType.EditControl,
                    Name="アドレスと検索バー",
                    searchDepth=6)
                if not edit.Exists(0, 0):
                    edit = window.Control(
                        ControlType=auto.ControlType.EditControl,
                        Name="Address and search bar",
                        searchDepth=6)
                if not edit.Exists(0, 0):
                    edit = window.EditControl()

                if edit.Exists(0, 0):
                    try:
                        val = edit.GetValuePattern().Value
                        if val:
                            return val
                    except BaseException:
                        pass
        except BaseException:
            pass

        return self._extract_url_from_title(title)

    def _is_limited(self, url):
        return next((d for d in self.time_limits if is_domain_match(d, url)), None)

    def start(self):
        last_check_time = time.time()
        while True:
            try:
                if os.path.exists(self.config_path):
                    current_mtime = os.path.getmtime(self.config_path)
                    if current_mtime > self.last_config_mtime:
                        self.last_config_mtime = current_mtime
                        self.config = load_config()
                        self.white_list = self.config.get("WHITE_LIST", [])
                        self.time_limits = self.config.get("TIME_LIMITS", {})
                        self.block_list = self.config.get("BLOCK_LIST", [])

                now = time.time()
                elapsed_seconds = now - last_check_time
                last_check_time = now

                hwnds = []
                def get_hwnd(hwnd, lParam):
                    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                    buff = ctypes.create_unicode_buffer(length + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                    title = buff.value
                    title_clean = title.replace('\u200b', '')
                    if ctypes.windll.user32.IsWindowVisible(hwnd):
                        if 'Google Chrome' in title_clean or 'Microsoft Edge' in title_clean or 'Mozilla Firefox' in title_clean or 'Firefox' in title_clean:
                            class_buff = ctypes.create_unicode_buffer(256)
                            ctypes.windll.user32.GetClassNameW(hwnd, class_buff, 256)
                            if 'Chrome_WidgetWin_1' in class_buff.value or 'MozillaWindowClass' in class_buff.value:
                                hwnds.append((hwnd, title))
                    return True

                EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
                ctypes.windll.user32.EnumWindows(EnumWindowsProc(get_hwnd), 0)

                status_priority = 0
                status_text = "💤  Idle"
                counted_domains = set()
                new_url_cache = {}

                for hwnd, title in hwnds:
                    cache_key = (hwnd, title)
                    if cache_key in self.url_cache:
                        current_url = self.url_cache[cache_key]
                    else:
                        current_url = self._extract_url(hwnd, title)
                    new_url_cache[cache_key] = current_url

                    if not current_url:
                        continue

                    url_base = current_url.split('?')[0]

                    whitelisted_word = next(
                        (w for w in self.white_list if is_domain_match(w, url_base)), None)
                    if whitelisted_word:
                        if status_priority < 1:
                            status_text = f"🛡️  Allowed: {whitelisted_word}"
                            status_priority = 1
                        continue

                    blocked_word = next(
                        (w for w in self.block_list if is_domain_match(w, url_base)), None)
                    if blocked_word:
                        status_text = f"🚫  BLOCKED: {blocked_word}"
                        status_priority = 4
                        self._perform_block(hwnd)
                        continue

                    limited_domain = next(
                        (d for d in self.time_limits if is_domain_match(d, current_url)), None)
                    if limited_domain:
                        domain_config = self.time_limits[limited_domain]
                        max_seconds = domain_config.get("max_seconds", 0)
                        allow_windows = domain_config.get("allow_windows", [])

                        outside_window = False
                        if allow_windows:
                            import datetime
                            now_time = datetime.datetime.now().time()
                            is_inside = False
                            for win in allow_windows:
                                try:
                                    s_time = datetime.datetime.strptime(win["start"], "%H:%M").time()
                                    e_time = datetime.datetime.strptime(win["end"], "%H:%M").time()
                                    if s_time <= e_time:
                                        if s_time <= now_time <= e_time:
                                            is_inside = True
                                            break
                                    else:
                                        # Spans midnight (e.g., 22:00 to 05:00)
                                        if now_time >= s_time or now_time <= e_time:
                                            is_inside = True
                                            break
                                except Exception:
                                    pass
                            if not is_inside:
                                outside_window = True

                        if outside_window:
                            status_text = f"🚫  TIME OUT (Window): {limited_domain}"
                            status_priority = 4
                            self._perform_block(hwnd)
                            continue

                        if limited_domain not in counted_domains:
                            self.manager.add_usage(
                                limited_domain, elapsed_seconds)
                            counted_domains.add(limited_domain)

                        used = self.manager.get_usage(limited_domain)
                        limit = max_seconds

                        if used >= limit:
                            status_text = f"⌛  TIME UP: {limited_domain}"
                            status_priority = 3
                            self._perform_block(hwnd)
                        else:
                            if status_priority < 2:
                                status_text = f"⏱  Counting: {limited_domain}"
                                status_priority = 2
                    else:
                        if status_priority < 1:
                            status_text = "✅  Safe Browsing"
                            status_priority = 1

                self.url_cache = new_url_cache

                # ステータスをファイルに書き出してGUI側に伝える
                with open(os.path.join(WRITABLE_DIR, STATUS_FILE), "w", encoding='utf-8') as f:
                    f.write(status_text)
                    
                loop_time = time.time() - now
                if loop_time > 1.0:
                    with open(os.path.join(WRITABLE_DIR, "monitor_slow.txt"), "a") as f:
                        f.write(f"SLOW LOOP: {loop_time:.2f}s\n")

            except Exception as e:
                import traceback
                with open(os.path.join(WRITABLE_DIR, "loop_error.txt"), "a", encoding="utf-8") as err_f:
                    err_f.write(traceback.format_exc() + "\n")

            sleep_time = 1.0 - (time.time() - now)
            if sleep_time > 0:
                time.sleep(sleep_time)


def main():
    ERROR_ALREADY_EXISTS = 183
    ctypes.windll.kernel32.SetLastError(0)
    mutex = ctypes.windll.kernel32.CreateMutexW(
        None, False, "URLBlocker_Monitor_Mutex_07")  # noqa: F841
    if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        return

    config = load_config()
    manager = UsageManager(config)

    monitor = URLMonitor(manager, config)
    monitor.start()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        with open(os.path.join(WRITABLE_DIR, "monitor_error.log"), "w", encoding='utf-8') as f:
            f.write(traceback.format_exc())
