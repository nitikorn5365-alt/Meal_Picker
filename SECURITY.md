# Security

## Secrets

- Never upload `.env` or paste its contents into chat, screenshots, issues, or logs.
- Store `DISCORD_TOKEN` in the hosting provider's secret/environment-variable settings.
- `GOOGLE_API_KEY` and `GOOGLE_CX` are optional and must also be stored as secrets.
- Run `python -m scripts.check_deploy` before every upload.

## Rotate the current Discord token

The previous token must be treated as exposed.

1. Open Discord Developer Portal.
2. Select the Meal Picker application.
3. Open **Bot** and choose **Reset Token**.
4. Put the new token only in the server's `DISCORD_TOKEN` secret.
5. Restart the bot and remove the old token from every local note or backup.

If a secret was committed to Git, removing it in a later commit is not enough. Rotate it and clean the repository history before publishing.
