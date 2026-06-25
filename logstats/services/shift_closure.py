from django.utils import timezone
from logstats.models import ShiftLog, PlantLog, AssetState

def close_shift_and_children(shift):
    shift_end = get_shift_end_datetime(shift.date, shift.shift)

    PlantLog.objects.filter(
        shift_log=shift,
        end_time__isnull=True
    ).update(end_time=shift_end)

    AssetState.objects.filter(
        shift_log=shift,
        end_time__isnull=True
    ).update(end_time=shift_end)

    #shift.is_closed = True
    shift.is_locked = True
    shift.locked_at = shift_end
    shift.save()


#def close_shift_and_children(shift):
#    now = timezone.now()

#    # Close plant logs
#    shift.plantlog_set.filter(end_time__isnull=True).update(end_time=now)

#    # Close events
#    shift.event_set.filter(end_time__isnull=True).update(end_time=now)

#    # Close asset states
#    shift.assetstate_set.filter(end_time__isnull=True).update(end_time=now)

#    # Close department activities
#    shift.departmentactivity_set.filter(end_time__isnull=True).update(end_time=now)

#    shift.is_closed = True
#    shift.closed_at = now
#    shift.save(update_fields=["is_closed", "closed_at"])

