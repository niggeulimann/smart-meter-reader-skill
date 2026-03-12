# D0 / IEC 62056-21 Protocol Reference

## Serial parameters

```
Baud rate:  300
Data bits:  7
Parity:     Even (E)
Stop bits:  1
→ "7E1" in shorthand
```

## Handshake sequence (critical — don't skip any step)

```
Host → Meter:  /?!\r\n                    (wakeup / identification request)
Meter → Host:  /ELS5\@V9.36 \r\n         (identification line, starts with /)
Host → Meter:  \x06000\r\n               (ACK: 0=300baud, 0=readout, 0=reserved)
Meter → Host:  [data block ~2300 bytes]  (ends with !\r\n\x03 + BCC checksum)
```

**Why the ACK matters:** Without it, the meter responds only to every other wakeup.
You'll see alternating full readings (~2300 bytes) and near-empty responses (~28 bytes).
Always read the identification line with `readline()` before sending the ACK.

## Timing

- Full data block at 300 baud: ~77 seconds
- Recommended `READ_INTERVAL`: 120 seconds minimum
- Sleep 0.2s between identification line and ACK

## Data format

Data is ASCII text. Each OBIS value looks like:
```
1-1:1.8.0(001234.567*kWh)
1-1:2.8.0*83(001060.700*kWh)   ← tariff-suffixed variant
1-1:2.7.0(001.289*kW)
```

Format: `[channel-]medium:obis_value[*tariff](value[*unit])`

## OBIS codes reference

| Code    | Description              | Unit | Notes |
|---------|--------------------------|------|-------|
| `1.8.0` | Total import (grid→house)| kWh  | Cumulative counter |
| `1.8.1` | Import tariff 1          | kWh  | Cumulative counter |
| `1.8.2` | Import tariff 2          | kWh  | Usually 0 if single-tariff |
| `1.7.0` | Current import power     | kW   | Instantaneous |
| `2.8.0` | Total export (house→grid)| kWh  | Cumulative counter, solar feed-in |
| `2.8.1` | Export tariff 1          | kWh  | Cumulative counter |
| `2.8.2` | Export tariff 2          | kWh  | Usually 0 |
| `2.7.0` | Current export power     | kW   | Instantaneous, solar feed-in |
| `16.7.0`| Net power (signed)       | kW   | Positive = import, negative = export |

**Tariff suffixes:** `*83`, `*82`, `*85` etc. are historical billing period values.
Plain codes (no suffix) = current totals. Always prefer plain over tariff-suffixed.

## OBIS regex pattern

```python
import re
OBIS_PATTERN = re.compile(
    r'([\d\-]+:[\w\.]+(?:\*\w+)?)\(([^*\)]+)(?:\*([^\)]*))?\)'
)
```

Groups: `(1)` = full code with optional tariff suffix, `(2)` = value, `(3)` = unit

## Parsing logic (tariff-suffix handling)

```python
def parse_d0(data: str) -> dict:
    values_plain = {}
    values_tariff = {}
    for match in OBIS_PATTERN.finditer(data):
        obis_full = match.group(1)
        raw_value = match.group(2)
        unit = match.group(3) or ""
        short = obis_full.split(':')[-1] if ':' in obis_full else obis_full
        has_tariff = '*' in short
        base_code = short.split('*')[0]
        if base_code not in config.OBIS_CODES:
            continue
        try:
            value = float(raw_value)
        except ValueError:
            continue
        if not has_tariff:
            values_plain[base_code] = (value, unit)
        elif base_code not in values_tariff:
            values_tariff[base_code] = (value, unit)
    # Plain codes win over tariff-suffixed (plain = current total)
    return {**values_tariff, **values_plain}
```

## Manual detection / debug script

Run this on the Pi to see raw meter output and all OBIS codes:

```bash
sudo systemctl stop stromzaehler  # stop service first

python3 - << 'EOF'
import serial, time, re

ser = serial.Serial('/dev/ttyUSB0', baudrate=300,
                    bytesize=7, parity='E', stopbits=1, timeout=5)
ser.reset_input_buffer()
ser.write(b'/?!\r\n')
ident = ser.readline()
print(f"Identification: {ident!r}")

if b'/' not in ident:
    print("ERROR: No identification received. Wrong protocol or port?")
    ser.close()
    exit(1)

time.sleep(0.2)
ser.write(b'\x06000\r\n')  # ACK

data = b''
for i in range(60):
    chunk = ser.read(500)
    if not chunk: break
    data += chunk
    if b'!\r\n' in chunk: break
ser.close()

print(f"\nReceived {len(data)} bytes")
if len(data) < 100:
    print("WARNING: Very short response — ACK may have been ignored")

text = data.decode('ascii', errors='replace')
pattern = re.compile(r'([\d\-]+:[\w\.]+(?:\*\w+)?)\(([^*\)]+)(?:\*([^\)]*))?\)')
print(f"\n=== All OBIS codes ===")
for m in pattern.finditer(text):
    full, val, unit = m.group(1), m.group(2), m.group(3) or ''
    base = full.split(':')[-1].split('*')[0]
    suffix = '*' + full.split('*')[1] if '*' in full else '(plain)'
    print(f"  {base:12s} {suffix:10s} = {val} {unit}")
EOF
```

## Protocol detection

If the meter model is unknown, test both:
- Send `/?!\r\n` and read response: if it starts with `/` → D0
- If response starts with `1B 1B 1B 1B` (hex) → SML
- If no response on `/dev/ttyUSB0` → try `/dev/ttyUSB1` or check `dmesg | tail`
