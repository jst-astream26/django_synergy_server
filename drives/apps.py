###❌ OPTION A (NOT recommended)

###Keep poller in apps.py

###Problems:

###Runs inside web server

###Threads die on reload

###Bad for scaling

###Breaks with multiple Daphne workers

from django.apps import AppConfig

class DrivesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "drives"

#    def ready(self):
#        from .poller import start_plc_poller
#        start_plc_poller()
#        import drives.signals

##class PlcappConfig(AppConfig):
##    default_auto_field = 'django.db.models.BigAutoField'
##    name = 'plcapp'

##    def ready(self):
##        from .poller import start_plc_poller
##        start_plc_poller()

