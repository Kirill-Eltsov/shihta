# I5-K-05 — Инструкция запуска демонстрации

Исполнитель: Кирилл Ельцов  
Битрикс №10557

## Как запустить

Из корня репозитория:

```bash
python scripts/iteration5/demo_cli.py
```

По умолчанию используется единственный демо-сценарий `edu_base_1x`.

Опции:

```bash
python scripts/iteration5/demo_cli.py --scenario edu_base_1x --out data/processed/i5/demo
```

Требования: Python 3.13+, `numpy`, `scipy`.

## Что получите

- `data/processed/i5/demo/demo_result.json` — полный результат с режимом данных и ограничениями
- `data/processed/i5/demo/demo_result.md` — краткая выгрузка

Ожидаемый итог на `edu_base_1x`: MILP `optimal` 2.50 (H/L/L), greedy `feasible` 2.35.

## Критерии

- [x] Есть понятная инструкция запуска минимальной демонстрации
