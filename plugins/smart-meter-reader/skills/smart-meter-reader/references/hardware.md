# Hardware Guide

## IR Read Heads (USB)

| Model | Protocol | Notes |
|-------|----------|-------|
| Hichi HB0015 | D0 + SML | Widely used, reliable, ~15€ on AliExpress |
| Volkszähler IR-Lesekopf | D0 + SML | Open hardware, well-documented |
| WEIDMANN Metering | D0 + SML | Good quality, ~25€ |
| Bitshake SmartMeter | D0 + SML | Plug-and-play, auto-detects baud |

All listed heads appear as `/dev/ttyUSB0` on Linux. Check `lsusb` and `dmesg | tail` if not found.

## Meter models → Protocol

| Manufacturer / Model | Protocol | Baud | Notes |
|----------------------|----------|------|-------|
| Elster AS1440 | D0 | 300 | Zweirichtungszähler, solar-capable |
| Elster AS3000 | D0 | 300 | |
| Hager EHZ363 | D0 | 300 | |
| Hager EHZ461 | D0 | 300 | |
| Landis+Gyr E350 | SML | 9600 | Very common in Germany |
| Landis+Gyr E360 | SML | 9600 | Newer model |
| EMH eHZ | SML | 9600 | |
| Itron ACE3000 | D0 | 300 | |
| unknown / unsure | — | — | Run detection script first |

**PIN-protected meters:** Some smart meters (especially newer ones) require a PIN from the
grid operator to unlock extended data. Without PIN, only basic consumption data is available.
Contact your Netzbetreiber (grid operator) to request the PIN.

## Raspberry Pi recommendations

| Model | RAM | Verdict |
|-------|-----|---------|
| Pi 4 (2GB+) | 2–8GB | Best choice — comfortable headroom |
| Pi 3B+ | 1GB | Works well |
| Pi Zero 2W | 512MB | Minimal but sufficient — great for low power |
| Pi Zero W | 512MB | Marginal — slow pip installs, ARMv6 issues |
| Pi 1 | 256–512MB | Works but sluggish; ARMv6 means slow package installs |

## WiFi in basements / meter cabinets

Internal Pi WiFi often has poor signal through concrete. Options:
- **USB WiFi adapter with antenna** — TP-Link TL-WN722N (~10€) is reliable and well-supported
- **Powerline adapter** — if ethernet is not feasible
- **Long ethernet cable** — simplest and most reliable

If using two WiFi interfaces, disable autoconnect on the weaker one:
```bash
sudo nmcli connection modify <connection-name> connection.autoconnect no
```

## Power

The Pi needs continuous power. Options ranked by reliability:
1. Direct mains power (best) — install a socket near the meter cabinet if possible
2. USB power from a nearby device (NAS, router, etc.)
3. USB power bank with "always on" / low-current mode
4. Pi UPS hat (e.g. Geekworm X728) with LiPo — cleanest battery solution, ~35€

Normal Powerbanks often cut power when current draw is too low — test before relying on them.

## Estimated Pi power consumption

| Model | Idle | Under load |
|-------|------|------------|
| Pi 4 | 3–4W | 6–8W |
| Pi 3B+ | 2–3W | 4–5W |
| Pi Zero 2W | 0.4–0.9W | 1.5W |
