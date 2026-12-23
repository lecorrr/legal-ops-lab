"""One list of people decides who has which account: python3 -m staff --help"""

import sys

# The Python of the system runs this, and nothing has checked its version before.
if sys.version_info < (3, 12):  # noqa: UP036
    sys.exit(f"The staff list needs Python 3.12 or newer, and python3 here is {sys.version}")
