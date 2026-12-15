"""Versioned parameters shared by the Waterfox producers and offline reader."""

from typing import NamedTuple


class Protocol(NamedTuple):
    memory_cycles: int
    pairs: int
    stable_paints: int

    def tree_warmup(self):
        return {"pairs": self.pairs, "stablePaints": self.stable_paints}


# Keep historical workloads immutable. A new wire format need not change the workload.
V1 = Protocol(memory_cycles=5, pairs=3, stable_paints=5)
LEGACY = 1
SCHEMA = 2
METHODOLOGY = "waterfox-v1"
SUPPORTED = {LEGACY: {None: V1}, SCHEMA: {METHODOLOGY: V1}}
CURRENT = SUPPORTED[SCHEMA][METHODOLOGY]
MEMORY_WARMUP = CURRENT.memory_cycles
TREE_WARMUP = CURRENT.tree_warmup()
