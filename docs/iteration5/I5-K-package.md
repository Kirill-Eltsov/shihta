# I5-K — Комплект итерации 5 (линия демонстрации/масштаба)

## Точки входа

```bash
python scripts/iteration5/build_scaling_set.py
python scripts/iteration5/run_scaling.py
python scripts/iteration5/repeat_controls.py
python scripts/iteration5/demo_cli.py
python scripts/iteration5/check_demo_export.py
```

## Задачи 01–10

| Код | Результат |
|-----|-----------|
| I5-K-01 | Набор масштабов + демо-сценарий |
| I5-K-02 | Журнал/таблица масштабирования |
| I5-K-03 | Повторы + каркас CLI |
| I5-K-04 | Расчёт+валидатор+выгрузка |
| I5-K-05 | Инструкция запуска (версии deps, пустой `--out`) |
| I5-K-06 | Чистый прогон |
| I5-K-07 | Проверка выгрузки (+ greedy/MD/revision, negative incomplete) |
| I5-K-08 | Демо завершена |
| I5-K-09 | Комплект фиксации версии |
| I5-K-10 | Подтверждение freeze + контрольный прогон |

## Тёплый старт (I5-K-11…13)

Отдельный блок; см. `I5-K-11_warm_start_api.md` и далее.

## Freeze

См. `I5-K-09_version_freeze_kit.md` и `I5-K-10_version_freeze.md`.
