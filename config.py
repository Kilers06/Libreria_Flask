import os
from dotenv import load_dotenv

load_dotenv()


def boolean(nombre, defecto=False):
    return os.getenv(nombre, str(defecto)).lower() in ('true', '1', 'yes')


class Config:
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY')
    KEYDB_URL = os.getenv('KEYDB_URL', 'redis://localhost:6379/0')
    CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/1')
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', '587'))
    MAIL_USERNAME = os.getenv('MAIL_USERNAME') or None
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD') or None
    MAIL_USE_TLS = boolean('MAIL_USE_TLS', True)
    MAIL_USE_SSL = boolean('MAIL_USE_SSL')
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER') or MAIL_USERNAME
    MAIL_RECIPIENT = os.getenv('MAIL_RECIPIENT') or None
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = boolean('SESSION_COOKIE_SECURE')
