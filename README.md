# Deribit Price Tracker

Сервис раз в минуту получает с криптобиржи [Deribit](https://docs.deribit.com/) индексную цену
`btc_usd` и `eth_usd`, сохраняет её в PostgreSQL (тикер, цена, UNIX timestamp) и отдаёт
сохранённые данные через HTTP API на FastAPI.

**Стек:** Python 3.12 · FastAPI · Celery (worker + beat) · Redis · PostgreSQL · SQLAlchemy 2.0 (async) ·
Alembic · aiohttp · pytest · Docker Compose.

---

## Содержание

- [Быстрый старт (Docker)](#быстрый-старт-docker)
- [API](#api)
- [Конфигурация](#конфигурация)
- [Локальный запуск без Docker](#локальный-запуск-без-docker)
- [Тесты](#тесты)
- [Структура проекта](#структура-проекта)
- [Design decisions](#design-decisions)

---

## Быстрый старт (Docker)

Требования: Docker и Docker Compose v2.

```bash
git clone https://github.com/armpetrosian/deribit-price-tracker.git
cd deribit-price-tracker
cp .env.example .env
docker compose up -d --build
```

Поднимаются пять контейнеров:

| Сервис          | Назначение                                                        |
|-----------------|-------------------------------------------------------------------|
| `db`            | PostgreSQL 16, данные хранятся в volume `postgres_data`             |
| `redis`         | брокер сообщений для Celery                                       |
| `api`           | применяет миграции (`alembic upgrade head`) и запускает FastAPI на `:8000` |
| `celery-beat`   | планировщик: раз в `FETCH_INTERVAL_SECONDS` ставит задачу сбора цен |
| `celery-worker` | выполняет задачу: запрос в Deribit → запись в БД                  |

Через минуту после старта в базе появятся первые записи:

```bash
docker compose logs -f celery-worker   # Saved btc_usd = 97000.12 at 1764690000
curl "http://localhost:8000/prices/latest?ticker=btc_usd"
```

Swagger UI: <http://localhost:8000/docs>, ReDoc: <http://localhost:8000/redoc>.

Остановка: `docker compose down` (с удалением данных: `docker compose down -v`).

---

## API

Все методы — `GET`, у каждого обязательный query-параметр `ticker` (`btc_usd` | `eth_usd`).
Без него или с неизвестным тикером API вернёт `422`.

Формат записи:

```json
{"ticker": "btc_usd", "price": 97123.45, "timestamp": 1764690000}
```

### `GET /prices` — все сохранённые данные по валюте

```bash
curl "http://localhost:8000/prices?ticker=btc_usd"
```

Возвращает массив записей, отсортированный по времени.

### `GET /prices/latest` — последняя цена валюты

```bash
curl "http://localhost:8000/prices/latest?ticker=eth_usd"
```

Возвращает одну запись. Если данных ещё нет — `404`.

### `GET /prices/by-date` — цены с фильтром по дате

| Параметр    | Обязательный | Описание                                         |
|-------------|--------------|--------------------------------------------------|
| `ticker`    | да           | `btc_usd` или `eth_usd`                          |
| `date_from` | нет          | начало периода, включительно                     |
| `date_to`   | нет          | конец периода, включительно                      |

Даты принимаются в ISO 8601 (`2026-12-01`, `2026-12-01T10:00:00+03:00`) или как UNIX timestamp
(`1764590400`). Дата без часового пояса считается UTC. Если `date_from > date_to` — `400`.

```bash
# за 1 декабря 2026 (UTC)
curl "http://localhost:8000/prices/by-date?ticker=btc_usd&date_from=2026-12-01T00:00:00&date_to=2026-12-01T23:59:59"

# всё начиная с указанного UNIX timestamp
curl "http://localhost:8000/prices/by-date?ticker=eth_usd&date_from=1764590400"
```

---

## Конфигурация

Все настройки задаются переменными окружения (или файлом `.env`), см. [.env.example](.env.example).

| Переменная                         | По умолчанию                      | Описание                          |
|------------------------------------|-----------------------------------|-----------------------------------|
| `POSTGRES_USER`                    | `postgres`                        | пользователь БД                   |
| `POSTGRES_PASSWORD`                | `postgres`                        | пароль БД                         |
| `POSTGRES_DB`                      | `deribit`                         | имя БД                            |
| `POSTGRES_HOST`                    | `localhost` (`db` в Docker)       | хост БД                           |
| `POSTGRES_PORT`                    | `5432`                            | порт БД                           |
| `REDIS_URL`                        | `redis://localhost:6379/0`        | брокер Celery                     |
| `DERIBIT_BASE_URL`                 | `https://www.deribit.com/api/v2`  | адрес API Deribit (для testnet: `https://test.deribit.com/api/v2`) |
| `DERIBIT_REQUEST_TIMEOUT_SECONDS`  | `10`                              | таймаут HTTP-запроса к Deribit    |
| `FETCH_INTERVAL_SECONDS`           | `60`                              | период сбора цен                  |

---

## Локальный запуск без Docker

Нужны Python 3.10+, запущенные PostgreSQL и Redis (их удобно поднять из compose:
`docker compose up -d db redis`).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
# в .env поменять хосты на localhost:
#   POSTGRES_HOST=localhost
#   REDIS_URL=redis://localhost:6379/0

alembic upgrade head
uvicorn app.main:create_app --factory --reload            # API
celery -A app.tasks.celery_app worker --loglevel=info     # в отдельном терминале
celery -A app.tasks.celery_app beat --loglevel=info       # в отдельном терминале
```

---

## Тесты

```bash
# в контейнере (ничего не нужно ставить локально)
docker compose run --rm --no-deps api pytest -v

# или локально
pytest -v
```

Тесты не требуют ни БД, ни сети:

- `test_deribit_client.py` — клиент Deribit с замоканным HTTP (`aioresponses`): успешный ответ,
  ошибка API, неожиданный формат ответа, сетевая ошибка, параллельный запрос нескольких тикеров;
- `test_price_collector.py` — сервис сбора: корректный тикер/цена/UNIX timestamp, при ошибке биржи ничего не пишется;
- `test_price_query_service.py` — бизнес-логика чтения: фильтрация по тикеру, последняя цена,
  диапазон дат, часовые пояса, некорректный диапазон;
- `test_api.py` — HTTP-слой: обязательность `ticker`, валидация, коды ответов, формат JSON.

Вместо БД используется `InMemoryPriceRepository` с тем же интерфейсом, что и `PriceRepository`.

---

## Структура проекта

```
app/
├── main.py                  # фабрика FastAPI-приложения (create_app)
├── core/
│   ├── config.py            # Settings (pydantic-settings)
│   └── tickers.py           # Enum поддерживаемых тикеров
├── clients/
│   └── deribit.py           # DeribitClient (aiohttp)
├── db/
│   ├── models.py            # ORM-модель Price
│   └── database.py          # Database: engine + сессии
├── repositories/
│   └── price.py             # PriceRepository — доступ к таблице prices
├── services/
│   ├── price_collector.py   # PriceCollectorService — сбор и сохранение цен
│   └── price_query.py       # PriceQueryService — чтение и фильтрация
├── api/
│   ├── dependencies.py      # DI: Database → Session → Repository → Service
│   ├── schemas.py           # Pydantic-схемы ответов
│   └── routes/prices.py     # эндпоинты /prices
└── tasks/
    ├── celery_app.py        # фабрика Celery + расписание beat
    └── prices.py            # задача prices.collect
migrations/                  # Alembic
tests/
```

Поток данных:

```
celery-beat ──(каждые 60 с)──▶ redis ──▶ celery-worker
                                           │ PriceCollectorService
                                           │   ├─ DeribitClient ──HTTP──▶ Deribit /public/get_index_price
                                           │   └─ PriceRepository ──────▶ PostgreSQL
client ──HTTP GET──▶ FastAPI ─▶ PriceQueryService ─▶ PriceRepository ─▶ PostgreSQL
```

---

## Design decisions

**Слоистая архитектура: client → service → repository.**
Каждый слой отвечает за одно: `DeribitClient` знает только про HTTP API биржи, `PriceRepository` —
только про SQL, сервисы содержат бизнес-логику и не знают ни про HTTP, ни про Celery, ни про FastAPI.
Роуты и Celery-задача — тонкие адаптеры, которые собирают зависимости и вызывают сервис.
Благодаря этому логику можно тестировать без БД и сети, а замена, например, Celery на другой
планировщик не затрагивает бизнес-код.

**Внедрение зависимостей вместо глобальных переменных.**
Зависимости передаются через конструкторы (`PriceCollectorService(client, repository, clock)`),
в FastAPI — через `Depends`. Настройки читаются один раз через `get_settings()` (с `lru_cache`).
FastAPI создаётся фабрикой `create_app()` и запускается `uvicorn --factory`, а `Database` живёт в
`app.state` в рамках lifespan. Единственный объект уровня модуля — `celery_app`: Celery CLI
(`celery -A ...`) требует импортируемый экземпляр приложения, но и он собирается фабрикой
`create_celery_app(settings)`.

**Время задаётся через инъекцию `clock`.**
`PriceCollectorService` получает функцию времени параметром (по умолчанию `time.time`), поэтому тест
проверяет точный timestamp без патчинга модулей.

**Один timestamp на весь сбор.**
Цены BTC и ETH запрашиваются параллельно (`asyncio.gather`) и записываются с одинаковым timestamp и
одним коммитом. Так снимки двух валют синхронны, а при ошибке хотя бы одного запроса в БД ничего не
попадает — нет «половинчатых» срезов.

**Индексная цена через `public/get_index_price`.**
Публичный метод, авторизация не нужна. Используется HTTP-вариант JSON-RPC, а не WebSocket: при
опросе раз в минуту держать постоянное соединение избыточно.

**aiohttp + `asyncio.run` внутри Celery-задачи.**
Celery-задачи синхронные, поэтому задача запускает свой event loop. Все ресурсы (HTTP-сессия, engine
БД) создаются и закрываются внутри одного запуска, а engine использует `NullPool`: соединения из
пула привязаны к event loop'у и не могут переиспользоваться между запусками.

**Надёжность периодической задачи.**
При ошибке Deribit задача повторяется до 3 раз с экспоненциальной задержкой. У задачи стоит
`expires` = интервал сбора: если worker был недоступен, устаревшие задачи не выполняются пачкой,
а просто пропускаются — цена «минуту назад» уже не нужна. Worker запущен с `--concurrency=1`:
нагрузка мизерная.

**Хранение данных.**
- `price` — `NUMERIC(20, 8)`, а не float: денежные значения хранятся без ошибок округления
  (в коде — `Decimal`). В JSON-ответе цена отдаётся числом, так удобнее клиентам.
- `timestamp` — `BIGINT` с UNIX-временем в секундах, как требует задание.
- Составной индекс `(ticker, timestamp)` покрывает все три запроса API: фильтр по тикеру,
  сортировку по времени и выборку по диапазону дат.
- Схема создаётся миграциями Alembic, а не `create_all()`: изменения схемы версионируются.

**Тикер как Enum.**
`Ticker` используется и клиентом, и API. FastAPI сам валидирует параметр и показывает допустимые
значения в Swagger. Чтобы добавить новую валюту, достаточно добавить значение в Enum.

**Фильтр по дате.**
`date_from`/`date_to` необязательные и включительные, поэтому одним методом можно запросить и
«с даты», и «до даты», и период. Принимаются и ISO 8601, и UNIX timestamp (стандартный парсинг
pydantic). Дата без часового пояса трактуется как UTC, чтобы результат не зависел от сервера.
Перевёрнутый диапазон — ошибка клиента (`400`), а не пустой ответ.

**Почему пять контейнеров, а не два.**
Celery нужен брокер (Redis), а beat и worker по рекомендации Celery запускаются отдельными
процессами: beat должен существовать в единственном экземпляре, а worker'ы можно масштабировать.
API, worker и beat используют один Docker-образ и отличаются только командой запуска.

**Ограничения и что можно улучшить.**
- `GET /prices` без пагинации: при сборе раз в минуту набирается около 525 тыс. записей на валюту
  в год. Для продакшена стоит добавить `limit`/`offset` или курсорную пагинацию.
- Интеграционные тесты репозитория на реальном PostgreSQL (например, через testcontainers).
- Метрики и алерты, если сбор цен перестал работать.
