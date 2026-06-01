import argparse
import datetime as dt
import re
import sys
import time
from typing import List, Optional, Tuple


def log(msg: str) -> None:
    print(f"[{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def import_or_exit():
    missing = []
    for name in ["pygetwindow", "pyautogui", "pyperclip", "uiautomation"]:
        try:
            __import__(name)
        except Exception:
            missing.append(name)
    if missing:
        log("Missing Python packages: " + ", ".join(missing))
        log("Run: python -m pip install " + " ".join(missing))
        sys.exit(2)


def find_window(target: str):
    import pygetwindow as gw

    windows = [w for w in gw.getAllWindows() if w.title and target.lower() in w.title.lower()]
    if not windows:
        return None
    windows.sort(key=lambda w: ((not getattr(w, 'isMinimized', False)), w.width * w.height), reverse=True)
    return windows[0]


def activate_window(win) -> bool:
    try:
        if getattr(win, "isMinimized", False):
            win.restore()
            time.sleep(0.5)
        win.activate()
        time.sleep(0.6)
        return True
    except Exception as e:
        log(f"Could not activate target window: {e}")
        return False


def read_text_by_uia(hwnd: int, max_depth: int = 10, max_chars: int = 200000) -> str:
    """Read terminal/window text through Windows UI Automation.

    No keyboard shortcuts. No mouse drag. This should not interrupt Codex.
    """
    import uiautomation as auto

    root = auto.ControlFromHandle(hwnd)
    if root is None:
        return ""

    texts: List[str] = []
    seen = set()

    def add_text(s: Optional[str]) -> None:
        if not s:
            return
        s = str(s)
        if not s.strip():
            return
        key = s.strip()[:500]
        if key in seen:
            return
        seen.add(key)
        texts.append(s)

    def try_patterns(ctrl) -> None:
        try:
            tp = ctrl.GetTextPattern()
            if tp:
                add_text(tp.DocumentRange.GetText(-1))
        except Exception:
            pass
        try:
            vp = ctrl.GetValuePattern()
            if vp:
                add_text(vp.Value)
        except Exception:
            pass
        try:
            lp = ctrl.GetLegacyIAccessiblePattern()
            if lp:
                add_text(lp.Value)
                add_text(lp.Name)
        except Exception:
            pass

    def walk(ctrl, depth: int) -> None:
        if len("\n".join(texts)) > max_chars:
            return
        if depth > max_depth:
            return
        try_patterns(ctrl)
        try:
            children = ctrl.GetChildren()
        except Exception:
            children = []
        for ch in children:
            walk(ch, depth + 1)

    walk(root, 0)
    if not texts:
        return ""

    longest = max(texts, key=len)
    if len(longest) >= 50:
        return longest[-max_chars:]
    return "\n".join(texts)[-max_chars:]


def non_empty_tail(text: str, last_lines: int) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    text = re.sub(r"\x1b\].*?(\x07|\x1b\\)", "", text)
    lines = [ln.rstrip() for ln in text.split("\n") if ln.strip()]
    return "\n".join(lines[-last_lines:])


LIMIT_NEEDLES = [
    "usage limit",
    "hit your usage limit",
    "rate limit",
    "quota",
    "try again at",
    "try again in",
    "goal hit usage limits",
    "not enough credits",
    "purchase more credits",
]


def has_usage_limit(tail: str) -> bool:
    t = tail.lower()
    return any(n in t for n in LIMIT_NEEDLES)


def has_possible_running_text(tail: str) -> bool:
    t = tail.lower()
    running_needles = [
        "with tests green",
        "i'll inspect",
        "i will inspect",
        "•",
        "goal active",
        "working",
        "running",
        "updated",
        "current state",
    ]
    return any(n in t for n in running_needles)


def parse_retry_time(tail: str, buffer_minutes: int) -> Optional[dt.datetime]:
    now = dt.datetime.now()
    t = tail.replace("\u202f", " ")

    # Examples: try again at 6:22 PM, retry at 18:22
    m = re.search(r"try again at\s+([0-9]{1,2}:[0-9]{2}\s*(?:AM|PM|am|pm)?)", t, re.I)
    if m:
        raw = re.sub(r"\s+", " ", m.group(1).strip())
        parsed = None
        for fmt in ["%I:%M %p", "%H:%M"]:
            try:
                parsed_time = dt.datetime.strptime(raw.upper(), fmt).time()
                parsed = dt.datetime.combine(now.date(), parsed_time)
                break
            except Exception:
                pass
        if parsed:
            if parsed <= now:
                parsed += dt.timedelta(days=1)
            return parsed + dt.timedelta(minutes=buffer_minutes)

    # Examples: try again in 4h 57m, 4 hours 57 minutes, 15m
    m = re.search(
        r"try again in\s+(?:(\d+)\s*(?:h|hr|hrs|hour|hours))?\s*(?:(\d+)\s*(?:m|min|mins|minute|minutes))?",
        t,
        re.I,
    )
    if m and (m.group(1) or m.group(2)):
        h = int(m.group(1) or 0)
        mi = int(m.group(2) or 0)
        return now + dt.timedelta(hours=h, minutes=mi + buffer_minutes)

    return None


def sleep_interruptibly(seconds: float, label: str = "Waiting") -> None:
    deadline = time.time() + max(0, seconds)
    while True:
        remaining = deadline - time.time()
        if remaining <= 0:
            return
        log(f"{label}: {int(remaining)}s left.")
        time.sleep(min(60, max(1, remaining)))


def sleep_until(target: dt.datetime) -> None:
    while True:
        remaining = (target - dt.datetime.now()).total_seconds()
        if remaining <= 0:
            return
        log(f"Waiting until {target.strftime('%Y-%m-%d %H:%M:%S')} ({int(remaining)}s left).")
        time.sleep(min(60, max(1, remaining)))


def send_command(win, command: str = "/goal resume") -> None:
    import pyautogui
    import pyperclip

    if not activate_window(win):
        raise RuntimeError("Could not activate target window before sending command.")

    old_clip = None
    try:
        old_clip = pyperclip.paste()
    except Exception:
        pass

    log(f"Pasting command: {command}")
    pyperclip.copy(command)
    time.sleep(0.2)
    pyautogui.hotkey("ctrl", "v")
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)

    if old_clip is not None:
        try:
            time.sleep(0.2)
            pyperclip.copy(old_clip)
        except Exception:
            pass


