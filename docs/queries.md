### Запит: Топ-10 користувачів за балансом з урахуванням отриманих бонусів

Бізнес-питання:
Хто входить до першої десятки найбагатших активних користувачів платформи, який у них ранг за балансом та скільки бонусів кожен із них активував?

SQL-запит (еквівалент SQLAlchemy):

```sql
SELECT 
    users.id AS user_id,
    users.tg_id,
    wallets.amount AS wallet_amount,
    COUNT(user_bonus_claims.bonus_id) AS bonuses_count,
    RANK() OVER (ORDER BY wallets.amount DESC) AS balance_rank
FROM users
JOIN wallets ON wallets.user_id = users.id
LEFT OUTER JOIN user_bonus_claims ON user_bonus_claims.user_id = users.id
WHERE users.banned_at IS NULL
GROUP BY users.id, wallets.amount
HAVING wallets.amount > 0
ORDER BY wallets.amount DESC
LIMIT 10;

```

Пояснення:

* `INNER JOIN` таблиць `users` та `wallets` для отримання поточного балансу користувача
* `LEFT OUTER JOIN` з таблицею `user_bonus_claims`, щоб врахувати користувачів, які ще не забирали жодного бонусу (`bonuses_count = 0`)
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


