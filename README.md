# Голос пассажира — опросник КТЖ

Анкета о поездке в вагоне Stadler на казахском, русском и английском. Пассажир
открывает её по QR-коду вагона, ответы видны в панели аналитики. Интерфейс на
React, сервер на FastAPI, база — Postgres (Neon) на Vercel или файл SQLite
локально. Вагоны — в `backend/cars.json`: 64 вагона с инвентарным номером и
типом (файл «Новые коды 64 вагона для активации», 19.12.2026) и 52 прежних кода.
Сайт: https://ktz-opros.com, панель: https://ktz-opros.com/results.

## Структура

    frontend/             React-приложение (Vite)
      src/form/           анкета пассажира, тексты кнопок в text.js
      src/login/          экран входа
      src/results/        аналитика: тексты в text.js, расчёты в stats.js
      dist/               готовая сборка (на Vercel собирается заново)
    backend/
      server.py           FastAPI: адреса, заголовки защиты, раздача сборки
      answers.py          проверка ответов, выгрузка CSV
      store.py            база: Postgres по DATABASE_URL или SQLite
      auth.py             вход к результатам
      report.py           ежедневная сводка письмом (Resend)
      survey.json         вопросы и варианты на трёх языках (править здесь)
      cars.json           коды вагонов (у новых — инв. номер и тип)
      requirements.txt    версии Python-пакетов для локального запуска
      tests/              проверки
      tools/demo_data.py  вымышленные анкеты для показа аналитики
    pyproject.toml        зависимости и настройки для Vercel
    vercel.json           расписание сводки (Vercel Cron)
    .vercelignore         что не отправлять на Vercel
    Dockerfile            запуск в контейнере (необязательно)

## Адреса

| Адрес | Что делает |
|---|---|
| `/` | главная: как открыть анкету (QR, код с таблички, проводник), ссылка на railways.kz |
| `/<код вагона>`, `/opros/<код вагона>` | анкета; неизвестный код — главная с подсказкой |
| `/opros/static/…` | скрипты, стили, картинки, шрифт |
| `GET /opros/api/survey` | вопросы и проверенный код вагона |
| `POST /opros/api/answers` | принять анкету |
| `/opros/admin` | переход в панель (на `/results`) |
| `/login`, `/logout` | вход и выход |
| `/results`, `/api/results`, `/results.csv` | результаты и выгрузка, после входа; PDF — кнопкой в панели (печать браузера) |
| `GET/PUT /api/settings`, `POST /api/report/send` | адреса рассылки и проверочное письмо, после входа |
| `POST /api/results/purge` | удалить все анкеты, после входа и с `{"confirm": "УДАЛИТЬ ВСЕ ОТВЕТЫ"}` |
| `/api/cron/daily-report` | сводка за день; вызывает Vercel Cron с `CRON_SECRET` |

Адрес для QR-кодов: `https://<ваш домен>/<код вагона>`, например `/J22P`.

## Vercel

Проект подключается к Vercel как FastAPI-приложение: точка входа
`backend.server:app` и команда сборки интерфейса заданы в `pyproject.toml`.

1. База: в проекте Vercel — Storage → Create Database → Neon → подключить к
   проекту. Vercel сам добавит переменную `DATABASE_URL`. Таблицы создаются при
   первом запросе.
2. Переменная `RESULTS_PASSWORD` (Settings → Environment Variables) — пароль к
   панели, тип Sensitive.
3. Домен: Settings → Domains → добавить домен, затем в DNS у регистратора
   (Namecheap → Advanced DNS) прописать записи, которые покажет Vercel.
   Сертификат HTTPS Vercel выпускает сам.
4. После правок — новый деплой (`vercel --prod` из папки проекта или push в
   подключённый репозиторий).

На Vercel cookie входа всегда с флагом Secure, адрес клиента для защиты от
подбора пароля берётся из заголовка `X-Real-IP`.

## Ежедневная сводка

Каждый день в 15:00 UTC (20:00 Астаны) Vercel Cron вызывает `/api/cron/daily-report`.
На тарифе Hobby Vercel запускает задачу в течение этого часа, то есть между 20:00 и 21:00.
Сводка за день (по времени получения анкет) уходит на адреса из панели, раздел «Рассылка»;
за один день — одно письмо, даже если cron сработал дважды.

Письма отправляет Resend (resend.com). Нужны переменные `RESEND_API_KEY` и `REPORT_FROM`
(например, `Голос пассажира <report@ktz-opros.com>`; домен подтверждается в Resend
записями DNS в Namecheap). Без ключа панель показывает, что почта не подключена.

