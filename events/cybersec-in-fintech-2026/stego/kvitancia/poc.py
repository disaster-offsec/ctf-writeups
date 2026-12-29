#!/usr/bin/env python3
# CTF 365 / "Квитанция" -- финальный PoC.
#
# Секрет не лежит ни в одном файле: в контрольной шумовой полосе квитанции
# позиции букв флага инвертированы на одном экземпляре относительно другого.
# Каждая копия в отдельности -- ровный ч/б шум, попиксельная разница рисует текст.
#
# usage: python3 poc.py [bank_copy.png] [clearing_copy.png]
# deps:  python3 -m pip install pillow numpy

import sys
import numpy as np
from PIL import Image

args = sys.argv[1:]
bank_path, clr_path = args if len(args) == 2 else ("bank_copy.png", "clearing_copy.png")

a = np.array(Image.open(bank_path).convert("RGB")).astype(np.int16)
b = np.array(Image.open(clr_path).convert("RGB")).astype(np.int16)
if a.shape != b.shape:
    sys.exit("размеры не совпадают -- это не пара экземпляров")

diff = np.abs(a - b).sum(axis=2) > 0        # пиксель отличается хотя бы в одном канале
print(f"[*] AE (differing pixels): {diff.sum()} из {a.shape[0] * a.shape[1]}")

ys, xs = np.nonzero(diff)
print(f"[*] bbox: x {xs.min()}..{xs.max()}, y {ys.min()}..{ys.max()}")

dv = np.abs(a - b).sum(axis=2)
compl = ((dv == 765) & diff).sum() / diff.sum() * 100   # 765 = 3 * 255, полная инверсия
print(f"[*] точных инверсий 0<->255 среди различий: {compl:.1f}% (это шум-переносчик),")
print(f"[*] остальные -- легальные различия ярлыков получателей, max-дельта канала {np.abs(a-b)[diff].max()}")

# карта разницы целиком: чёрное = различие
Image.fromarray(np.where(diff, 0, 255).astype(np.uint8)).save("fig2_diffmap.png")

# строка с флагом: буквы дают сотни различий на строку, легальные различия
# вроде ярлыков получателей -- десятки. Порог = половина от самой плотной строки.
rows = np.nonzero(diff.sum(axis=1) > diff.sum(axis=1).max() // 2)[0]
y0, y1 = rows.min() - 4, rows.max() + 4
cols = np.nonzero(diff[y0:y1, :].sum(axis=0) > 10)[0]
x0, x1 = cols.min() - 4, cols.max() + 4
Image.fromarray(np.where(diff[y0:y1, x0:x1], 0, 255).astype(np.uint8)).save("fig3_flag.png")

print("[+] fig2_diffmap.png -- вся карта разницы")
print("[+] fig3_flag.png   -- строка с флагом, читается глазами")
