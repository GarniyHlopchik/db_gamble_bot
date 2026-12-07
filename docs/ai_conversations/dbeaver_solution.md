**DBeaver — це програма для роботи з базами даних**, яку встановлюєш на Windows. Вона підключається до PostgreSQL і дає графічний інтерфейс для перегляду таблиць, даних та виконання SQL. Безкоштовної версії **Community** для твого проєкту достатньо. [Офіційний репозиторій](https://github.com/dbeaver/dbeaver).

Тобто «створити DBeaver» не потрібно: **встановлюєш програму і створюєш у ній підключення до вже запущеної БД**.

У твоєму випадку підключення виглядатиме так:

```text
DBeaver на Windows
        │
        │ localhost:5432
        ▼
PostgreSQL у Docker
```

**1. Встанови DBeaver**

Завантаж **Windows Installer** зі [сторінки DBeaver Community](https://dbeaver.io/download/) і запусти інсталятор. Можна залишити стандартні налаштування; Java входить до комплекту. [Інструкція встановлення](https://github.com/dbeaver/dbeaver/wiki/Installation).

**2. Переконайся, що PostgreSQL запущений**

У терміналі в директорії проєкту:

```powershell
docker compose ps
```

Сервіс `db` має бути запущений. Якщо він зупинений:

```powershell
docker compose up -d db
```

Для прямого підключення DBeaver достатньо запущеної БД; API для цього не потрібен.

**3. Створи підключення**

У DBeaver вибери **Database → New Database Connection → PostgreSQL → Next**.

Заповни поля значеннями з твого Compose:

| Поле | Значення за замовчуванням |
|---|---|
| Host | `localhost` |
| Port | `5432` |
| Database | `app_db` |
| Username | `app_user` |
| Password | `app_password` |

Якщо ти змінив відповідні змінні в `.env`, введи свої значення.

Натисни **Test Connection**. Під час першого підключення програма може запропонувати завантажити драйвер PostgreSQL — натисни **Download**. Після успішної перевірки натисни **Finish**. [Про підключення PostgreSQL](https://dbeaver.com/docs/dbeaver/Database-driver-PostgreSQL/).

Адреса тут саме `localhost`: DBeaver працює на Windows і використовує порт, який Docker відкрив на комп’ютері. Ім’я `db` використовується для підключень усередині мережі Docker.

**4. Переглянь структуру**

У лівій панелі **Database Navigator** розгорни приблизно такий шлях:

```text
Твоє підключення
└── Databases
    └── app_db
        └── Schemas
            └── public
                └── Tables
```

Подвійний клік по таблиці відкриває її редактор:

- **Properties / Columns** — колонки, типи, обов’язковість полів і значення за замовчуванням.
- **Constraints / Foreign Keys / Indexes** — первинні ключі, обмеження, зв’язки та індекси.
- **Data** — записи таблиці.
- **DDL** — SQL, який описує її структуру.

Для візуального аналізу відкрий **ER Diagram** у редакторі схеми чи таблиці. На діаграмі видно таблиці та зв’язки, оголошені через зовнішні ключі. Якщо зв’язок існує лише в логіці Python, автоматично з БД він не з’явиться. [Про ER-діаграми](https://dbeaver.com/docs/dbeaver/ER-Diagrams/).

**5. Виконуй SQL за потреби**

Правий клік на підключенні → **SQL Editor → New SQL Script**. Наприклад, цей запит покаже колонки всіх таблиць у `public`:

```sql
SELECT
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
```

Виконати поточний запит можна через **Ctrl+Enter**.

Для тестової БД створи друге підключення з портом `5433`, базою `app_test_db` та обліковими даними тестової БД із `.env`. Назви підключення, наприклад, `Gamble — local` і `Gamble — test`, щоб легко розрізняти їх.