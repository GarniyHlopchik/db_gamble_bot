### Запит: Топ-10 користувачів за балансом з урахуванням отриманих бонусів

Бізнес-питання:
Хто входить до першої десятки найбагатших активних користувачів платформи, який у них ранг за балансом та скільки бонусів кожен із них активував?

SQL-запит (еквівалент SQLAlchemy):

```sql
SELECT 
    users.id AS user_id,
    users.tg_id,
    wallets.amount AS wallet_amount,
    COUNT(user_bonus_claim.bonus_id) AS bonuses_count,
    RANK() OVER (ORDER BY wallets.amount DESC) AS balance_rank
FROM users
JOIN wallets ON wallets.user_id = users.id
LEFT OUTER JOIN user_bonus_claim ON user_bonus_claim.user_id = users.id
WHERE users.banned_at IS NULL
GROUP BY users.id, wallets.amount
HAVING wallets.amount > 0
ORDER BY wallets.amount DESC
LIMIT 10;

```

Пояснення:

* `INNER JOIN` таблиць `users` та `wallets` для отримання поточного балансу користувача
* `LEFT OUTER JOIN` з таблицею `user_bonus_claim`, щоб врахувати користувачів, які ще не забирали жодного бонусу (`bonuses_count = 0`)
* Фільтрація через `WHERE` для виключення заблокованих користувачів (`banned_at IS NULL`)
* Групування за `users.id` та `wallets.amount` для коректного підрахунку кількості бонусів (`COUNT`)
* Фільтрація груп через `HAVING`, щоб відсіяти користувачів із нульовим балансом (`amount > 0`)
* Обчислення рангу користувача за спаданням балансу за допомогою віконної функції `RANK() OVER (...)` (користувачі з однаковим балансом отримають однакове місце)
* Сортування за спаданням балансу та обмеження вибірки першими 10 записами (`LIMIT 10`)

Приклад виводу:

| user_id | tg_id | wallet_amount | bonuses_count | balance_rank |
| --- | --- | --- | --- | --- |
| 42 | 519283746 | 150000 | 5 | 1 |
| 17 | 892341209 | 95400 | 3 | 2 |
| 105 | 341298765 | 95400 | 0 | 2 |
| 8 | 774123901 | 62150 | 4 | 4 |
| ... |  |  |  |  |

*(Примітка щодо оптимізації: умову `Wallet.amount > 0` краще перенести з `HAVING` у `WHERE`, оскільки `wallets.amount` не є результатом агрегації — це дозволить базі даних відфільтрувати рядки ще до етапу групування).*

### Запит: Усі відкриті ігри разом із їхніми правилами

Бізнес-питання:
Які ігрові сесії зараз відкриті, які правила їх визначають і які обмеження та коефіцієнт виплати застосовуються до кожної гри?

SQL-запит (еквівалент SQLAlchemy):

```sql
SELECT
    games.id AS game_id,
    games.created_at,
    game_rules.id AS rules_id,
    game_rules.name AS rules_name,
    game_rules.description,
    game_rules.gen_number,
    game_rules.min_stake,
    game_rules.max_stake,
    game_rules.multiplier
FROM games
INNER JOIN game_rules ON game_rules.id = games.rules_id
WHERE games.is_settled = FALSE
ORDER BY games.created_at DESC, games.id DESC;
```

Пояснення:

* `INNER JOIN` таблиць `games` та `game_rules` пов'язує кожну ігрову сесію з набором правил, за якими вона працює
* Фільтрація через `WHERE games.is_settled = FALSE` залишає тільки відкриті ігри, які ще не завершені
* Вибірка включає ідентифікатор та час створення гри, а також назву й повний набір параметрів правил
* Сортування спочатку за часом створення від нових до старих, а потім за ідентифікатором гри забезпечує передбачуваний порядок записів

Приклад виводу:

| game_id | created_at | rules_id | rules_name | description | gen_number | min_stake | max_stake | multiplier |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | 2026-12-15 10:50:00+02 | 2 | Coin flip | Guess the result of the d6 dice roll | 6 | 100 | 10000 | 5.50 |
| 127 | 2026-12-15 10:35:00+02 | 1 | Classic 3 | Guess the coinflip result | 2 | 50 | 5000 | 2.00 |
| ... |  |  |  |  |  |  |  |  |

