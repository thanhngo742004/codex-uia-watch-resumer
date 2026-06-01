# Codex UIA Watch Resumer v8

This version is based on v7 UI Automation reading, then adds a long-running watch loop.

It does **not** use:

- Ctrl+Shift+A
- Ctrl+Shift+C
- Ctrl+C
- mouse drag selection

It reads terminal text with Windows UI Automation, checks the last N non-empty lines, and only sends `/goal resume` when the visible tail contains usage-limit text.

## 1. List window titles

```powershell
powershell -ExecutionPolicy Bypass -File .\List-Windows.ps1
```

Use a stable substring such as:

```text
NovelTranslatorStudio
```

## 2. Inspect safely

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-CodexUIAWatchResumerV8.ps1 -Target "NovelTranslatorStudio" -Inspect -LastLines 12
```

## 3. Best command for your workflow

If Codex is already running now and you want the tool to check every 2 hours:

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-CodexUIAWatchResumerV8.ps1 -Target "NovelTranslatorStudio" -Watch -WatchOnly -ScanMinutes 120 -LastLines 12
```

Behavior:

```text
read latest tail now
if no usage-limit: sleep 2h
if usage-limit: parse try-again time, wait, send /goal resume
then keep scanning every 2h
```

## 4. Resume now, then scan every 2 hours

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-CodexUIAWatchResumerV8.ps1 -Target "NovelTranslatorStudio" -Now -Watch -ScanMinutes 120 -LastLines 12
```

After sending `/goal resume`, first scan defaults to 2 hours later.

## 5. Smart initial resume, then scan every 2 hours

If Codex is currently rate-limited and the tail says something like `try again at 6:22 PM`:

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-CodexUIAWatchResumerV8.ps1 -Target "NovelTranslatorStudio" -Smart -Watch -ScanMinutes 120 -LastLines 12
```

It will parse the retry time, send `/goal resume` then keep scanning.

## 6. Useful options

```powershell
-LastLines 12          # only inspect latest non-empty lines
-ScanMinutes 120       # periodic check interval
-BufferMinutes 2       # wait 2 extra minutes after parsed retry time
-RetryMinutes 15       # fallback retry interval if still limited
-MaxRetries 3          # retries per detected limit event; use -1 for infinite
-FirstScanMinutes 0    # scan immediately after initial resume instead of waiting 2h
-NoReadBack            # send and do not do immediate read-back
```

## Notes

- This tool cannot check quota through an API. It checks the text that Codex currently exposes in the terminal.
- It should not spam `/goal resume`: it only sends when the latest tail contains usage-limit/rate-limit text.
- Keep the Codex terminal window open. Do not target the PowerShell window running this watcher.