def read_tail_for_window(win, last_lines: int) -> Tuple[str, str]:
    # UIA is read-only, but focusing the window helps make the active terminal tab expose fresh text.
    activate_window(win)
    text = read_text_by_uia(win._hWnd)
    tail = non_empty_tail(text, last_lines)
    return text, tail


def parse_at_time(raw_at: str) -> Optional[dt.datetime]:
    now = dt.datetime.now()
    raw = raw_at.strip()
    parsed = None
    for fmt in ["%I:%M %p", "%H:%M"]:
        try:
            parsed_time = dt.datetime.strptime(raw.upper(), fmt).time()
            parsed = dt.datetime.combine(now.date(), parsed_time)
            break
        except Exception:
            pass
    if not parsed:
        return None
    if parsed <= now:
        parsed += dt.timedelta(days=1)
    return parsed


def resolve_initial_schedule(args, win) -> Tuple[Optional[dt.datetime], bool]:
    """Return (schedule_time, should_send_initially)."""
    if args.now:
        return dt.datetime.now(), True
    if args.at:
        parsed = parse_at_time(args.at)
        if not parsed:
            raise ValueError(f"Could not parse --at time: {args.at!r}")
        return parsed, True
    if args.after_minutes or args.after_hours:
        return dt.datetime.now() + dt.timedelta(minutes=args.after_minutes, hours=args.after_hours), True
    if args.smart:
        text, tail = read_tail_for_window(win, args.last_lines)
        log(f"UIA raw text length: {len(text)}")
        log("-----TAIL START-----")
        print(tail, flush=True)
        log("-----TAIL END-----")
        if not tail.strip():
            log("No readable tail. Not sending initial command.")
            return None, False
        if has_usage_limit(tail):
            scheduled = parse_retry_time(tail, args.buffer_minutes)
            if scheduled:
                log(f"Usage-limit detected. Scheduled initial resume at {scheduled.strftime('%Y-%m-%d %H:%M:%S')}.")
                return scheduled, True
            log("Usage-limit detected, but could not parse retry time. Use --at or --after-minutes.")
            return None, False
        log("No usage-limit text detected in tail. No initial resume needed.")
        return None, False
    return None, False


