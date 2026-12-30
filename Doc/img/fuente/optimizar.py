"""python optimizar.py <imagen.png>: baja el PNG a una paleta de 256 colores, sin tramado. Necesita Pillow."""
import os
import sys

from PIL import Image, ImageChops

ruta = sys.argv[1]
antes = os.path.getsize(ruta)
original = Image.open(ruta).convert("RGB")
chica = original.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
diferencia = max(maximo for _, maximo in ImageChops.difference(original, chica.convert("RGB")).getextrema())
chica.save(ruta, optimize=True)
print(f"{ruta}: {antes // 1024} KB -> {os.path.getsize(ruta) // 1024} KB, diferencia máxima por canal {diferencia} de 255")
