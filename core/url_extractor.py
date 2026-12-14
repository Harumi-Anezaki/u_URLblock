"""
url_extractor.py

Browser URL extraction, window-title fallback domain inference, and boundary-safe domain matching utilities.
"""

import re
from typing import Any, Dict, Iterable, Optional
import uiautomation as auto


def is_domain_match(rule: str, url: str) -> bool:
    """
    Checks whether a rule matches a URL at word/domain boundaries (case-insensitive).

    Args:
        rule (str): Domain or keyword rule to match.
        url (str): Target URL or inferred domain string.

    Returns:
        bool: True if matched on boundaries, False otherwise.
    """
    if not url or not rule:
        return False
    # Use regex to ensure the rule is matched as a full word/domain boundary
    # This prevents "x.com" from matching inside "netflix.com"
    pattern = r'(?:^|[^a-zA-Z0-9_-])' + re.escape(rule) + r'(?:$|[^a-zA-Z0-9_-])'
    return re.search(pattern, url, re.IGNORECASE) is not None


def extract_url_from_title(
    title: Optional[str],
    block_list: Iterable[str],
    time_limits: Dict[str, Any]
) -> Optional[str]:
    """
    Infers a target domain from a browser window title when UI Automation cannot read the address bar.

    Args:
        title (Optional[str]): Browser window title.
        block_list (Iterable[str]): Configured block list rules.
        time_limits (Dict[str, Any]): Configured time-limited domains.

    Returns:
        Optional[str]: Inferred domain string or None if no match is found.
    """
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
    all_domains = list(block_list) + list(time_limits.keys())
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


def extract_url(
    hwnd: int,
    title: str,
    block_list: Iterable[str],
    time_limits: Dict[str, Any]
) -> Optional[str]:
    """
    Extracts the active tab URL from a Chrome, Edge, or Firefox window via Windows UI Automation,
    falling back to window-title inference if unavailable.

    Args:
        hwnd (int): Target browser window handle.
        title (str): Target browser window title.
        block_list (Iterable[str]): Configured block list rules.
        time_limits (Dict[str, Any]): Configured time-limited domains.

    Returns:
        Optional[str]: Extracted or inferred URL string, or None.
    """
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

    return extract_url_from_title(title, block_list, time_limits)