def handle_limit_event(args, win, tail: str) -> bool:
    """Given a tail that looks rate-limited, wait until retry time and send /goal resume.

    Returns True if a command was sent and read-back no longer looks limited.
    Returns False if it could not recover yet, but watch mode can continue.
    """
    scheduled = parse_retry_time(tail, args.buffer_minutes)
    if scheduled:
        log(f"Usage-limit detected. Next resume scheduled at {scheduled.strftime('%Y-%m-%d %H:%M:%S')}.")
        sleep_until(scheduled)
    else:
        log(f"Usage-limit detected but retry time not found. Waiting fallback {args.retry_minutes} minutes.")
        sleep_interruptibly(args.retry_minutes * 60, "Fallback retry wait")

    attempts = 0
    max_retries = args.max_retries
    # In watch mode, max_retries=-1 means infinite retry for a detected limit event.
    while True:
        attempts += 1
        current_win = find_window(args.target)
        if not current_win:
            log(f"Target window disappeared: {args.target!r}")
            return False
        send_command(current_win, args.command)
        log(f"Command sent for limit event. Attempt {attempts}.")

        if not args.read_back:
            log("Read-back disabled; assuming command was sent. Watch loop will scan again later.")
            return True

        log(f"Waiting {args.read_back_seconds}s before UIA read-back.")
        time.sleep(args.read_back_seconds)
        _, readback_tail = read_tail_for_window(current_win, args.last_lines)
        log("-----READBACK TAIL START-----")
        print(readback_tail, flush=True)
        log("-----READBACK TAIL END-----")

        if not readback_tail.strip():
            log("Read-back tail empty. Not retrying immediately to avoid spam.")
            return False
        if has_usage_limit(readback_tail):
            if max_retries >= 0 and attempts > max_retries:
                log("Still rate-limited, but max retries reached for this limit event.")
                return False
            retry_target = parse_retry_time(readback_tail, args.buffer_minutes)
            if retry_target:
                log(f"Still rate-limited. New parsed retry time: {retry_target.strftime('%Y-%m-%d %H:%M:%S')}.")
                sleep_until(retry_target)
            else:
                log(f"Still rate-limited. Retrying in {args.retry_minutes} minutes.")
                sleep_interruptibly(args.retry_minutes * 60, "Retry wait")
            continue

        log("No usage-limit text detected after send. Codex likely resumed.")
        return True


def run_watch(args, win, initial_delay_seconds: float = 0) -> int:
    log("Watch mode enabled.")
    log(f"Scan interval: every {args.scan_minutes} minutes.")
    log("Watcher only sends /goal resume when the readable tail contains usage-limit text.")

    if initial_delay_seconds > 0:
        sleep_interruptibly(initial_delay_seconds, "First watch scan wait")

    while True:
        win = find_window(args.target)
        if not win:
            log(f"Target window not found: {args.target!r}. Will retry window lookup in {args.window_retry_minutes} minutes.")
            sleep_interruptibly(args.window_retry_minutes * 60, "Window retry wait")
            continue

        text, tail = read_tail_for_window(win, args.last_lines)
        log(f"UIA raw text length: {len(text)}")
        log("-----WATCH TAIL START-----")
        print(tail, flush=True)
        log("-----WATCH TAIL END-----")

        if not tail.strip():
            log("Readable tail empty. Sleeping until next scan to avoid touching Codex.")
            sleep_interruptibly(args.scan_minutes * 60, "Next scan wait")
            continue

        if has_usage_limit(tail):
            handle_limit_event(args, win, tail)
            log(f"Limit handling done. Next normal scan in {args.scan_minutes} minutes.")
            sleep_interruptibly(args.scan_minutes * 60, "Next scan wait")
            continue

        log("No usage-limit text detected. Codex appears not rate-limited from the latest tail.")
        sleep_interruptibly(args.scan_minutes * 60, "Next scan wait")