## Надёжность при слабой связи

- Анкета сохраняется в браузере как черновик до успешной отправки.
- Отправка повторяется до 4 раз с растущей паузой, каждая попытка — не дольше 20 секунд.
- У каждой анкеты свой код отправки (`sid`): повтор той же анкеты сервер не записывает второй раз.
- Таблицы создаются под блокировкой в базе: экземпляры, стартующие одновременно, не мешают друг другу.

## Локальный запуск

Если `frontend/dist` уже собран:

    uv run --env-file .env.local --with-requirements backend/requirements.txt backend/server.py

Анкета: http://127.0.0.1:8080/opros/E9Q3, результаты: http://127.0.0.1:8080/results
(логин `admin`, пароль — `RESULTS_PASSWORD` из `.env.local`; без него сервер
придумает пароль и напечатает его при запуске). Без `DATABASE_URL` ответы
пишутся в `backend/data/opros.db`.

Вход действует 8 часов; после 5 неверных паролей с одного адреса — пауза на минуту.

## Сборка интерфейса

Нужна после любой правки в `frontend/src` для локального запуска (Vercel
собирает сам). С Node.js 22: `cd frontend; npm ci; npm run build`.

Без Node.js, через Docker (PowerShell, из папки проекта):

    docker run --rm -v "${PWD}\frontend:/app" -v opros-node-modules:/app/node_modules -w /app node:22-alpine sh -c "npm ci && npm run build"

## Проверки

    uv run --with-requirements backend/requirements.txt python -m unittest discover -s backend/tests

С переменной `DATABASE_URL` те же проверки идут на Postgres (берите пустую
временную базу, не рабочую).

## Аналитика

`/results`: обзор (сводка, показатели, динамика по дням, главные проблемы),
рейтинг вагонов, сравнение маршрутов, ответы по вопросам, комментарии.
Язык панели (қаз / рус / eng) переключается в шапке, CSV выгружается на нём же.
Фильтры по периоду поездки, маршруту и вагону действуют и на CSV.
Что считается проблемой, задано в начале `frontend/src/results/stats.js`.
Комментарии пассажиров показываются на том языке, на котором написаны.

Показ на вымышленных данных (только локально, в файл `backend/data/demo.db`;
`DATABASE_URL` скрипт игнорирует):

    uv run backend/tools/demo_data.py             # создать заново
    uv run backend/tools/demo_data.py --add 200   # добавить к имеющимся
    PORT=8081 DEMO_DATA=1 DB_PATH=backend/data/demo.db uv run --env-file .env.local --with-requirements backend/requirements.txt backend/server.py

## Настройки

| Переменная | По умолчанию | Что делает |
|---|---|---|
| `RESULTS_PASSWORD` | случайный (печатается при локальном запуске) | пароль к результатам |
| `RESULTS_LOGIN` | `admin` | логин к результатам |
| `DATABASE_URL` | — | Postgres; без неё — SQLite в `DB_PATH` |
| `DB_PATH` | `backend/data/opros.db` | файл SQLite для локального запуска |
| `COOKIE_SECURE` | `0` (на Vercel всегда `1`) | cookie входа только по HTTPS |
| `TRUST_PROXY` | `0` (на Vercel всегда `1`) | брать адрес клиента из `X-Real-IP` |
| `CRON_SECRET` | — | секрет, с которым Vercel Cron вызывает сводку |
| `RESEND_API_KEY`, `REPORT_FROM` | — | отправка сводки через Resend |
| `SITE_URL` | `https://ktz-opros.com` | ссылка на панель в письме |
| `HOST`, `PORT` | `127.0.0.1`, `8080` | где слушает сервер при локальном запуске |
| `DEMO_DATA` | — | `1` — предупреждение о вымышленных данных на панели |

## Что сделано для защиты

- Ответы проверяются на сервере; анкета принимается только с настоящим кодом вагона.
- Вход по cookie (HttpOnly, SameSite=Strict); в базе хранится только хеш токена.
- Из CSV нельзя запустить формулу в Excel.
- Страница не подгружает ничего с чужих адресов (Content-Security-Policy).
- Страницы документации FastAPI (`/docs`) выключены.

## Что ещё стоит сделать

- Вычитка казахских и английских текстов.
- Защита от накрутки: один человек может отправить анкету много раз
  (например, правило ограничения частоты в Vercel Firewall на `/opros/api/answers`).
