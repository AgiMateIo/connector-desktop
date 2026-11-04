# AgiMate Desktop

Use these tools to act on the user's computer. Screenshots and other binary
results come back as uploaded file references, not inline data.

## Screenshots
- `screenshot_fullscreen` — capture a monitor; `screen_index` selects it.
- `screenshot_window` — capture one window; get `window_id` from `windows_list` first.
- `screenshot_region` — capture a rectangle via `x`, `y`, `width`, `height`.

## Windows and applications
- `windows_list` — list open windows with ids, titles, app names and bounds.
- `apps_list` — list running applications that have visible windows.

## Notifications
- `notification_show` — show a system notification.
- `notification_show_modal` — show a modal dialog the user must dismiss.

## Speech
- `tts_speak` — speak text with the system voice.
- `tts_stop` — stop the current speech.

## Files
- `files_list` — list a directory inside the configured base directory.

## System information
- `sysinfo_snapshot` — CPU, memory, disks, network, uptime, OS and screens.
- `sysinfo_screens` — display resolution, DPI, refresh rate and geometry.

Prefer the narrowest tool for the request. Ask before taking an action that
changes what the user sees or hears if the request is ambiguous.
