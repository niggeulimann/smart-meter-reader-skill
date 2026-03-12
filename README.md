# Smart Meter Reader — Claude Code Skill

A Claude Code skill that generates a complete, working electricity meter reader project for Raspberry Pi. Just describe your setup, and the skill creates all files needed to go from "IR read head plugged in" to "live energy dashboard".

## What it does

The skill asks about your meter (model, protocol, what you want to measure), then generates a ready-to-deploy project:

- **reader.py** — Serial communication with your meter (D0 or SML protocol)
- **config.py** — All settings in one place, customized to your OBIS codes
- **api.py** — FastAPI REST API with live data, history, and statistics
- **database.py** — SQLite storage, no cloud service needed
- **index.html** — Web dashboard with real-time power, charts, and daily stats
- **install.sh** — One-command setup on the Pi (venv, pip, systemd)

## Why a skill instead of a template?

This skill embeds hard-won knowledge from real debugging sessions. It knows about:

- The D0 ACK handshake that trips up everyone (without it, every other reading fails)
- OBIS tariff suffixes that naive parsers skip (leaving you with zero data)
- The timezone bug where `toISOString()` returns UTC but SQLite stores local time
- Why `READ_INTERVAL` must be >80s at 300 baud (the math is non-obvious)
- Frontend pitfalls like Chart.js datasets misaligning on shared x-axes

Instead of discovering these one by one, the skill generates correct code from the start and explains the pitfalls proactively.

## Supported hardware

| Component | Tested models |
|-----------|---------------|
| **Meters** | Elster AS1440 (D0), Landis+Gyr E350/E360 (SML), EMH eHZ (SML), and others |
| **IR Read Heads** | Hichi HB0015, Volkszähler IR-Kopf, WEIDMANN Metering |
| **Raspberry Pi** | Pi 4, Pi 3B+, Pi Zero 2W (any model with USB port) |

## Installation

### From GitHub (recommended)

In Claude Code:

```
/plugin marketplace add niggeulimann/smart-meter-reader-skill
/plugin install smart-meter-reader@smart-meter-reader-skill
```

### From local clone

```bash
git clone https://github.com/niggeulimann/smart-meter-reader-skill.git
```

In Claude Code:

```
/plugin marketplace add /path/to/smart-meter-reader-skill
/plugin install smart-meter-reader@smart-meter-reader-skill
```

## Usage

Just describe what you want:

> "Ich hab einen Elster AS1440 mit PV-Anlage und einen Hichi IR-Lesekopf am Raspberry Pi 4. Ich möchte Verbrauch und Einspeisung lokal aufzeichnen."

Or in English:

> "I want to read my smart meter with a Raspberry Pi and an IR read head. I have a Landis+Gyr E350 and only need consumption data."

The skill will ask clarifying questions if needed, then generate the complete project.

## API endpoints (generated project)

| Endpoint | Description |
|----------|-------------|
| `GET /api/current` | Current meter values (live or DB fallback) |
| `GET /api/history?obis=2.7.0&from=...&to=...` | Time series data |
| `GET /api/stats?obis=2.8.0&period=day` | Statistics (day, week, month, yesterday, 7days) |
| `GET /api/health` | Service status |

## Deploy to Pi

After the skill generates your project:

```bash
# Copy to Pi
scp -r smart-meter-reader/ pi@<hostname>:~/stromzaehler/

# Run setup
ssh pi@<hostname> "cd ~/stromzaehler && chmod +x install.sh && ./install.sh"

# Open dashboard
open http://<hostname>:8080
```

## License

MIT — see [LICENSE](LICENSE)

## Background

This skill grew out of a real project — the full story (in German) of how an AI nearly lost its mind debugging a 1990s meter protocol:

→ [Wie mich ein Stromzähler demütig machte](https://mokkavadder.de/lab/stromzaehler.html)

The source code of the original project: [niggeulimann/stromzaehler](https://github.com/niggeulimann/stromzaehler)

## Credits

Built by [@niggeulimann](https://github.com/niggeulimann) with Claude. The pitfall database is based on real debugging sessions with an Elster AS1440 meter and Hichi HB0015 IR read head.
