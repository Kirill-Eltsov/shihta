# I5-K-01 — Проверки масштабирования и демо-сценарий

Исполнитель: Кирилл Ельцов  
Битрикс №10541  
Основание: I4-K-10, I4-A-08/A-10, I5-A-01

## Результат

### 1. Размеры для масштабирования

Файл: `data/processed/i5/scaling_scenarios_v1.json` (`set_id=I5_scaling_v1`).

| ID | Тип | orders | stocks | artificial |
|----|-----|-------:|--------|------------|
| `edu_base_1x` | учебный эталон I4 `base` | 3 | A/B/C = 1.0/0.9/1.1 | **нет** |
| `synth_base_2x` | увеличение `base` ×2 | 6 | ×2 | **да** |
| `synth_base_4x` | увеличение `base` ×4 | 12 | ×4 | **да** |
| `synth_base_8x` | увеличение `base` ×8 | 24 | ×8 | **да** |
| `synth_deficit_2x` | увеличение `deficit` ×2 | 6 | B остаётся дефицитным | **да** |

Как меняется размер: копируется тройка заказов 1–3 с суффиксом `x{k}`, нормы H/L и q сохраняются, запасы умножаются на фактор.  
Все `synth_*` помечены `artificial_enlargement=true`.

**Реальные/производственные экземпляры не включены** (`production_confirmed=false`): подтверждённых запасов и разрешений нет (блокер из G3/I4-A-10).

### 2. Минимальная демонстрация — один сценарий

Демо-сценарий: **`edu_base_1x`** (подтверждённый учебный `base`, optimum 2.50, план H/L/L).

Цепочка работы:

```
scaling_scenarios_v1.json (edu_base_1x)
        ↓
resource_milp + greedy_quality
        ↓
validate_plan / score_plan
        ↓
выгрузка plan + metrics + journal
```

## Критерии

- [x] Искусственные увеличения помечены.
- [x] Демонстрация ограничена одним подтверждённым рабочим сценарием.

## Как проверить

```bash
python scripts/iteration5/build_scaling_set.py
python -c "import json; d=json.load(open('data/processed/i5/scaling_scenarios_v1.json',encoding='utf-8')); print(d['demo_scenario_id'], [(s['scenario_id'], s['artificial_enlargement'], s['n_orders']) for s in d['scenarios']])"
```
