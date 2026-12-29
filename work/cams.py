"""Road camera photos on their own, so they can finish (or fail) apart from the rest: cams.json + cam/*.jpg."""
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import fetch_all
fetch_all.cams()
