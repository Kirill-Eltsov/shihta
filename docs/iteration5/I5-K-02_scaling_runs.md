# I5-K-02 — Согласованные проверки масштабирования

Исполнитель: Кирилл Ельцов  
Битрикс №10545

## Результат

```bash
python scripts/iteration5/run_scaling.py
```

Артефакты:

- `data/processed/i5/scaling_journal.json` — полные статусы, цели, времена
- `data/processed/i5/scaling_results_table.md` — таблица времени/статусов

Изменение размера описано в наборе I5-K-01 и продублировано в таблице.  
Статусы `infeasible` / `timeout` / `no_solution_found` сохраняются явно.

## Критерии

- [x] Изменение размера описано
- [x] Данные и версии сохранены
- [x] timeout и infeasible не скрыты
