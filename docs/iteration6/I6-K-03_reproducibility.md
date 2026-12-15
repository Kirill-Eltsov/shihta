# I6-K-03 — Воспроизводимость, версии и параметры

Исполнитель: Кирилл Ельцов  
Битрикс: I6-K-03  

Инструкция воспроизводит результаты **зафиксированной** технической версии (I5-K-09/10), а не промежуточных черновиков.

## 1. Зафиксированная версия

| Поле | Значение |
|------|----------|
| Freeze kit (код+данные+доки K09) | `7c83f735d25f8cd46e4329045590f31f7f12ac59` |
| Указатель SHA в K10 | коммит `4fc20a0cf47dc5b3351634234209eea575cefe49` |
| Ветка | `origin/main` |
| Перечень файлов | `docs/iteration5/I5-K-09_version_freeze_kit.md` |

Документы I6-K-01… дополняют текст статьи; вычислительные эталоны серий — в freeze.

```bash
git fetch origin
git checkout 7c83f735d25f8cd46e4329045590f31f7f12ac59
```

Для сверки актуального текста метода/данных допустим tip `origin/main` после I6; **числа серий и демо** сверять с артефактами freeze.

## 2. Среда и зависимости

Проверенные версии (I5-K-05 / контрольный прогон):

| Пакет | Версия |
|-------|--------|
| Python | 3.13.3 |
| numpy | 2.3.3 |
| scipy | 1.16.3 |
| highspy (только warm-start I5-K-11) | 1.16.0 |

```bash
python -m pip install "numpy==2.3.3" "scipy==1.16.3"
# опционально для warm-start:
python -m pip install "highspy==1.16.0"
```

ОС контрольного прогона: Windows 10. Для побайтных SHA-256 JSON: `git -c core.autocrlf=false archive …` (LF).

## 3. Доступные входы

| Вход | Путь | Примечание |
|------|------|------------|
| Учебные сценарии I4 | `data/processed/i4/scenarios_v1.json` | SHA-256 `4d6b9ee0…75b8c2` |
| Масштаб I5 | `data/processed/i5/scaling_scenarios_v1.json` | SHA-256 `72a9474e…c24e70` |
| Конфиг метода | `data/processed/i4/method_config.json` | `i4_resource_milp_v1_k09` |
| Сырые книги (опц.) | `data/raw/*.xls` | 12 книг; для повтора загрузки |

Правила исключения данных — как в I6-K-01 / `i2_k02_normalize.py` / `00_data_prep.py` (пустые ключи, заказы без рецепта, без тихого q).

## 4. Параметры расчёта

Из `method_config.json` и кода:

- цель: max ∑ demand·q·assignment;
- бюджет времени MILP: **120 с** на вызов (`time_limit`);
- `threads: 1` (конфиг); фактические потоки HiGHS — открытый вопрос;
- `warm_start: false`, `ml: false` в штатной серии;
- повторы I4: 4 на пару сценарий×метод;
- демо: сценарий `edu_base_1x`, без ML/warm-start в CLI.

## 5. Последовательность шагов и ожидаемые статусы

### A. Минимальная демонстрация (обязательный контроль freeze)

```bash
python scripts/iteration5/check_demo_export.py
```

Ожидание: `all_passed: true`, в т.ч. `reject_incomplete_plan`,  
MILP `optimal` / 2.50 / H/L/L, greedy `feasible` / 2.35 / L/L/H.

Либо вручную в **пустой** каталог:

```bash
python scripts/iteration5/demo_cli.py --out <empty_dir>
```

Ожидание: код 0, `ok: true`, файлы `demo_result.json` / `.md`.

### B. Серия масштабирования I5 (если нужно повторить журнал)

```bash
python scripts/iteration5/run_scaling.py
python scripts/iteration5/repeat_controls.py
```

Ожидание: код 0; на `edu_base_1x` те же цели 2.50 / 2.35; дефицитный `synth_deficit_2x` — MILP `infeasible`, greedy `no_solution_found`.

### C. Первичная серия I4 (длинный прогон)

```bash
python scripts/iteration4/run_primary_series.py
```

Ожидание: 24 запуска; на `base` цели 2.50 / 2.35; на `deficit` — infeasible / no_solution_found; на `changed_q` — 2.35 / 1.65 (см. журналы и A-08).

### D. Загрузка сырых книг (опционально)

```bash
python scripts/i2_k01_loader.py
```

Ожидание: 12 книг, 36 листов, пустые `missing_files` / `errors`.

### E. Warm-start highspy (опционально, не часть штатной серии)

```bash
python scripts/iteration5/warm_start_highspy.py
```

Ожидание: `mip_start_accepted: true`, objective 2.50 на `edu_base_1x`.

## 6. Сверка с комплектом

Каждый шаг A–C использует модули и JSON из freeze / `origin/main`, а не устаревшие пути notebook Colab. Инструкция демо: `docs/iteration5/I5-K-05_demo_howto.md`. Открытые ограничения (таймаут сквозной, потоки HiGHS, производство) — I5-K-10 / I6-K-02; их отсутствие в прогоне не считается ошибкой воспроизведения штатного контура.

## Критерии

- [x] Каждый шаг соответствует зафиксированному комплекту
- [x] Входы доступны в репозитории; ожидаемые статусы описаны
