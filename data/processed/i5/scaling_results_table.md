# I5-K-02 — Таблица времени и статусов масштабирования

- set: `I5_scaling_v1`
- scenarios_sha256: `72a9474e0bdbdcfb3d889c5bf3223a2cc1361e935c61bc838b3bd5fb15c24e70`
- all_passed: `True`

| scenario | artificial | n_orders | method | status | objective | wall_s |
|----------|------------|---------:|--------|--------|-----------|--------|
| edu_base_1x | False | 3 | resource_milp | optimal | 2.5000 | 0.002509 |
| edu_base_1x | False | 3 | greedy_quality | feasible | 2.3500 | 0.000079 |
| synth_base_2x | True | 6 | resource_milp | optimal | 5.0000 | 0.001119 |
| synth_base_2x | True | 6 | greedy_quality | feasible | 4.7000 | 0.000110 |
| synth_base_4x | True | 12 | resource_milp | optimal | 10.0000 | 0.001027 |
| synth_base_4x | True | 12 | greedy_quality | feasible | 9.5500 | 0.000224 |
| synth_base_8x | True | 24 | resource_milp | optimal | 20.0000 | 0.001255 |
| synth_base_8x | True | 24 | greedy_quality | feasible | 19.1000 | 0.000615 |
| synth_deficit_2x | True | 6 | resource_milp | infeasible | null | 0.000817 |
| synth_deficit_2x | True | 6 | greedy_quality | no_solution_found | null | 0.000133 |

## Как меняется размер

- `edu_base_1x` (×1): Educational reference instance (I4 base). Used as the single demo scenario.
- `synth_base_2x` (×2): Artificial enlargement: 2 copies of base order triple; stocks x2.
- `synth_base_4x` (×4): Artificial enlargement: 4 copies of base order triple; stocks x4.
- `synth_base_8x` (×8): Artificial enlargement: 8 copies of base order triple; stocks x8.
- `synth_deficit_2x` (×2): Artificial enlargement of deficit pattern (expected infeasible); stocks x2 still short on B.

## status_counts: `{"optimal": 4, "feasible": 4, "infeasible": 1, "no_solution_found": 1}`

Timeout/infeasible не скрываются: см. статусы в таблице и журнале.
