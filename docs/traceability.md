# Матрица трассируемости

Сокращения: D1 и D2 обозначают пользователей с командами и каталог маршрутов. D3 — прохождения и записи точек. Пути API даны относительно `/api/`.

## Функциональные требования и IDEF0

| Артефакт | Где описан | Где реализован |
| --- | --- | --- |
| A-0 / A0, квест целиком | IDEF0 A-0 и A0 | `frontend/src/main.jsx`, `backend/quest/` |
| A1, F02, каталог и карточки | IDEF0 A0, UC1 | `admin.py`, CRUD Route / Station / Task, карточки `/admin/quest/station/{id}/qr/` |
| A2, F04–F07 и F09, учёт прохождения | IDEF0 A0, UC2–UC4 | `services.py`, API start / scan / answer, интерфейс Challenge |
| A21, F04, старт | IDEF0 A2, UC2 | `start_run`, `POST routes/{id}/start/` |
| A22, F05, проверка QR | IDEF0 A2, UC2–UC3 | `unlock_station`, `POST routes/{id}/scan/` |
| A23, F06–F07, ответ и финиш | IDEF0 A2, UC2–UC4 | `submit_answer`, `POST routes/{id}/visits/{visit_id}/answer/` |
| A3, F08, рейтинг | IDEF0 A0, UC4 | `views.leaderboard`, `GET routes/{id}/leaderboard/`, Leaderboard |
| F01, регистрация и вход | Описание, UC2 | `SignUp`, `SignIn`, `sign_out`, AuthDialog |
| F03, просмотр маршрута | Описание, UC2 | `views.routes`, `views.route_detail`, StationList |

## ER-модель и хранилища DFD

| Артефакт | Где описан | Где реализован |
| --- | --- | --- |
| D1 · User | ER-1, DFD-1 | `django.contrib.auth.models.User`, `auth_user` |
| D1 · Team | ER-1, DFD-1 | `quest.models.Team`, `quest_team` |
| D2 · Route | ER-1, DFD-1 | `quest.models.Route`, `quest_route` |
| D2 · Station | ER-1, DFD-1 | `quest.models.Station`, `quest_station` |
| D2 · Task | ER-1, DFD-1 | `quest.models.Task`, `quest_task` |
| D3 · Run | ER-1, DFD-1 | `quest.models.Run`, `quest_run` |
| D3 · Visit | ER-1, DFD-1 | `quest.models.Visit`, `quest_visit` |

## Потоки DFD

| Поток | Где описан | Endpoint или хранилище |
| --- | --- | --- |
| Сессия команды, старт, QR, ответ | DFD-0, DFD-1 → 1 | `session/`, `auth/*`, `routes/{id}/start/`, `routes/{id}/scan/`, `routes/{id}/visits/{visit_id}/answer/` |
| Сессия, прогресс и итог | DFD-0, 1 → капитан | Ответы `auth/*`, `session/`, API старта, сканирования и ответа |
| Запросы маршрута и рейтинга, маршрут и рейтинг | DFD-0, 2 ↔ капитан/посетитель | `GET routes/`, `GET routes/{id}/`, `GET routes/{id}/leaderboard/` |
| Правки, запрос карточки и журнала, каталог, карточка и журнал | DFD-0, 3 ↔ организатор | Django Admin, `/admin/quest/station/{id}/qr/`, `/admin/quest/run/`, `/admin/quest/visit/` |
| Учётная запись, капитан и команда | 1 ↔ D1 | Чтение и запись `auth_user`, `quest_team` |
| Маршрут и задания, опубликованный каталог | D2 → 1 и 2 | Чтение `quest_route`, `quest_station`, `quest_task` |
| Изменения каталога, данные каталога | 3 ↔ D2 | CRUD каталога в Django Admin, чтение точки для QR |
| Старт, снимок и ответ, прогресс | 1 ↔ D3 | Запись и чтение Run / Visit в `services.py` |
| Итоги, журнал | D3 → 2 и 3 | `views.leaderboard`, `RunAdmin`, `VisitAdmin` |

## BPMN

| Задача | Где описана | Действие или реализация |
| --- | --- | --- |
| Запустить маршрут | BPMN-1, UC2 | Капитан подтверждает старт, `start_run` создаёт попытку |
| Считать QR-код | BPMN-1, UC2 | Капитан использует камеру или вводит напечатанный код |
| Проверить порядок и QR-код | BPMN-1, UC3 | `unlock_station` проверяет код первой незавершённой точки |
| Показать причину отказа | BPMN-1, UC3 | DRF отвечает 409, клиент показывает сообщение |
| Выбрать и отправить ответ | BPMN-1, UC2 | Капитан выбирает вариант в React |
| Сохранить ответ и начислить баллы | BPMN-1, UC2 | `submit_answer` записывает результат и общий счёт |
| Зафиксировать финиш и показать итог | BPMN-1, UC4 | `submit_answer` записывает `finished_at`, React показывает счёт и время |
