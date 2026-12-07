"""ASTRAL AGE — entry program.

Copies the sheet of stills from this entry's own video (keyframes.jpg,
made from video.mp4 with the competition's ffmpeg commands) to
/output/entry.png and prints that path.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "keyframes.jpg")
OUT = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
shutil.copyfile(SRC, OUT)
print(OUT)
