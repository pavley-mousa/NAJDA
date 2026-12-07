"""Task 03: verify that SimPy can create an environment and advance time."""

import simpy


def test_simpy_environment_runs():
    env = simpy.Environment()

    def tick(env):
        yield env.timeout(5)

    env.process(tick(env))
    env.run()

    assert env.now == 5
