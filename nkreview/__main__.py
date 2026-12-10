import sys

try:
    from .qt.splash import show
    splash = show()                       # before the slow imports below: something on screen at once
except Exception:                         # a start picture must never stop the start
    splash = None

from .qt.app import main  # noqa: E402

sys.exit(main(splash))
