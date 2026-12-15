"""Versioned parameters shared by the Waterfox producers and offline reader."""

SCHEMA = 2
# Bump this separately when the measured workload or sampling protocol changes.
METHODOLOGY = "waterfox-v1"
MEMORY_WARMUP = 5
TREE_WARMUP = {"pairs": 3, "stablePaints": 5}
