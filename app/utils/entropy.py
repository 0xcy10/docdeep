from __future__ import annotations

import math
from collections import Counter
from pathlib import Path


def estimate_entropy(file_path: Path, sample_size: int = 1024 * 1024) -> float:
    data = file_path.read_bytes()[:sample_size]
    if not data:
        return 0.0
    total = len(data)
    counts = Counter(data)
    entropy = 0.0
    for count in counts.values():
        p = count / total
        entropy -= p * math.log2(p)
    return round(entropy, 4)
