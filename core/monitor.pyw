"""
monitor.pyw

Multi-browser real-time URL inspection, rule evaluation, usage tracking, and tab-blocking engine
(disguised as SpoolerSub_helper.exe).
"""

import time
import os
import ctypes
import sys
sys.dont_write_bytecode = True
from typing import Any, Dict, List, Tuple

BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

if sys.stdout is None:
    class DummyStream:
        def write(self, text: str) -> None: pass
        def flush(self) -> None: pass
    sys.stdout = DummyStream()
    sys.stderr = DummyStream()

import uiautomation as auto

ROOT_DIR: str = os.path.dirname(BASE_DIR)
WRITABLE_DIR: str = os.path.join(ROOT_DIR, "authenticated_users_kakikomi_true")
os.makedirs(WRITABLE_DIR, exist_ok=True)

# ログファイルによる権限エラーを防ぐため、書き込み可能なフォルダにログを配置する
auto.Logger.SetLogFile(os.path.join(WRITABLE_DIR, "@AutomationLog.txt"))
CONFIG_FILE: str = "config.json"
STATUS_FILE: str = "status.txt"

from data_manager import UsageManager, load_config
from url_extractor import is_domain_match, extract_url


class URLMonitor:
    """
    Continuously inspects visible browser windows, evaluates Allow/Block/Time-Limit rules,
    updates usage tracking and status IPC, and closes restricted tabs or windows.
    """

    def __init__(self, manager: UsageManager, config: Dict[str, Any]) -> None:
        """
        Initializes the URLMonitor with usage manager and rule configuration.

        Args:
            manager (UsageManager): Encrypted daily usage tracking manager.
            config (Dict[str, Any]): Initial rule configuration dictionary.
        """
        self.manager: UsageManager = manager
        self.config: Dict[str, Any] = config
        self.white_list: List[str] = config.get("WHITE_LIST", [])
        self.time_limits: Dict[str, Any] = config.get("TIME_LIMITS", {})
        self.block_list: List[str] = config.get("BLOCK_LIST", [])
        self.url_cache: Dict[Tuple[int, str], Any] = {}

        self.config_path: str = os.path.join(BASE_DIR, CONFIG_FILE)
        self.last_config_mtime: float = os.path.getmtime(self.config_path) if os.path.exists(self.config_path) else 0

    def _perform_block(self, hwnd: int) -> None:
        """
        Closes the active tab (Ctrl+W) if the target browser is foregrounded,
        or sends WM_CLOSE to close the background browser window.

        Args:
            hwnd (int): Target browser window handle.
        """
        try:
            fg_hwnd = ctypes.windll.user32.GetForegroundWindow()
            if fg_hwnd == hwnd:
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

    def start(self) -> None:
        """
        Runs the 1-second polling loop for browser window enumeration, rule evaluation,
        time accumulation, and IPC status updates.
        """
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
                        current_url = extract_url(hwnd, title, self.block_list, self.time_limits)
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

            except Exception:
                import traceback
                with open(os.path.join(WRITABLE_DIR, "loop_error.txt"), "a", encoding="utf-8") as err_f:
                    err_f.write(traceback.format_exc() + "\n")

            sleep_time = 1.0 - (time.time() - now)
            if sleep_time > 0:
                time.sleep(sleep_time)


def main() -> None:
    """
    Monitor process entry point. Acquires monitor mutex and starts the URLMonitor loop.
    """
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
