# signals.py

from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import PlcTag
#from .tasks import create_sensor_reading_task


##@receiver(post_save, sender=PlcTag)
##def trigger_sensor_reading_creation(sender, instance, **kwargs):
##    #"""
##    #Signal triggered after every PlcTag save to enqueue a Celery task.
##    #"""
##    # Always trigger you want timestamped logging for every save
##    create_sensor_reading_task.delay(instance.pk)
