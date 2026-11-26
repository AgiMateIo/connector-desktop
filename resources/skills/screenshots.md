# Screenshots

Capture what is on the user's screen. Every capture returns an uploaded file
reference — `{"file": {"id", "mime", "size"}}` — not inline image data; hand
the reference on when the user asks for the picture.

- `screenshot_fullscreen` — one monitor. `screen_index` selects it (0 is the
  main screen); call `sysinfo_screens` when you need to know which is which.
- `screenshot_window` — a single window by native `window_id`, which comes
  from `windows_list`. Omit `window_id` to capture the currently active
  window.
- `screenshot_region` — a rectangle given `x`, `y`, `width` and `height` in
  screen coordinates; `screen_index` picks the monitor the coordinates are on.

All three accept `format` (`png` by default, or `jpeg`), `quality` for jpeg,
and `save_path` to also write the file to disk. Prefer png unless the user
wants a smaller file or named jpeg.

Choose the tool from what the user named: a window ("the browser") starts with
`windows_list`, part of the screen with `screenshot_region`, the whole screen
with `screenshot_fullscreen`. Confirm first if the capture may show private
or sensitive content the request did not cover.
