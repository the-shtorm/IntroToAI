# Журнал работы агентов

Добавляй новую запись в конец. Начни её до изменения файлов и дополни результатами перед завершением. Прошлые записи сохраняй.

## Шаблон записи

```markdown
## ГГГГ-ММ-ДД — Название задачи

- Статус: в работе / завершено / заблокировано
- Цель:
- Изменённые файлы:
- Решения и выполненная работа:
- Проверки (команда → фактический результат):
- Блокеры и следующий шаг:
```

## 2026-12-02 — Подготовка правил для агентов

- Статус: завершено
- Цель: договориться, где читать инструкции и как передавать контекст между сессиями.
- Изменённые файлы: `AGENTS.md`, `docs/agent-work-log.md`.
- Решения: правила хранятся в `AGENTS.md`.
- Проверки: тесты проекта не запускались; изменение касается только документации.
- Следующий шаг: реализовать солвер по плану хакатона и записать результаты проверки benchmark v2.

## 2026-12-02 — README и удаление AGENT.md

- Статус: завершено
- Цель: убрать лишний `AGENT.md` и описать проект в README.
- Изменённые файлы: `AGENT.md` (удалён), `README.md`, `docs/agent-work-log.md`.
- Проверки: только документация, тесты не запускались.
- Следующий шаг: реализовать солвер по плану.

## 2026-12-02 — Обобщение AGENTS.md

- Статус: завершено
- Цель: убрать из `AGENTS.md` привязку к локальной структуре папок одного участника, сделать правила общими.
- Изменённые файлы: `AGENTS.md`, `docs/agent-work-log.md`.
- Проверки: только документация, тесты не запускались.

## 2026-12-02 — Солвер перераспределения самокатов v2

Сделано. Ветка `solver_v1` создана после `git fetch origin main codex/hackathon-implementation-plan` от `79a6636`, который включает `origin/main` (`063ef77`). Git-корень в этой рабочей копии — `/Users/egorg/Documents/IntroToAI_Hackathon/IntroToAI`.

Изучены слайды 21–25, командный план, правила единой проверки, руководство визуализатора, benchmark v2, контрольные кейсы и сохранённый greedy. Оценщик требует отсутствия дефицита. Поскольку он принимает сбалансированные кейсы, при пустых фургонах это означает точное достижение целей. Для синтетических входов солвер допускает остаточный избыток. Остановки с равными временами упорядочены по ID фургона, а остановки одного фургона — по их порядку в маршруте. Допуск `1e-9` применяется к въезду на дорогу и дедлайну. Сами времена остановок сравниваются без округления.

Добавлены пакет `scooter_solver/` (модель, маршрутизация, планировщик, проверка и CLI), `tests/test_solver.py` и `.gitignore` для кэшей Python. Обновлены `README.md` и текущая запись. Жадный проход, три повторных порядка выбора и поиск по окрестности детерминированы. Сценарий с перекрытием проверен официально до добавления оптимизации.

### Проверки

```bash
python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s ../data/benchmarks_v2 -p 'test_benchmark.py' -v
```

На Python 3.15.2 прошли все 21 тест солвера и все 12 тестов benchmark. Тесты поставщика сверили метрики эталонов, контрольные суммы корпуса и ожидаемые ошибки оценщика. Два запуска CLI на `hard_morning_s11` с бюджетом 160 и `PYTHONHASHSEED` 5 и 17 дали побайтово одинаковый JSON.

Отдельно запустили CLI солвера и команду `evaluate` с каждым из двух бюджетов. Команды выполняются из Git-корня.

```bash
BENCHMARK=../data/benchmarks_v2
OUT=$(mktemp -d)
for CASE in "$BENCHMARK"/cases/{easy,medium,hard}_morning_s11.json "$BENCHMARK"/cases/edge_*.json; do
  ID=$(basename "$CASE" .json)
  for BUDGET in 0 160; do
    SOLUTION="$OUT/$ID.$BUDGET.solution.json"
    EVAL="$OUT/$ID.$BUDGET.evaluation.json"
    python3 -m scooter_solver solve "$CASE" --output "$SOLUTION" --improve-budget "$BUDGET" || exit 1
    python3 "$BENCHMARK/benchmark.py" evaluate "$CASE" "$SOLUTION" --output "$EVAL" >/dev/null || exit 1
    python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); assert r["complete"]; print(r["complete"], r["distance_km"], r["makespan_minutes"])' "$EVAL" || exit 1
  done
done
```