### Запит: Активні бонуси

Бізнес-питання:
Які бонусні події зараз активні, скільки монет вони дають і коли завершуються?

SQL:

```sql
SELECT bonuses.*
FROM bonuses
WHERE bonuses.deleted_at IS NULL
    AND bonuses.starts_at <= NOW()
    AND bonuses.ends_at > NOW()
ORDER BY bonuses.ends_at, bonuses.id;
```

Пояснення:

* `deleted_at IS NULL` виключає м'яко видалені бонуси
* Умови для `starts_at` та `ends_at` залишають бонуси, період дії яких охоплює поточний час: початок включено, кінець — ні
* Сортування за `ends_at` показує першими бонуси, які завершуються раніше; `id` визначає порядок за однакового часу завершення

Приклад виводу (для поточного часу `2026-12-15 12:00:00+02`):

| id | name | amount | description | starts_at | ends_at | deleted_at |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Щоденний подарунок | 100 | Монети для гри | 2026-12-15 00:00:00+02 | 2026-12-16 00:00:00+02 | NULL |
| 2 | Зимова подія | 500 | Святковий бонус | 2026-12-10 00:00:00+02 | 2026-12-31 00:00:00+02 | NULL |

### Запит: Отримані бонуси користувача

Бізнес-питання:
Які бонуси вже отримав конкретний користувач і який розмір винагороди кожного з них?

SQL-запит:

```sql
SELECT bonuses.*
FROM bonuses
INNER JOIN user_bonus_claim ON user_bonus_claim.bonus_id = bonuses.id
WHERE user_bonus_claim.user_id = :user_id
    AND bonuses.deleted_at IS NULL
ORDER BY bonuses.starts_at DESC, bonuses.id DESC;
```

Пояснення:

* `:user_id` — параметр із внутрішнім ідентифікатором користувача (`users.id`), а не Telegram ID
* `INNER JOIN` з `user_bonus_claim` залишає лише бонуси, для яких зафіксовано отримання цим користувачем
* Фільтрація виключає лише м'яко видалені бонуси

Приклад виводу (для `user_id = 42`):

| id | name | amount | description | starts_at | ends_at | deleted_at |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Щоденний подарунок | 100 | Монети для гри | 2026-12-15 00:00:00+02 | 2026-12-16 00:00:00+02 | NULL |
| 2 | Зимова подія | 500 | Святковий бонус | 2026-12-10 00:00:00+02 | 2026-12-31 00:00:00+02 | NULL |

### Запит: Рейтинг популярності бонусів

Бізнес-питання:
Які бонуси отримали найбільше користувачів серед подій із заданою мінімальною кількістю отримань?

SQL-запит:

```sql
WITH bonus_stats AS (
    SELECT
        bonuses.id,
        bonuses.name,
        COUNT(user_bonus_claim.user_id) AS claims_count
    FROM bonuses
    LEFT OUTER JOIN user_bonus_claim ON user_bonus_claim.bonus_id = bonuses.id
    WHERE bonuses.deleted_at IS NULL
    GROUP BY bonuses.id, bonuses.name
    HAVING COUNT(user_bonus_claim.user_id) >= :min_claims
)
SELECT
    bonus_stats.*,
    DENSE_RANK() OVER (ORDER BY bonus_stats.claims_count DESC) AS popularity_rank
FROM bonus_stats
ORDER BY popularity_rank, bonus_stats.id;
```

Пояснення:

* `:min_claims` — невід'ємний параметр мінімальної кількості отримань (у сервісі за замовчуванням `0`)
* CTE `bonus_stats` обчислює кількість отримань кожного бонусу, який не було м'яко видалено
* `LEFT OUTER JOIN` зберігає бонуси без отримань, а `COUNT(user_bonus_claim.user_id)` повертає для них `0`
* Сортування за рангом та `id` забезпечує передбачуваний порядок

Приклад виводу (для `min_claims = 0`):

| id | name | claims_count | popularity_rank |
| --- | --- | --- | --- |
| 2 | Зимова подія | 25 | 1 |
| 1 | Щоденний подарунок | 10 | 2 |
| 3 | Подарунок вихідного дня | 10 | 2 |
| 4 | Нова подія | 0 | 3 |


