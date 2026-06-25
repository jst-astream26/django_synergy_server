import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(**file**).resolve().parent.parent

# ------------------------------------

# ENVIRONMENT

# ------------------------------------

load_dotenv(BASE_DIR / ".env")

# ------------------------------------

# SECURITY

# ------------------------------------

SECRET_KEY = os.getenv(
"SECRET_KEY"
)

DEBUG = os.getenv(
"DEBUG",
"True"
).lower() == "true"

ALLOWED_HOSTS = [
x.strip()
for x in os.getenv(
"ALLOWED_HOSTS",
"127.0.0.1,localhost"
).split(",")
]

SENSOR_API_BASE_URL = os.getenv(
"SENSOR_API_BASE_URL",
"http://127.0.0.1:8050"
)

# ------------------------------------

# REDIS

# ------------------------------------

REDIS_HOST = os.getenv(
"REDIS_HOST",
"127.0.0.1"
)

REDIS_PORT = int(
os.getenv(
"REDIS_PORT",
"6379"
)
)

CHANNEL_LAYERS = {
"default": {
"BACKEND":
"channels_redis.core.RedisChannelLayer",

```
    "CONFIG": {
        "hosts": [
            (
                REDIS_HOST,
                REDIS_PORT
            )
        ],

        "capacity": 5000,

        "expiry": 10,
    },
},
```

}

CELERY_BROKER_URL = (
f"redis://{REDIS_HOST}:{REDIS_PORT}/0"
)

CELERY_RESULT_BACKEND = (
f"redis://{REDIS_HOST}:{REDIS_PORT}/1"
)

# ------------------------------------

# DATABASE

# ------------------------------------

DATABASES = {
"default": {

```
    "ENGINE":
    "django.db.backends.postgresql",

    "NAME":
    os.getenv(
        "DB_NAME"
    ),

    "USER":
    os.getenv(
        "DB_USER"
    ),

    "PASSWORD":
    os.getenv(
        "DB_PASS"
    ),

    "HOST":
    os.getenv(
        "DB_HOST",
        "localhost"
    ),

    "PORT":
    os.getenv(
        "DB_PORT",
        "5432"
    ),
}
```

}

# ------------------------------------

# STATIC

# ------------------------------------

STATIC_URL = "/static/"

STATICFILES_DIRS = [
BASE_DIR / "static"
]

STATIC_ROOT = (
BASE_DIR
/ "staticfiles"
)

# ------------------------------------

# MEDIA

# ------------------------------------

MEDIA_URL = "/media/"

MEDIA_ROOT = (
BASE_DIR
/ "media"
)

# ------------------------------------

# LOGS

# ------------------------------------

LOG_DIR = (
BASE_DIR
/ "logs"
)

os.makedirs(
LOG_DIR,
exist_ok=True
)
