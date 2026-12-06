"""PythonAnywhere: put this file and WaddyBotPlus.py in your home folder.
Create a Manual configuration web app (Python 3.10+). In Bash run:
python3.10 ~/waddy_web.py
Use the WSGI lines printed by setup, save and Reload. Stop other pollers first.
Run again to change admin ID. Keep ~/.waddy-config.json private.
"""
from pathlib import Path
import os, json, secrets, hmac, re, sys
from getpass import getpass

home = Path.home()
cfg = home / '.waddy-config.json'
settings = json.loads(cfg.read_text()) if cfg.exists() else {}

if __name__ == '__main__':
    host = input('Web tab hostname (example: username.pythonanywhere.com): ').strip().lower()
    if not re.fullmatch(r'[a-z0-9-]+(?:\.eu)?\.pythonanywhere\.com', host):
        sys.exit('Enter the hostname only.')
    token = getpass('BotFather token (blank keeps saved token): ').strip() or settings.get('token')
    admin = input('Your numeric Telegram ID (blank for /id only): ').strip() or '0'
    if not token or not admin.isdecimal():
        sys.exit('Check token and admin ID.')
    settings = dict(token=token, admin=admin, secret=settings.get('secret') or secrets.token_hex(32))

os.environ.update(BOT_TOKEN=settings['token'], ADMIN_ID=settings['admin'], DB_PATH=str(home/'waddy.db'))
import WaddyBotPlus as bot

if __name__ == '__main__':
    try:
        name = bot.api('getMe')['username']
        print('Bot @' + name)
        if input('Register webhook here? Type yes: ').strip() != 'yes':
            sys.exit('Cancelled')
        with os.fdopen(os.open(cfg, os.O_CREAT|os.O_TRUNC|os.O_WRONLY, 0o600), 'w') as f:
            json.dump(settings, f)
        if not bot.api('setWebhook', url='https://'+host+'/telegram', secret_token=settings['secret'],
                       max_connections=1, allowed_updates=['message','callback_query']):
            sys.exit('Webhook registration failed')
    except Exception:
        sys.exit('Check token and Telegram connectivity, then retry.')
    print('Replace WSGI file contents with these lines, then save and Reload:')
    print('import sys\nsys.path.insert(0, '+repr(str(home))+')\nfrom waddy_web import application')

def application(env, start):
    def reply(status, body=b''):
        start(status, [('Content-Type','text/plain')])
        return [body]
    if env.get('PATH_INFO') == '/':
        return reply('200 OK', b'Waddy web app ready')
    if env.get('PATH_INFO') != '/telegram' or env.get('REQUEST_METHOD') != 'POST':
        return reply('404 Not Found')
    if not hmac.compare_digest(env.get('HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN','').encode(), settings['secret'].encode()):
        return reply('403 Forbidden')
    try:
        n = int(env.get('CONTENT_LENGTH') or 0)
        if not 0 < n <= 1048576:
            return reply('400 Bad Request')
        update = json.loads(env['wsgi.input'].read(n))
        key = 'seen:' + str(int(update['update_id']))
    except (ValueError, KeyError, TypeError):
        return reply('400 Bad Request')
    try:
        if not bot.get(key):
            bot.handle(update)
            bot.put(key, 1)
        return reply('200 OK', b'ok')
    except Exception:
        return reply('503 Service Unavailable')
