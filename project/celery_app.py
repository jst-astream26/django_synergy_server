from __future__ import absolute_import, unicode_literals
import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")

app = Celery("project")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# in your celery setup (project/celery.py or similar)
from celery.schedules import crontab

app.conf.beat_schedule = {
    'autolog-every-1min': {
        'task': 'core.tasks.autolog_check_and_create',
        'schedule': 60.0,  # run every 60 seconds
    },
}

