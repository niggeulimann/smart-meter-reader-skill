# Known Pitfalls & Fixes

All of these were encountered during real deployments. Mention them proactively
when generating files — don't wait for the user to hit them.

---

## Protocol

| Symptom | Cause | Fix |
|---------|-------|-----|
| Binary garbage at start of data | Assumed SML, meter actually speaks D0 | Test: D0 response starts with `/`, SML with `1B1B1B1B` (hex) |
| No response to `/?!\r\n` | Wrong baud rate or port | D0 = 300 baud 7E1; try `/dev/ttyUSB1`; check `dmesg \| tail` |
| Every other reading is ~28 bytes | Missing ACK after identification | Send `\x06000\r\n` after reading identification line |
| Reading takes forever / times out | READ_INTERVAL too short | At 300 baud, ~2300 bytes takes ~77s; set READ_INTERVAL = 120 |

## OBIS parsing

| Symptom | Cause | Fix |
|---------|-------|-----|
| No OBIS values despite data | Parser skips all codes with `*` | Strip tariff suffix (`*83` etc.), use base code for lookup |
| `1.8.0` never appears | Meter sends only tariff-suffixed variants | Accept tariff-suffixed as fallback when plain is absent |
| Some codes always 0.0 | Genuinely zero (e.g. `2.7.0` at night) | Not a bug — solar export is 0 when panels produce nothing |
| Codes like `1D`, `7D`, `30D` in DB | Old SML-era garbage data | Wipe DB: `rm meter.db`; filter API to `config.OBIS_CODES` only |

## Frontend / Chart

| Symptom | Cause | Fix |
|---------|-------|-----|
| Chart missing last hour of data | `toISOString()` returns UTC+Z, DB stores local time | Use `localISO()` helper — strips Z, adjusts for timezone offset |
| "undefined" labels in UI | DB path returns no `description` field | Use `enrich_value()` in api.py; frontend fallback: `v.description \|\| v.obis_code` |
| Chart grows infinitely tall | No fixed height on canvas container | `.chart-wrap { position: relative; height: 180px }` + `maintainAspectRatio: false` |
| Two datasets misaligned on x-axis | Datasets share x-axis by index | Use `{x: new Date(ts).getTime(), y: value}` format + `type: 'linear'` scale |
| Stats don't update on period change | `loadStats()` not called on button click | Call `loadStats()` in period button handler, not only in refresh loop |
| "7 Tage" stats show wrong sum | `period=week` = calendar week (Mon–now), not rolling 7 days | Add `period=7days` to backend: `start = now - timedelta(days=7)` |
| Tooltip doesn't close | Chart.js tooltip stays after click elsewhere | `document.addEventListener('click')` → `chart.tooltip.setActiveElements([], ...)` |

## System / Hardware

| Symptom | Cause | Fix |
|---------|-------|-----|
| `Permission denied` on `/dev/ttyUSB0` | User not in `dialout` group | `sudo usermod -a -G dialout pi` + reboot |
| Pi intermittently unreachable | Two WiFi interfaces fighting (both connected) | Disable autoconnect on secondary: `nmcli connection modify <name> connection.autoconnect no` |
| WiFi dropout in basement | Weak signal on Pi's built-in antenna | Add USB WiFi adapter with external antenna (e.g. TP-Link TL-WN722N) |
| `on_event` DeprecationWarning | FastAPI deprecated `@app.on_event` | Use `@asynccontextmanager` lifespan instead |
| Service crashes on serial exception | Unhandled exception kills thread | Wrap `read_meter()` in try/except, log error, sleep and retry |

## Database

| Symptom | Cause | Fix |
|---------|-------|-----|
| Stats show `consumption / 1000` is wrong | Meter returns kWh directly, not Wh | Use `consumption` as-is — no division needed |
| Old codes still showing after protocol change | Stale data in SQLite | `rm ~/stromzaehler/data/meter.db` and restart service |
| `get_stats` wrong for "yesterday" | Backend only had day/week/month, mapped yesterday→day | Add `period=yesterday`: start = yesterday 00:00, end = today 00:00 |
