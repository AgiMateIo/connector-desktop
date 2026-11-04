# Changelog

## [Unreleased]

## [0.3.2] - 2026-11-04

### Added
- The desktop connector declares its app identity (`code`, `title`, `version`)
  and sends its agent skill body on every link, so the backend exposes its
  tools through the `app-desktop` skill

### Fixed
- A successful Link in Settings now saves the credentials it used and connects
  the shared Centrifugo client. Previously it made one HTTP link with a
  short-lived client and closed it, so backend tool calls had no receiver
  until the next Save or restart
- The General settings tab scrolls instead of squeezing its form rows on top
  of one another when the window is made narrow
- Saved JSON configs now end with a newline, so saving a plugin or the app
  config no longer leaves a one-character diff against the tracked file
- Plugin enable switches now apply immediately: the manager reloads the saved
  config, initializes a plugin that was disabled at startup, starts or stops
  triggers, and re-declares the catalog. Previously only the JSON file
  changed, so the switch appeared to do nothing until a restart

### Changed
- Settings tabs: the Device tab is now Info, and the backend connection switch
  moved from the MCP Server tab to the top of General's Server Connection
  group. While it is off, the connection fields and Link button are disabled
- The MCP server switch leads its group too, and its port and endpoint are
  disabled while it is off
- Enable controls in Settings are now ON/OFF switches instead of checkboxes:
  backend, MCP server, and the plugin cards. The switch states its state in
  the track, so "on" is not just a tick mark; the plugin card switch no longer
  repeats "Enabled" beside it
- Spacing pass across Settings and the Visual Buttons window: tab content
  aligns with the header, cards use one 12 px rhythm, group padding is the
  only card inset, and form rows breathe at 8 px. The Settings window opens
  tall enough for General to fit without a scrollbar
- Plugin cards put Configure and the config summary on the left, with the
  enable switch at the right edge
- The plugin card's JSON editor now owns only the plugin-specific settings:
  `enabled` is controlled by the switch, and the editor's JSON is validated
  with the plugin's own validator before `enabled` is added

## [0.3.1] - 2026-10-29

### Fixed
- A 403 from the Centrifugo token endpoint now re-links the device instead of
  retrying a link the server no longer has
- Trigger sends retry across the backend's per-minute rate-limit window
  instead of giving up after a few seconds
- Running from source on macOS no longer shows a Dock icon or a Cmd-Tab entry

## [0.3.0] - 2026-08-28

### Added
- AgiMate visual identity v1 throughout the interface: the connector mark, the
  warm-neutral palette with its teal accent, and one stylesheet built from the
  identity's tokens (`ui/branding.py`)
- Tray icon says the connection state by form — an empty port against an
  occupied one — and is a template icon in the macOS menu bar
- App icons for all three platforms, generated from the brand tile by
  `python build.py icons` rather than drawn by hand
- Binary tool results are uploaded as files and returned as an `agf_` id
  instead of base64 in the output

### Changed
- The app reports its real version to the backend; it had been hardcoded to
  `1.0.0` since the first release
- The Device tab scrolls, so a long system-information list no longer squeezes
  its rows until the text clips

### Fixed
- Duplicate tool calls: Centrifugo delivers at least once, and a call
  re-delivered on reconnect used to run twice
- The `X-App-Auth-Key` header no longer reaches the logs — `repr()` of an
  aiohttp error embedded the whole request, header included
- Duplicate Centrifugo clients, and modal dialogs that blocked the event loop
- Stale README links and the stated license (Apache-2.0, not MIT)

## [0.2.0] - 2026-07-16

### Added
- New tool plugins: Screenshot (fullscreen / window / region), System Info,
  Window List
- Local MCP server exposing desktop tools via Streamable HTTP
  (`get_pending_triggers` for trigger polling)

### Changed
- Tool/trigger declarations aligned with the app-connector spec: bare
  snake_case names (`tts_speak`, `file_created`) and MCP-style descriptors
  (`title`, `description`, `inputSchema`/`paramsSchema`, `outputSchema`,
  `annotations`)
- "Actions" renamed to "tools" throughout; API endpoints restructured to match
  the backend contract (`/app/registration/link`, `/app/tools/result`,
  `/app/trigger/new`)
- Tool results are correlated by the server-issued tool call id
- Project migrated to uv (`pyproject.toml` + `uv.lock`)

## [0.1.1] - 2026-02-12

### Fixed
- Centrifugo WebSocket connection: use correct host (`centrifugo.{domain}`) and always use `wss://` for production domains
- Support server-provided `wsUrl` from token endpoint

## [0.1.0] - 2026-02-10

### Added
- Cross-platform system tray agent with plugin architecture
- Plugin system: triggers (File Watcher, Visual Buttons) and actions (Notifications, TTS)
- Centrifugo WebSocket connection for real-time server actions
- HTTP trigger sending with retry and exponential backoff
- Device linking and registration
- Settings UI (General, Plugins, Device tabs)
- DI container and EventBus architecture
- macOS DMG and Linux AppImage builds
- Apache 2.0 license
