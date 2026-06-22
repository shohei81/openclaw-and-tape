"""Machine-and-tape substrate inspired by Ikegami & Hashimoto (ECAL).

This is intentionally small and inspectable: 7-bit circular tapes encode
16-bit machines; machines attach by 4-bit head/tail motifs, rewrite a reading
frame, and the rewritten tape is translated into a new machine.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Iterable

import numpy as np

TAPE_LEN = 7
MACHINE_BITS = 16
MOTIF_LEN = 4


def int_to_bits(value: int, width: int) -> tuple[int, ...]:
    return tuple((value >> (width - 1 - i)) & 1 for i in range(width))


def bits_to_int(bits: Iterable[int]) -> int:
    value = 0
    for bit in bits:
        value = (value << 1) | (int(bit) & 1)
    return value


def circular_window(bits: tuple[int, ...], start: int, length: int) -> tuple[int, ...]:
    n = len(bits)
    return tuple(bits[(start + offset) % n] for offset in range(length))


@dataclass(frozen=True)
class Attachment:
    head_pos: int
    tail_pos: int
    frame: tuple[int, ...]

    @property
    def length(self) -> int:
        return len(self.frame)


@dataclass(frozen=True)
class ReactionOutcome:
    machine_id: int
    tape_id: int
    active_error: float
    frame_length: int
    start_state: int


class MachineTapeChemistry:
    """Rule table for the minimal machine/tape artificial chemistry."""

    tape_len: int = TAPE_LEN
    machine_bits: int = MACHINE_BITS
    motif_len: int = MOTIF_LEN

    def machine_parts(
        self, machine_id: int
    ) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
        bits = int_to_bits(machine_id, self.machine_bits)
        return bits[:4], bits[4:8], bits[8:]

    def tape_bits(self, tape_id: int) -> tuple[int, ...]:
        return int_to_bits(tape_id, self.tape_len)

    def translate(self, tape_id: int, start: int) -> int:
        bits = self.tape_bits(tape_id)
        code = [bits[(start + i) % self.tape_len] for i in range(self.machine_bits)]
        return bits_to_int(code)

    def attach(self, machine_id: int, tape_id: int, source: int = 0) -> Attachment | None:
        head, tail, _ = self.machine_parts(machine_id)
        tape = self.tape_bits(tape_id)
        order = [(source + offset) % self.tape_len for offset in range(self.tape_len)]

        head_pos: int | None = None
        for pos in order:
            if circular_window(tape, pos, self.motif_len) == head:
                head_pos = pos
                break
        if head_pos is None:
            return None

        for distance in range(1, self.tape_len):
            pos = (head_pos + distance) % self.tape_len
            if circular_window(tape, pos, self.motif_len) == tail:
                frame = tuple((head_pos + d) % self.tape_len for d in range(distance))
                return Attachment(head_pos=head_pos, tail_pos=pos, frame=frame)
        return None

    def transition(self, machine_id: int, state: int, tape_bit: int) -> tuple[int, int]:
        _, _, table = self.machine_parts(machine_id)
        mapping_index = 2 * (state & 1) + (tape_bit & 1)
        return table[2 * mapping_index], table[2 * mapping_index + 1]

    def react(
        self,
        machine_id: int,
        tape_id: int,
        *,
        start_state: int,
        passive_error_rate: float,
        rng: np.random.Generator,
        source: int = 0,
    ) -> ReactionOutcome | None:
        attachment = self.attach(machine_id, tape_id, source=source)
        if attachment is None:
            return None

        tape = list(self.tape_bits(tape_id))
        state = start_state & 1
        rewrites = 0
        for pos in attachment.frame:
            old = tape[pos]
            state, new_bit = self.transition(machine_id, state, old)
            tape[pos] = new_bit
            rewrites += int(new_bit != old)

        if passive_error_rate > 0:
            for pos in attachment.frame:
                if rng.random() < passive_error_rate:
                    tape[pos] = 1 - tape[pos]

        new_tape = bits_to_int(tape)
        new_machine = self.translate(new_tape, start=attachment.head_pos)
        return ReactionOutcome(
            machine_id=new_machine,
            tape_id=new_tape,
            active_error=rewrites / max(1, attachment.length),
            frame_length=attachment.length,
            start_state=start_state & 1,
        )

    def deterministic_outcomes(
        self, machine_id: int, tape_id: int, source: int = 0
    ) -> tuple[ReactionOutcome, ...]:
        rng = np.random.default_rng(0)
        outs = []
        for state in (0, 1):
            out = self.react(
                machine_id,
                tape_id,
                start_state=state,
                passive_error_rate=0.0,
                rng=rng,
                source=source,
            )
            if out is not None:
                outs.append(out)
        return tuple(outs)


@dataclass
class PopulationState:
    machines: Counter[int]
    tapes: Counter[int]

    def copy(self) -> PopulationState:
        return PopulationState(Counter(self.machines), Counter(self.tapes))


@dataclass(frozen=True)
class StepMetrics:
    step: int
    passive_error_rate: float
    machine_total: int
    tape_total: int
    machine_diversity: int
    tape_diversity: int
    readable_pairs: int
    births: int
    mean_active_error: float
    mean_frame_length: float


class PopulationSimulator:
    def __init__(
        self,
        *,
        capacity: int = 1000,
        birth_rate: float = 0.6,
        death_rate_machines: float = 0.6,
        death_rate_tapes: float = 0.6,
        epsilon: int = 1,
        source_mode: str = "fixed",
        seed: int = 0,
    ) -> None:
        self.capacity = capacity
        self.birth_rate = birth_rate
        self.death_rate_machines = death_rate_machines
        self.death_rate_tapes = death_rate_tapes
        self.epsilon = epsilon
        self.source_mode = source_mode
        self.rng = np.random.default_rng(seed)
        self.chem = MachineTapeChemistry()

    def random_initial_state(self, machine_k: int = 10, tape_k: int = 3) -> PopulationState:
        """Draw a random state, retrying until at least one reaction is possible."""
        for _ in range(10_000):
            machines = self.rng.choice(2**MACHINE_BITS, size=machine_k, replace=False)
            tapes = self.rng.choice(2**TAPE_LEN, size=tape_k, replace=False)
            state = PopulationState(Counter(map(int, machines)), Counter(map(int, tapes)))
            if self._readable_pairs(state):
                self._renormalize(state.machines, self.capacity)
                self._renormalize(state.tapes, self.capacity)
                return state
        raise RuntimeError("Could not sample a readable initial condition")

    def _source(self) -> int:
        if self.source_mode == "random":
            return int(self.rng.integers(0, TAPE_LEN))
        return 0

    def _readable_pairs(self, state: PopulationState) -> int:
        return sum(
            1
            for machine_id in state.machines
            for tape_id in state.tapes
            if self.chem.attach(machine_id, tape_id, source=0) is not None
        )

    def step(
        self,
        state: PopulationState,
        *,
        step: int,
        passive_error_rate: float,
    ) -> tuple[PopulationState, StepMetrics]:
        readable: list[tuple[int, int, int]] = []
        weights: list[float] = []
        for machine_id, m_count in state.machines.items():
            for tape_id, t_count in state.tapes.items():
                if self.chem.attach(machine_id, tape_id, source=0) is not None:
                    readable.append((machine_id, tape_id, m_count * t_count))
                    weights.append(float(m_count * t_count))

        births_target = int(round(self.birth_rate * self.capacity)) if readable else 0
        new_machines: Counter[int] = Counter()
        new_tapes: Counter[int] = Counter()
        active_errors: list[float] = []
        frame_lengths: list[int] = []

        if births_target:
            probs = np.array(weights, dtype=float)
            probs /= probs.sum()
            pair_counts = self.rng.multinomial(births_target, probs)
            for (machine_id, tape_id, _), count in zip(readable, pair_counts, strict=True):
                for _ in range(int(count)):
                    out = self.chem.react(
                        machine_id,
                        tape_id,
                        start_state=int(self.rng.integers(0, 2)),
                        passive_error_rate=passive_error_rate,
                        rng=self.rng,
                        source=self._source(),
                    )
                    if out is None:
                        continue
                    new_machines[out.machine_id] += 1
                    new_tapes[out.tape_id] += 1
                    active_errors.append(out.active_error)
                    frame_lengths.append(out.frame_length)

        survivors_m = self._thin(state.machines, 1.0 - self.death_rate_machines)
        survivors_t = self._thin(state.tapes, 1.0 - self.death_rate_tapes)
        survivors_m.update(new_machines)
        survivors_t.update(new_tapes)
        self._prune(survivors_m)
        self._prune(survivors_t)
        self._renormalize(survivors_m, self.capacity)
        self._renormalize(survivors_t, self.capacity)

        next_state = PopulationState(survivors_m, survivors_t)
        metrics = StepMetrics(
            step=step,
            passive_error_rate=passive_error_rate,
            machine_total=sum(survivors_m.values()),
            tape_total=sum(survivors_t.values()),
            machine_diversity=len(survivors_m),
            tape_diversity=len(survivors_t),
            readable_pairs=self._readable_pairs(next_state),
            births=sum(new_machines.values()),
            mean_active_error=float(np.mean(active_errors)) if active_errors else 0.0,
            mean_frame_length=float(np.mean(frame_lengths)) if frame_lengths else 0.0,
        )
        return next_state, metrics

    def _thin(self, counts: Counter[int], keep_probability: float) -> Counter[int]:
        kept: Counter[int] = Counter()
        for key, value in counts.items():
            n = int(self.rng.binomial(value, keep_probability))
            if n > 0:
                kept[key] = n
        return kept

    def _prune(self, counts: Counter[int]) -> None:
        for key in list(counts):
            if counts[key] < self.epsilon:
                del counts[key]

    def _renormalize(self, counts: Counter[int], capacity: int) -> None:
        total = sum(counts.values())
        if total == 0:
            return
        keys = list(counts)
        if total <= capacity:
            # Integer resampling to use the abstract space at roughly full capacity.
            probs = np.array([counts[k] for k in keys], dtype=float)
            probs /= probs.sum()
            sampled = self.rng.multinomial(capacity, probs)
        else:
            probs = np.array([counts[k] for k in keys], dtype=float)
            probs /= probs.sum()
            sampled = self.rng.multinomial(capacity, probs)
        counts.clear()
        counts.update({k: int(v) for k, v in zip(keys, sampled, strict=True) if v > 0})
