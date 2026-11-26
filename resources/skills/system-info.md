# System information

Read facts about this computer instead of asking the user or guessing.

- `sysinfo_snapshot` — OS, CPU, memory, disks, network and uptime in one
  call. Pass `sections` to narrow it (`os`, `cpu`, `memory`, `disks`,
  `network`, `uptime`, `screens`); omit it to get everything.
- `sysinfo_screens` — displays: resolution, DPI, refresh rate, device pixel
  ratio, geometry and name. Use it before choosing a `screen_index` or screen
  coordinates for a screenshot.
- `apps_list` — running applications that have visible windows. Pair it with
  `windows_list` when the user asks what is open.

Answer with the numbers the tools return rather than estimates, and quote the
unit the tool reports. If a section is missing or a collector failed, say so
instead of filling the gap.
