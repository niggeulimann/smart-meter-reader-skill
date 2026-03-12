---
name: smart-meter-reader
description: >
  Generates a complete, working smart electricity meter reader project for Raspberry Pi.
  Creates all files needed to read meter data via IR read head, store in SQLite, and
  visualize in a local web dashboard. Use this skill whenever a user wants to read out
  a smart meter / Stromzähler, track energy consumption or solar feed-in, set up an
  IR read head on a Pi, build a home energy monitor, or asks about D0/IEC 62056-21 or
  SML meter protocols. Also trigger when the user mentions Elster, Landis+Gyr, EMH,
  OBIS codes, Volkszähler alternatives, or local energy logging without cloud services.
---

# Smart Meter Reader

This skill generates a complete, self-contained electricity meter reader project.
The output is a folder of ready-to-deploy Python files, a web dashboard, and setup scripts —
everything the user needs to go from "IR read head plugged in" to "live energy dashboard".

The skill embeds hard-won knowledge from real debugging sessions: protocol pitfalls,
OBIS code quirks, timing issues, and frontend gotchas that would otherwise cost days.

---

## Step 1: Discover the user's setup

Ask these questions before generating anything. Most can be inferred from context — only ask
what you don't already know.

**Essential:**
- Which meter do they have? (model name or manufacturer — determines protocol)
- What do they want to measure? (consumption only / consumption + solar feed-in / everything)
- What hardware are they using? (Pi model, IR read head model)

**Nice to know (use sensible defaults if unspecified):**
- Serial port: default `/dev/ttyUSB0`
- Web dashboard port: default `8080`
- Any specific OBIS codes they care about?

**Protocol determination** — read `references/hardware.md` for a full list, but the most common:
- Elster AS1440, Hager EHZ, older German meters → **D0 / IEC 62056-21**
- Landis+Gyr E350/E360, EMH eHZ, newer German meters → **SML**
- Unsure → generate a protocol detection script first (see Step 3)

---

## Step 2: Explain what will be generated

Before writing any files, tell the user what they'll get:

```
smart-meter-reader/
├── reader.py          # Reads meter via serial, parses OBIS values
├── config.py          # All settings in one place
├── api.py             # FastAPI REST API + starts reader as background thread
├── database.py        # SQLite storage
├── static/
│   └── index.html     # Web dashboard (vanilla JS + Chart.js)
├── install.sh         # One-time setup: venv, pip, systemd service
└── stromzaehler.service
```

API endpoints: `/api/current`, `/api/history`, `/api/stats`, `/api/health`
Dashboard: `http://<hostname>:8080` — shows live power, daily chart, period stats

---

## Step 3: Generate the files

Read the appropriate template and reference files, then generate customized versions:

**For D0 meters** → read `references/d0-protocol.md` for protocol details and pitfalls,
then use the templates in `assets/templates/` as your base.

**For SML meters** → read `references/sml-protocol.md` (different reader logic,
but api.py / database.py / index.html are the same).

**If protocol is unknown** → generate a `detect_protocol.py` debug script first.
Read `references/d0-protocol.md` → section "Manual detection script".

### Customization per user's answers:

**OBIS codes** — the config.py OBIS_CODES dict should only include codes relevant to their setup:
- Consumption only: `1.8.0`, `1.7.0`
- With solar: add `2.8.0`, `2.7.0`
- Read `references/d0-protocol.md` → "OBIS codes" section for the full reference

**Serial port** — substitute into config.py. Common values: `/dev/ttyUSB0`, `/dev/ttyUSB1`, `/dev/ttyAMA0`

**Hostname** — substitute into install.sh and dashboard title

---

## Step 4: Critical pitfalls to explain proactively

These are the mistakes that trip up almost everyone. Mention them when generating files,
not after the user runs into them. Full details in `references/pitfalls.md`.

1. **D0 only: Send ACK after identification line** — without `\x06000\r\n`, the meter
   answers only every other request. The user will see alternating full/empty readings.

2. **OBIS tariff suffixes** — meters send codes like `1.8.0*83` (tariff-suffixed) alongside
   plain `1.8.0`. Naive parsers skip everything with `*`, leaving no data. Strip the suffix,
   prefer plain codes.

3. **Read interval must be > 80s for D0** — at 300 baud, a full D0 readout takes ~77 seconds.
   Set `READ_INTERVAL = 120` minimum.

4. **Timezone bug in frontend** — `new Date().toISOString()` returns UTC with `Z` suffix,
   but SQLite stores local time without `Z`. String comparison breaks. Use the `localISO()`
   helper already in the index.html template.

5. **`dialout` group** — the Pi user needs `sudo usermod -a -G dialout pi` + reboot to
   access `/dev/ttyUSB0`.

---

## Step 5: Deploy instructions

Always include these at the end:

```bash
# 1. Copy files to Pi
scp -r smart-meter-reader/ pi@<hostname>:~/stromzaehler/

# 2. Run setup (once)
ssh pi@<hostname> "cd ~/stromzaehler && chmod +x install.sh && ./install.sh"

# 3. Check it's running
ssh pi@<hostname> "sudo systemctl status stromzaehler"

# 4. Open dashboard
open http://<hostname>:8080
```

If the user has trouble, point them to the debug script in `references/d0-protocol.md`
and the common error → cause → fix table in `references/pitfalls.md`.

---

## Reference files

- `references/d0-protocol.md` — D0/IEC 62056-21 protocol deep dive, OBIS codes, debug script
- `references/pitfalls.md` — Symptom → cause → fix table for the most common problems
- `references/hardware.md` — Meter models, IR read heads, Pi recommendations
- `assets/templates/` — Working code templates to base generated files on
