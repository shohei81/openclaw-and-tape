from openclaw_and_tape.mt_model import MachineTapeChemistry, PopulationSimulator, bits_to_int, int_to_bits


def test_bit_round_trip() -> None:
    for width in (7, 16):
        for value in (0, 1, 5, 2**width - 1):
            assert bits_to_int(int_to_bits(value, width)) == value


def test_some_random_initial_state_is_readable() -> None:
    sim = PopulationSimulator(seed=1, capacity=100)
    state = sim.random_initial_state()
    assert state.machines
    assert state.tapes
    assert any(
        MachineTapeChemistry().attach(m, t) is not None
        for m in state.machines
        for t in state.tapes
    )


def test_population_step_preserves_bounded_capacity() -> None:
    sim = PopulationSimulator(seed=2, capacity=120)
    state = sim.random_initial_state()
    state, metrics = sim.step(state, step=0, passive_error_rate=0.05)
    assert sum(state.machines.values()) <= 120
    assert sum(state.tapes.values()) <= 120
    assert metrics.machine_diversity >= 1
    assert metrics.tape_diversity >= 1
