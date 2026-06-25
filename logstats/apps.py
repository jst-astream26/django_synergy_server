from django.apps import AppConfig

class LogstatsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "logstats"

    def ready(self):
        import logstats.signals
