# I5-K-09 — Согласованный комплект фиксации версии

Исполнитель: Кирилл Ельцов  
Битрикс №10573

## Решение по ревизии

Фиксируется техническая версия линии Кирилла после закрытия замечаний A-06/A-08 к демо.

| Поле | Значение |
|------|----------|
| Базовая линия `origin/main` (K01–08, K11–13) | `d8218795bcb2c4130f43d1f431fd168f432a7218` |
| Фиксируемая ревизия комплекта | см. `docs/iteration5/I5-K-10_version_freeze.md` (полный SHA после публикации K09/K10) |
| Ветка | `origin/main` |
| Новые алгоритмические направления после фиксации | не добавляются в эту версию |

Если нужна только уже опубликованная линия без правок демо — это `d821879`. Фактический freeze включает правки инструкции/проверки демо и документы K09/K10; ревизия — коммит с этими файлами.

## Проверенные зависимости

| Пакет | Версия |
|-------|--------|
| Python | 3.13.3 |
| numpy | 2.3.3 |
| scipy | 1.16.3 |

Установка для воспроизведения: `python -m pip install "numpy==2.3.3" "scipy==1.16.3"`.

## Состав комплекта (пути)

### Код

- `scripts/iteration4/resource_milp.py` — MILP + greedy + валидатор
- `scripts/iteration5/build_scaling_set.py`
- `scripts/iteration5/run_scaling.py`
- `scripts/iteration5/repeat_controls.py`
- `scripts/iteration5/demo_cli.py`
- `scripts/iteration5/check_demo_export.py`
- `scripts/iteration5/warm_start_highspy.py`
- `scripts/iteration5/train_start_model.py`
- `scripts/iteration5/run_warm_start_modes.py`
- `scripts/iteration5/run_i5.py`

### Конфигурации и входы

- `data/processed/i5/scaling_scenarios_v1.json` — SHA-256 (git blob, LF) `72a9474e0bdbdcfb3d889c5bf3223a2cc1361e935c61bc838b3bd5fb15c24e70`
- `data/processed/i4/scenarios_v1.json` — SHA-256 `4d6b9ee09651c418987e40e94c1810365afbe91bdc52f063b59c16e11375b8c2`
- `data/processed/i4/primary_series/series_config.json`

### Итоговые таблицы / журналы

- `data/processed/i5/scaling_journal.json` — SHA-256 `e01fc6a6a8fcf5df3cb9b58a062a2ca782243db69b0e9f4523e36898d84745a1`
- `data/processed/i5/scaling_results_table.md`
- `data/processed/i5/repeat_controls.json` — SHA-256 `572a33985767290d94b766fa5cf2b547f16014396fd5b1d4e0bb76beacade54a`
- `data/processed/i5/demo_export_check.json`
- `data/processed/i5/demo/demo_result.json` / `demo_result.md` (образцы; критерий — свежий `--out`)
- `data/processed/i4/primary_series/series_journal.json` — SHA-256 `0d5b5360c0b00f154975e77e297551842c5c91b74f64d2fdd2f906af33dda06d`
- `data/processed/i4/primary_series/results_table.json` / `results_table.md`
- `data/processed/i5/warm_start_api.json`, `start_model.json`, `start_model_report.json`, `warm_start_modes.json`, `i5_run_summary.json`

### Документация линии K

- `docs/iteration5/I5-K-01_*.md` … `I5-K-08_*.md`, `I5-K-11_*.md` … `I5-K-13_*.md`
- `docs/iteration5/I5-K-05_demo_howto.md` — инструкция с версиями и пустым `--out`
- `docs/iteration5/I5-K-09_version_freeze_kit.md` (этот файл)
- `docs/iteration5/I5-K-10_version_freeze.md`
- `docs/iteration5/I5-K-package.md`

Материалы Алексея A01–A09 (перечень A07) — в `origin/alexey/tasks`, ревизии указаны в A07; в freeze линии Кирилла входят только пути выше.

## Контрольный запуск

```bash
python scripts/iteration5/check_demo_export.py
```

Фактический результат: `all_passed: true`, в том числе:

- `reject_incomplete_plan`
- `cli_exit0`, `export_exists`
- `has_data_mode`, `has_constraints`, `has_revision_and_env`
- `milp_full_plan` — optimal / 2.50 / H/L/L
- `greedy_full_plan` — feasible / 2.35 / L/L/H
- `md_export`, `md_content`
- `no_partial_as_full`

Дополнительно: `python scripts/iteration5/demo_cli.py --out <пустой_каталог>`.

## Согласованность

Комплект согласован с независимой сверкой A-08 на базе `d821879` и с правками демо по замечаниям A-06/A-08. После фиксации в эту версию не добавляются новые алгоритмические направления (ML-качество, производственные данные, сквозной таймаут, диагностика потоков HiGHS — отдельные задачи).

## Критерии

- [x] Версия кода, зависимости, входы, конфигурации и итоговые таблицы собраны
- [x] Контрольный запуск выполнен
- [x] Элементы комплекта согласованы; новые алгоритмические направления не добавляются
