#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
CTF365 — «Агент мониторинга GoodBank»: финальный PoC.

Проходит всю цепочку райтапа из исходного архива:
  1) распаковка zip паролем из условия
  2) поиск 0x1000-байтного шеллкода в .data (сигнатура mov rax,rsp…)
  3) TEA-дешифровка 448 блоков ключом из HKCU\...\UpdateKey (дефолт реестра)
  4) RC4-слой ключом "GoodBank_RC4_Key" -> stage2
  5) поиск 37-байтного блоба на стеке stage2 и RC4 ключом = имя целевого
     процесса ("ibank2.exe" — триггер MD5 b93157ce490f0e3ee0b3bf94e33f3ff9)

Только стандартная библиотека. Использование:
    python3 solve.py /путь/до/GoodBank_Monitor.zip
"""
import struct
import sys
import zipfile

ZIP_PASSWORD = b"top_secret_and_not_infected"          # из условия
# Дефолт HKCU\Software\GoodBank\UpdateKey (REG_BINARY 16 байт);
# вся «персональная» математика main() сворачивается в эти константы:
TEA_KEY = [0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00]
RC4_STAGE2_KEY = b"GoodBank_RC4_Key"                   # XOR-0x5A строка @0x140019C00
# Дельта TEA и её производные:
DELTA, MASK = 0x9E3779B9, 0xFFFFFFFF
# Сигнатура начала шеллкода (mov rax,rsp; push rbx; sub rsp,0x30; lea r8,[rip-0xf]):
SHELLCODE_SIG = bytes.fromhex("488bc4534883ec304c8d05f1ffffffc740e8")
# Первые 8 байт финального блоба (5 x movabs rax, imm64) в stage2:
BLOB_SIG = bytes.fromhex("4a1614683bafc506")
TARGET_PROC = "ibank2.exe"                             # MD5 цели из условия задания


def rc4(key: bytes, data: bytes) -> bytes:
    """Стандартный RC4 — тот же, что в stage2 (S-бокс, KSA, PRGA)."""
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) & 0xFF
        s[i], s[j] = s[j], s[i]
    out, i, j = bytearray(), 0, 0
    for b in data:
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
        out.append(b ^ s[(s[i] + s[j]) & 0xFF])
    return bytes(out)


def tea_decrypt_block(v0: int, v1: int, key: list) -> tuple:
    """TEA-decrypt, 32 раунда — как в функции @+0x68 шеллкода."""
    s = (DELTA * 32) & MASK                                  # 0xC6EF3720
    for _ in range(32):
        v1 = (v1 - ((((v0 << 4) & MASK) ^ (v0 >> 5)) + v0 ^ ((s + key[(s >> 11) & 3]) & MASK))) & MASK
        s = (s - DELTA) & MASK
        v0 = (v0 - ((((v1 << 4) & MASK) ^ (v1 >> 5)) + v1 ^ ((s + key[s & 3]) & MASK))) & MASK
    return v0, v1


def main() -> None:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} GoodBank_Monitor.zip")
        sys.exit(1)

    # 1. распаковка защищённого архива
    with zipfile.ZipFile(sys.argv[1]) as zf:
        name = zf.namelist()[0]
        exe = zf.read(name, pwd=ZIP_PASSWORD)
    print(f"[+] архив распакован: {name} ({len(exe)} байт)")

    # 2. шеллкод в .data: ищем сигнатуру, берём 0x1000 байт
    off = exe.find(SHELLCODE_SIG)
    assert off != -1, "сигнатура шеллкода не найдена"
    sc = exe[off:off + 0x1000]
    print(f"[+] шеллкод 0x1000 байт найден (file offset {hex(off)}, VA 0x14001DA30)")

    # 3. TEA-слой: 448 блоков по +0x200 ключом из реестра
    payload = b""
    for i in range(0x1C0):
        v0, v1 = struct.unpack_from("<II", sc, 0x200 + i * 8)
        v0, v1 = tea_decrypt_block(v0, v1, TEA_KEY)
        payload += struct.pack("<II", v0, v1)
    print(f"[+] TEA: 448 блоков расшифрованы ключом "
          f"{''.join(f'{k:08x}' for k in TEA_KEY)}")

    # 4. RC4-слой -> stage2
    stage2 = rc4(RC4_STAGE2_KEY, payload[0x200:0x200 + 0xC00])
    assert stage2[:4] == bytes.fromhex("48895c24"), "stage2 не расшифровался"
    print(f"[+] RC4-слой снят ключом {RC4_STAGE2_KEY.decode()} -> stage2 "
          f"({len(stage2)} байт, валидный x64)")

    # 5. финальный блоб 37 байт на стеке stage2; ключ RC4 = имя процесса-цели.
    # Внимание: блоб записан ПЯТЬЮ movabs rax, imm64, между которыми стоят
    # инструкции mov [rsp+0xNN], rax — imm64 в коде НЕ идут подряд, их надо
    # пересобрать в порядке записи на стек.
    blob = b""
    pos = stage2.find(BLOB_SIG)
    assert pos != -1, "блоб флага не найден"
    pos -= 2  # вернуться на префикс 48 b8 (movabs rax, imm64)
    for _ in range(5):
        assert stage2[pos:pos + 2] == b"\x48\xb8", "ожидался movabs rax, imm64"
        blob += stage2[pos + 2:pos + 10]
        pos = stage2.find(b"\x48\xb8", pos + 10)
    blob = blob[:0x25]
    flag = rc4(TARGET_PROC.encode(), blob)
    print(f"[+] блоб пересобран из 5 movabs ({len(blob)} байт), "
          f"RC4-ключ = имя процесса {TARGET_PROC!r}\n")
    print(f"FLAG: {flag.decode()}")


if __name__ == "__main__":
    main()
