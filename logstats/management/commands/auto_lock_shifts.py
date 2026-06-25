# plantlog/management/commands/auto_lock_shifts.py

##To check existing cron jobs for your current user, run: crontab -l
##Check If Cron Service Is Running: sudo systemctl status cron
###Edit crontab: crontab -e

##########################.........For every 10 minutes........#################
###*/10 * * * * /home/ashish/django_projects/dj_synergy_project/env/bin/python \
###/home/ashish/django_projects/dj_synergy_project/manage.py auto_lock_shifts \
###>> /home/ashish/django_projects/dj_synergy_project/logs/auto_lock.log 2>&1

##Enter Insert Mode (to edit) in VIM
##Press: i
##You’ll see -- INSERT -- at the bottom.
##Now you can edit normally.
##Press Esc to exit insert mode
##type :wq and press enter to save and exit
##type :q and press enter to exit without save 


from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from your_app.models import ShiftLog


class Command(BaseCommand):
    help = "Ensure current shifts for all plant combinations and auto-lock old shifts"

    def handle(self, *args, **kwargs):
        now = timezone.localtime()

        # -------------------------------------------------
        # 1️⃣ Ensure current shift for ALL plant combinations
        # -------------------------------------------------

        combinations = (
            ShiftLog.objects
            .values_list("plant", "section", "sub_section")
            .distinct()
        )

        for plant, section, sub_section in combinations:
            try:
                shift = ShiftLog.get_current_shift(
                    plant=plant,
                    section=section,
                    sub_section=sub_section,
                    now=now
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        f"[ENSURE] Shift ensured for {plant}-{section}-{sub_section}"
                    )
                )

            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(
                        f"[ERROR] {plant}-{section}-{sub_section}: {e}"
                    )
                )

        # -------------------------------------------------
        # 2️⃣ Auto-lock shifts older than 48 hours
        # -------------------------------------------------

        threshold = now - timedelta(hours=48)

        shifts_to_lock = ShiftLog.objects.filter(
            is_locked=False,
            end_time__lte=threshold
        )

        for shift in shifts_to_lock:
            shift.calculate_kpis_from_logs()
            shift.is_locked = True
            shift.locked_at = now
            shift.save()

            self.stdout.write(
                self.style.WARNING(
                    f"[AUTO-LOCK] Shift {shift.id} locked"
                )
            )





#from django.core.management.base import BaseCommand
#from django.utils import timezone
#from datetime import timedelta
#from logstats.models import ShiftLog

#class Command(BaseCommand):
#    help = "Automatically locks shifts older than 48 hours"

#    def handle(self, *args, **kwargs):
#        now = timezone.now()
#        threshold = now - timedelta(hours=48)

#        shifts_to_lock = ShiftLog.objects.filter(
#            is_locked=False,
#            date__lte=threshold.date()
#        )

#        for shift in shifts_to_lock:
#            shift.is_locked = True
#            shift.locked_at = now
#            shift.supervisor = None  # optional, system auto-lock
#            shift.save()
#            self.stdout.write(f"[AUTO-LOCK] Shift {shift.id} locked")

