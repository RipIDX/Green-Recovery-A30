"""Render the actual C screen code with explicitly synthetic inputs."""
import subprocess
from PIL import Image
subprocess.run(['cc','-DPREVIEW','-O2','-Wall','-Werror','-Iout','init.c','-o','out/preview'],check=True)
sample=b"""SYSTEM
Alpine  3.21.10
CPU  aarch64
Kernel  4.4.241-hypersonic-ONEUI-A305F
Board  Exynos 7904
Online cores  0-7
MemTotal:        3700000 kB
MemAvailable:    3250000 kB
Battery (%)  72
Power  Discharging
DISPLAY AND INPUT
Framebuffer  decon
Virtual size  1080,4680
Pixel depth  32
event0  gpio-keys
event1  melfas
STORAGE
mmcblk0  59636 MiB
mmcblk0p1  example
"""
buf=subprocess.check_output(['out/preview'],input=sample)
image=Image.frombytes("RGB",(1080,2340),buf,"raw","RGBX")
image.resize((540,1170),Image.Resampling.LANCZOS).save('out/preview-sample.png')
