#!/usr/bin/env python3

import sys

from results import print_results

if len(sys.argv) < 2:
    sys.exit(1)

category_id = sys.argv[1]
page = int(sys.argv[2]) if len(sys.argv) > 2 else 1
sys.exit(print_results("category", category_id, page))
