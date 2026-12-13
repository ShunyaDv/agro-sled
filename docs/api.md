# Контракт Django REST Framework

Базовый адрес для React — `/api/`. Формат данных — JSON. Для запросов с телом задайте `Content-Type: application/json`. Браузер должен вызвать `GET /api/session/`, чтобы получить cookie `csrftoken`. Для POST передавайте `X-CSRFToken` из этой cookie и сессионную cookie. После входа Django обновляет CSRF-cookie.

| Метод и путь после `/api/` | Доступ | Тело / параметры | Результат |
| --- | --- | --- | --- |
| GET `session/` | Все | — | `{user: null}` или `{user: {username, organizer, team}}`, где `team` содержит `name` либо равен `null` |
| POST `auth/register/` | Все | `{username, password, team_name}` | 201, в ответе объект сессии |
| POST `auth/login/` | Все | `{username, password}` | 200, объект сессии |
| POST `auth/logout/` | Авторизованные | `{}` | 200, `{user: null}` |
| GET `routes/` | Все | — | Массив `{id, title, description, station_count}` |
| GET `routes/{route_id}/` | Публичный или капитан начатого маршрута | — | `{id, title, description, stations, run, ready}` |
| POST `routes/{route_id}/start/` | Капитан | `{}` | 201 при создании, 200 при повторном обращении. Объект `run` |
| POST `routes/{route_id}/scan/` | Капитан | `{"code":"UUID"}` | 200, обновлённый `run` |
| POST `routes/{route_id}/visits/{visit_id}/answer/` | Капитан своей команды | `{"option":0}` | 200, обновлённый `run`. Вариант — целое от 0 до 2 |
| GET `routes/{route_id}/leaderboard/` | Публичный или капитан начатого маршрута | `q` — поиск названия команды | Массив `{rank, team, score, duration_seconds}` |

## Представление состояния

До старта `run: null`, а `stations` содержит массив `{number, title, location, points}`. После старта `run` содержит `started_at`, `finished_at` (до финиша `null`), `duration_seconds`, `score`, `total_points`, `completed` и `stations`. Даты передаются в ISO 8601. Длительность отображается в целых секундах. Сортировка использует точность времени, сохранённую в базе.

Каждый элемент `run.stations` содержит `id, number, title, location, points, earned, status`. Статус принимает `locked`, `current` или `complete`. К открытой текущей точке API добавляет `question` и `options`. У пройденной точки `correct` — булево значение правильности результата, а `explanation` — пояснение организатора. UUID точек и индекс правильного варианта в этих ответах отсутствуют.

## Ошибки

| Статус | Пример |
| --- | --- |
| 400 | Неверный формат UUID, пароль не прошёл валидацию или вариант вне диапазона |
| 403 | Нет сессии, прав капитана или CSRF-токена. Django может вернуть HTML для ошибки CSRF на входе или регистрации |
| 404 | Маршрут недоступен или запись принадлежит другой команде |
| 409 | Команда ещё не стартовала, точка вне очереди, маршрут не готов, название уже занято или ответ уже принят |
| 429 | Превышена частота запросов входа или регистрации |

Ошибки DRF возвращают `{"detail":"Сообщение"}` либо словарь полей и списков сообщений. QR-карточки и управление каталогом доступны через `/admin/` с правами Django. Карточка содержит ссылку вида `/scan/{uuid}?route={route_id}`.
