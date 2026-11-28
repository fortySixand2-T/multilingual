"""The current pack's content dirs, for the deploy scripts (shell can't read the pack):

python -m app.lang levels  # a1 a2 b1 b2 — levels with a path.yaml
python -m app.lang exams   # tef — cross-level exam-only dirs
"""

import sys

from app.lang import current_pack

pack = current_pack()
print(*{"levels": pack.levels, "exams": pack.cross_level_exams}[sys.argv[1]])
