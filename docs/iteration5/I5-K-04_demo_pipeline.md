# I5-K-04 — Расчёт, валидатор и выгрузка демонстрации

Исполнитель: Кирилл Ельцов  
Битрикс №10553

## Результат

В `scripts/iteration5/demo_cli.py` соединены:

1. расчёт `resource_milp` + `greedy_quality`;
2. независимые `validate_plan` / `score_plan`;
3. выгрузка `demo_result.json` + `demo_result.md`.

Проверка на демо-сценарии:

```bash
python scripts/iteration5/demo_cli.py --scenario edu_base_1x
```

Ожидание: MILP optimal 2.50 H/L/L, valid=true; greedy feasible 2.35, valid=true.

## Критерии

- [x] Расчёт, валидатор и выгрузка связаны в одном запуске
