from celery import shared_task
from logstats.models import ShiftLog
from logstats.services.shift_closure import close_shift_and_children
from logstats.services.shift_kpis import recalculate_shift_kpis


@shared_task(bind=True, autoretry_for=(Exception,), retry_kwargs={"max_retries": 3})
def recalc_shift_kpis_task(self, shift_id):
    shift = ShiftLog.objects.get(id=shift_id)
    recalculate_shift_kpis(shift)

@shared_task(bind=True, autoretry_for=(Exception,), retry_kwargs={"max_retries": 3})
def close_shift_task(self, shift_id):
    shift = ShiftLog.objects.get(id=shift_id, is_locked=False)
    close_shift_and_children(shift)

