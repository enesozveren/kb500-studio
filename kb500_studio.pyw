"""KB500 Studio başlatıcısı (konsol penceresi açmadan çalışır)."""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from kb500.__main__ import main  # noqa: E402

main()
