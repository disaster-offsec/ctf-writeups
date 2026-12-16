#!/usr/bin/env python3
"""PoC: декод UUIDv8 задачи «Пропажа» (HackerLab).

UUIDv8 (RFC 9562) не несёт фиксированной структуры — платформа сама решает,
что кладёт в custom-поля. HackerLab кладёт в custom_a (48 бит) метку времени
создания задачи: старшие 32 бита — unix-секунды, младшие 16 — миллисекунды.

    custom_a = 0x6ad607e3_1e30
    ts32     = 1792411619   -> 2026-10-19 12:06:59 UTC (15:06:59 МСК)
    lo16     = 7728         -> + 7.728 с
    итог     = 2026-10-19 12:07:06.728 UTC

Этот же месяц (2026-10) даёт суффикс `_202610` идентификатора item'а в
Internet Archive: 6ad-607e-3-1e-30-83eb-8f-3e-12611f-43866d_202610
(те же 32 hex-символа, дефисы перегруппированы: 3-4-1-2-2-4-2-2-6-6).
"""
import datetime
import sys

def decode(u: str) -> dict:
    fields = u.strip().lower().split("-")
    if len(fields) != 5:
        raise SystemExit("ожидается UUID 8-4-4-4-12")
    hexs = "".join(fields)
    if len(hexs) != 32 or len(set(hexs) - set("0123456789abcdef")) > 0:
        raise SystemExit("это не 32 hex-символа")

    custom_a = int(fields[0] + fields[1], 16)                 # 48 бит payload платформы
    ver = int(fields[2][0], 16)                               # версия nibble
    custom_b = int(fields[2][1:], 16)                         # 12 бит
    clock = int(fields[3], 16)                                # 16 бит
    variant = clock >> 14                                     # 2 старших бита
    custom_c = ((clock & 0x3FFF) << 48) | int(fields[4], 16)  # 62 бита

    out = {
        "version": ver,
        "variant": f"{variant:02b}",
        "custom_a": f"0x{custom_a:012x}",
        "custom_b": f"0x{custom_b:03x} ({custom_b})",
        "custom_c": f"0x{custom_c:016x}",
    }

    if ver == 8 and variant == 0b10:
        ts32, lo16 = custom_a >> 16, custom_a & 0xFFFF
        try:
            dt = datetime.datetime.fromtimestamp(
                ts32, datetime.timezone.utc
            ) + datetime.timedelta(milliseconds=lo16)
            out["timestamp_utc"] = dt.isoformat()
            out["timestamp_msk"] = (
                dt.astimezone(datetime.timezone(datetime.timedelta(hours=3))).isoformat()
            )
            out["ia_month_suffix"] = dt.strftime("%Y%m")
        except (OverflowError, OSError, ValueError):
            pass
    return out

if __name__ == "__main__":
    uuid = sys.argv[1] if len(sys.argv) > 1 else "6ad607e3-1e30-83eb-8f3e-12611f43866d"
    for k, v in decode(uuid).items():
        print(f"{k:16} = {v}")
