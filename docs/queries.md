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
