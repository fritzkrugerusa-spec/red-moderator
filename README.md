# Discord Moderation Bot

Initial implementation of a multi-guild moderation bot with a MySQL primary
database, SQLite fallback, hierarchical moderator roles, red embeds, and a
future game-server synchronization layer.

## Local checks

Use the bundled Python runtime if system Python is unavailable:

```powershell
& "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m unittest discover -s tests -v
```

Do not put a real Discord token or database password in the repository.

On first successful startup the bot creates the category `Модерация • Логи`
and the channels `logs-warn`, `logs-mute`, `logs-unmute`, `logs-ban`,
`logs-unban`, `logs-user`, `logs-clear`, and `logs-technical` in each guild it
can manage. Existing channels with those names are reused.

## Render и мониторинг

Render должен использовать **Web Service**, чтобы внешний мониторинг мог обращаться к HTTP-адресу:

```text
Build:  pip install -r requirements.txt
Start:  python -m bot.main --sync
Health: /health
```

Бот слушает порт из `PORT` и отвечает на `GET /health` статусом `200`. Render выдаст HTTPS-адрес вида `https://<service>.onrender.com/health`; его можно указать в UptimeRobot или другом мониторинге.

Команды игровой интеграции (`givecoins`, `link`, `unlink`, `sync_player`) пока используют состояние процесса до получения точной схемы игровых таблиц MySQL. Модерационные предупреждения и наказания сохраняются через MySQL с SQLite fallback.
