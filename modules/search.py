#!/usr/bin/env python3

import sys

from results import print_results

if len(sys.argv) < 2:
    sys.exit(1)

# A final numeric argument after the query is the page number.
if len(sys.argv) > 2 and sys.argv[-1].isdigit():
    page = int(sys.argv[-1])
    query = " ".join(sys.argv[1:-1])
else:
    page = 1
    query = " ".join(sys.argv[1:])

sys.exit(print_results("search", query, page))