def main() -> int:
    parser = argparse.ArgumentParser(description="Codex UIA Watch Resumer v8")
    parser.add_argument("--target", required=True, help="Substring of the Codex terminal window title.")
    parser.add_argument("--smart", action="store_true", help="Initial smart scheduling based on usage-limit text.")
    parser.add_argument("--inspect", action="store_true", help="Only read and print tail. Do not send anything.")
    parser.add_argument("--watch", action="store_true", help="Keep scanning every --scan-minutes and resume again if usage-limit appears.")
    parser.add_argument("--watch-only", action="store_true", help="Do not do an initial send/schedule; just start the periodic watch loop.")
    parser.add_argument("--now", action="store_true", help="Send /goal resume immediately before optional watch mode.")
    parser.add_argument("--at", default="", help="Local time to send, e.g. '6:24 PM' or '18:24'.")
    parser.add_argument("--after-minutes", type=float, default=0)
    parser.add_argument("--after-hours", type=float, default=0)
    parser.add_argument("--last-lines", type=int, default=12)
    parser.add_argument("--buffer-minutes", type=int, default=2)
    parser.add_argument("--max-retries", type=int, default=3, help="Retries per detected limit event. Use -1 for infinite retries.")
    parser.add_argument("--retry-minutes", type=float, default=15)
    parser.add_argument("--read-back-seconds", type=float, default=20)
    parser.add_argument("--read-back", action="store_true", default=True)
    parser.add_argument("--no-read-back", dest="read_back", action="store_false")
    parser.add_argument("--command", default="/goal resume")
    parser.add_argument("--scan-minutes", type=float, default=120, help="Watch scan interval. Default: 120 minutes.")
    parser.add_argument("--first-scan-minutes", type=float, default=None, help="Delay before the first watch scan. Default: same as --scan-minutes after an initial send, otherwise 0.")
    parser.add_argument("--window-retry-minutes", type=float, default=5)
    args = parser.parse_args()

    import_or_exit()

    log("Codex UIA Watch Resumer v8 started.")
    log("Read method: Windows UI Automation. No Ctrl+Shift+A/C, no Ctrl+C, no mouse drag.")

    win = find_window(args.target)
    if not win:
        log(f"Target window not found: {args.target!r}")
        return 1
    log(f"Target window: {win.title!r}")

    if args.inspect:
        text, tail = read_tail_for_window(win, args.last_lines)
        log(f"UIA raw text length: {len(text)}")
        log("-----TAIL START-----")
        print(tail, flush=True)
        log("-----TAIL END-----")
        if not tail.strip():
            log("No UIA text was readable. Windows Terminal may not expose terminal contents to UI Automation on this machine.")
        return 0

    initial_sent_or_scheduled = False

    if not args.watch_only:
        try:
            scheduled, should_send = resolve_initial_schedule(args, win)
        except ValueError as e:
            log(str(e))
            return 2

        if should_send and scheduled:
            sleep_until(scheduled)
            win = find_window(args.target)
            if not win:
                log(f"Target window disappeared: {args.target!r}")
                return 1
            send_command(win, args.command)
            initial_sent_or_scheduled = True
            log("Initial command sent.")
        elif not args.watch:
            log("Nothing to do. Use --smart, --now, --at, --after-minutes/--after-hours, or --watch-only --watch.")
            return 2

    if args.watch:
        if args.first_scan_minutes is not None:
            first_delay = args.first_scan_minutes * 60
        elif initial_sent_or_scheduled:
            first_delay = args.scan_minutes * 60
        else:
            first_delay = 0
        return run_watch(args, win, initial_delay_seconds=first_delay)

    log("Watch mode is off. Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
