from stoplight_controller import AdaptiveStoplightController


def test_min_green_prevents_rapid_switch():
    c = AdaptiveStoplightController(min_green_s=5, max_green_s=100)
    c.update_sensors(0, 25, 0, 20)
    for _ in range(4):
        out = c.tick()
    assert out["phase"] == "GREEN"
    assert out["active_green"] == "A"


def test_switch_happens_when_other_side_dominates():
    c = AdaptiveStoplightController(min_green_s=3, max_green_s=100, yellow_s=1, all_red_s=1)
    c.update_sensors(1, 40, 0, 15)

    # Let it decide to switch and complete transition.
    for _ in range(6):
        out = c.tick()

    assert out["active_green"] == "B"
    assert out["phase"] == "GREEN"


def test_max_green_forces_switch_under_continuous_demand():
    c = AdaptiveStoplightController(min_green_s=2, max_green_s=4, yellow_s=1, all_red_s=1)

    # Keep both approaches non-empty forever.
    for _ in range(10):
        c.update_sensors(20, 20, 10, 10)
        out = c.tick()

    # With forced max green, controller should eventually rotate.
    assert out["active_green"] == "B"
