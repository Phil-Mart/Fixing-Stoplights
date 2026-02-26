# Stoplight Efficiency Review and Proposed Control Logic

## What your current idea gets right
- Using **camera + AI queue estimation** is the right core signal.
- Thinking in terms of **demand-based switching** (instead of fixed timers) is correct.
- Tracking `number_of_cars_passed` is useful for measuring throughput.

## What is missing for a production-safe controller
1. **Safety interlocks**
   - You need explicit `YELLOW` and short `ALL_RED` clearance before giving green to the other street.
   - Never switch directly from `A GREEN` to `B GREEN`.

2. **Minimum/maximum green constraints**
   - Without a minimum green, lights can thrash and reduce capacity.
   - Without a maximum green, one approach can starve forever.

3. **Starvation prevention**
   - Queue percentages alone can leave low-volume legs waiting too long.
   - Include a max wait threshold that forces a switch.

4. **Scoring instead of hard thresholds**
   - Binary rules like `> 50%` are brittle.
   - Use weighted score: queue length + wait time + short-term arrival rate.

5. **Low-traffic mode behavior**
   - At zero demand, use flashing policy only when legally allowed by jurisdiction and time window.
   - Keep this as a mode, not normal operation.

## Recommended variable model
- `active_green` (`A` or `B`)
- `phase` (`GREEN`, `YELLOW`, `ALL_RED`)
- `phase_timer`
- `queue_a`, `queue_b`
- `arrivals_a`, `arrivals_b`
- `wait_a`, `wait_b`
- `passed_a`, `passed_b`
- Parameters: `min_green`, `max_green`, `yellow`, `all_red`, `starvation_limit`, `switch_gap`

## Suggested decision rule
At each 1-second tick:
1. Update queue/arrival estimates from vision.
2. If in `GREEN`, serve vehicles and evaluate switch only if `phase_timer >= min_green`.
3. Force switch if `phase_timer >= max_green`.
4. Force switch if opposite wait exceeds `starvation_limit` and opposite queue > 0.
5. Else switch only if `score_opposite > switch_gap * score_current`.
6. If switching: `GREEN -> YELLOW -> ALL_RED -> opposite GREEN`.

## Why this is more efficient
- Reduces lost time from oscillation.
- Prioritizes real demand while still guaranteeing fairness.
- Maintains safe conflict-free transitions.
- Better handles bursty arrival patterns than fixed percentages.

## Included implementation
A reference Python controller and tests are included in:
- `stoplight_controller.py`
- `tests/test_stoplight_controller.py`
