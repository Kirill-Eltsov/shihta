# I5-K-11 — Подтверждение приёма стартового плана решателем

Исполнитель: Кирилл Ельцов  
Битрикс №11119

## Результат

API: **highspy.Highs** (HiGHS 1.16.0), метод `setSolution`.  
`scipy.optimize.milp` по-прежнему **не** принимает x0.

```bash
pip install highspy
python scripts/iteration5/warm_start_highspy.py
```

На `edu_base_1x`:
- старт = допустимый план greedy;
- `setSolution` → `HighsStatus.kOk`;
- после `run` валидный план, objective **2.50**;
- `mip_start_accepted=true`.

Журнал: `data/processed/i5/warm_start_api.json`.

## Критерии

- [x] Передача допустимого старта через API одного решателя подтверждена журналом
