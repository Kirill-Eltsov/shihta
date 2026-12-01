# I5-K-12 — Модель предложения стартового плана

Исполнитель: Кирилл Ельцов  
Битрикс №11121

## Результат

```bash
python scripts/iteration5/train_start_model.py
```

- Метки: проверенные MILP-планы на `synth_base_2x/4x/8x`
- Признаки до поиска: demand, q, usages, stocks, q*demand
- Модель: логистический ранг + resource-aware decoder
- На демо `edu_base_1x`: предложенный старт **валиден** и совпал с MILP (H/L/L)
- train accuracy@0.5 = 1.0 на синтетических строках

Артефакты: `start_model.json`, `start_model_report.json`.

## Критерии

- [x] Модель предлагает стартовый план; доля допустимых стартов на демо записана
