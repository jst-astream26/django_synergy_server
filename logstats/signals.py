from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import ShiftLog
from .tasks import close_shift_task
from .utils.shifts import get_shift_end_datetime

from logstats.models import PlantLog
from logstats.tasks import recalc_shift_kpis_task
from core.models import DriveData


#@receiver(post_save, sender=PlantLog)
#def update_shift_kpis(sender, instance, **kwargs):
#    recalc_shift_kpis_task.delay(instance.shift_log_id)

@receiver(post_save, sender=DriveData)
def update_kpis_from_drive(sender, instance, **kwargs):
    #shift = ShiftLog.get_current_shift()
    shift = ShiftLog.get_current_shift(
        plant=instance.wh_plant,
        section=instance.wh_section,
        sub_section=instance.wh_subsection1
    )
    if shift and not shift.is_locked:
        recalc_shift_kpis_task.delay(shift.id)

@receiver(post_save, sender=ShiftLog)
def schedule_shift_close(sender, instance, created, **kwargs):
    if not created:
        return

    if instance.is_locked:
        return

    shift_end = get_shift_end_datetime(instance.date, instance.shift)

    if shift_end <= timezone.now():
        close_shift_task.delay(instance.id)
    else:
        close_shift_task.apply_async(
            args=[instance.id],
            eta=shift_end
        )


#from django.db.models.signals import post_save
#from django.dispatch import receiver
#from logstats.models import ShiftLog
#from logstats.tasks import close_shift_task

#@receiver(post_save, sender=ShiftLog)
#def schedule_shift_close(sender, instance, created, **kwargs):
#    if created and instance.end_time:
#        close_shift_task.apply_async(
#            args=[instance.id],
#            eta=instance.end_time
#        )

