### Запуск

```sh
cp .env.example .env
```

Підправити змінні середовища у .env (не комітиться)

```sh
docker compose up -d --build
```

Підіймає основну БД (db), тестову (db_test) та сервіс api
