# AgiMate Connector Desktop

This connector acts on the user's computer. Everything it can do is a tool:
screenshots, windows and applications, notifications, speech, files and
system information. Use them instead of asking the user to look something up
or run a command themselves.

Screenshots and other binary results come back as uploaded file references
(`{"file": {"id", "mime", "size"}}`), not inline data.

## What is available

- `screenshot_fullscreen` — capture a monitor.
- `screenshot_window` — capture one window; get `window_id` from `windows_list`.
- `screenshot_region` — capture a rectangle of the screen.
- `windows_list` — open windows with ids, titles, app names and bounds.
- `apps_list` — running applications that have visible windows.
- `notification_show` — show a system notification.
- `notification_show_modal` — show a modal dialog the user must dismiss.
- `tts_speak` — speak text with the system voice.
- `tts_stop` — stop the current speech.
- `files_list` — list the configured directory's files and folders.
- `sysinfo_snapshot` — CPU, memory, disks, network, uptime, OS and screens.
- `sysinfo_screens` — display resolution, DPI, refresh rate and geometry.

## How to use it

- Pick the narrowest tool that answers the request; `screenshot_region` beats
  a full-screen shot when the user names one part of the screen.
- Read facts from `sysinfo_*` and `windows_list` instead of guessing.
- Notifications and speech interrupt the user: keep them short and send them
  only when the user asked for them or the result is worth the interruption.
- Ask before an action that changes what the user sees or hears, if the
  request is ambiguous.
