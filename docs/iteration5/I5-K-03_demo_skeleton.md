# I5-K-03 — Повторы и каркас демонстрации

Исполнитель: Кирилл Ельцов  
Битрикс №10549

## Результат

1. Повтор выбранных расчётов (устойчивость):

```bash
python scripts/iteration5/repeat_controls.py
```

`edu_base_1x` → 2.50×3, `synth_base_2x` → 5.0×3, `synth_deficit_2x` → infeasible×3 (`all_stable=true`).

2. Каркас CLI демонстрации:

```bash
python scripts/iteration5/demo_cli.py
```

Порядок: сценарий → расчёт → независимая проверка → выгрузка  
(`data/processed/i5/demo/demo_result.json`).

## Критерии

- [x] Устойчивость результатов проверена
- [x] Схема сценарий → расчёт → проверка → выгрузка сохранена