В столбцах с метриками указаны километры и минуты соответственно, с округлением до двух знаков.

| Кейс | `complete` (0 / 160) | Бюджет 0 (км / мин) | Бюджет 160 (км / мин) | Эталон (км / мин) |
| --- | --- | ---: | ---: | ---: |
| `easy_morning_s11` | true / true | 19,39 / 30,26 | 13,36 / 21,17 | — |
| `medium_morning_s11` | true / true | 55,31 / 54,18 | 51,78 / 71,10 | — |
| `hard_morning_s11` | true / true | 142,25 / 85,78 | 141,93 / 85,78 | — |
| `edge_balanced` | true / true | 0 / 0 | 0 / 0 | 0 / 0 |
| `edge_capacity_multiple_trips` | true / true | 4 / 4 | 4 / 4 | 6 / 12 |
| `edge_closure_at_junction` | true / true | 3,40 / 8 | 3,40 / 8 | 3,40 / 8 |
| `edge_closure_detour` | true / true | 4,90 / 8 | 4,90 / 8 | 4,90 / 8 |
| `edge_closure_during_traversal` | true / true | 2 / 4 | 2 / 4 | 2 / 4 |
| `edge_parallel_vans` | true / true | 3,50 / 4 | 3,50 / 4 | 3,50 / 4 |
| `edge_single_transfer` | true / true | 2 / 4 | 2 / 4 | 2 / 4 |
| `edge_submitted_detour` | true / true | 3,40 / 8 | 3,40 / 8 | 3,40 / 8 |
| `edge_traffic_changes_path` | true / true | 3,40 / 8 | 2 / 12 | 3,40 / 8 |

Все девять опубликованных эталонов дополнительно воспроизведены CLI оценщика с `complete: true`, метрики сверены с полем `expected`. Контрольные ответы проверяют воспроизведение заданных маршрутов. Например, на `edge_capacity_multiple_trips` солвер задействовал два фургона параллельно.

```bash
for REFERENCE in "$BENCHMARK"/reference/edge_*.json; do
  ID=$(basename "$REFERENCE" .json)
  python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(json.dumps(r["solution"]))' "$REFERENCE" > "$OUT/$ID.reference.solution.json"
  python3 "$BENCHMARK/benchmark.py" evaluate "$BENCHMARK/cases/$ID.json" "$OUT/$ID.reference.solution.json" --output "$OUT/$ID.reference.evaluation.json" >/dev/null || exit 1
  python3 -c 'import json,sys; ref=json.load(open(sys.argv[1])); r=json.load(open(sys.argv[2])); assert r["complete"]; assert all(abs(r[k]-v)<1e-9 if isinstance(v,float) else r[k]==v for k,v in ref["expected"].items())' "$REFERENCE" "$OUT/$ID.reference.evaluation.json" || exit 1
done
```

Для отрицательной проверки оценщик вернул код 1 и `Error: v0: invalid or closed edge X_D at minute 2`.

```bash
cat > "$OUT/negative.solution.json" <<'JSON'
{"routes":[{"truck_id":"v0","stops":[{"station_id":"a","pickup":6,"edge_ids":[]},{"station_id":"d","drop":6,"edge_ids":["A_X","X_D"]}]}]}
JSON
python3 "$BENCHMARK/benchmark.py" evaluate "$BENCHMARK/cases/edge_closure_at_junction.json" "$OUT/negative.solution.json"
```

Пропусков и неожиданных ошибок в запущенных тестах нет. По заданному объёму работ солвер проверен на выборке, а сравнение сделано с его собственным жадным планом. Полный прогон, сравнение с сохранённым greedy и живая инъекция событий относятся к другим этапам.
