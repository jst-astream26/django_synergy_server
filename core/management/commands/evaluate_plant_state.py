import fcntl
from datetime import timedelta
import logging

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction

from core.models import DriveData, PlcDevice
from logstats.models import PlantLog, AssetState, Event, CauseChoice, DepartmentActivity, ShiftLog

from django.conf import settings
from pathlib import Path

from django.db import IntegrityError, transaction

from django.db import models

STOP_CONFIRMATION_MINUTES = 10
#LOCK_FILE_PATH = "/tmp/evaluate_plant_state.lock"
#LOCK_FILE_PATH = BASE_DIR / "logs" / "evaluate_plant_state.lock"
LOCK_FILE_PATH = Path(settings.BASE_DIR) / "logs" / "evaluate_plant_state.lock"

logger = logging.getLogger("cron.evaluate")

section_ = "CRUSHING_PLANT"
plant_ = "KIOM"

def is_shift_boundary(now):
    return now.hour in (6, 14, 22) and now.minute == 0


class Command(BaseCommand):
    help = "Evaluates plant state and generates PlantLog"

    def handle(self, *args, **options):
        now = timezone.localtime()
        logger.info("CRON START: evaluate_plant_state")

        LOCK_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)

        with open(LOCK_FILE_PATH, "w") as lock_file:
            try:
                fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                logger.warning("CRON SKIPPED: Previous job still running")
                return

            try:
                with transaction.atomic():
                    self._evaluate()

                if is_shift_boundary(now):
                    self._aggregate_shift_kpis(now)

                logger.info("CRON SUCCESS: evaluate_plant_state")

            except Exception:
                logger.exception("CRON FAILED: evaluate_plant_state")
                raise

            finally:
                fcntl.flock(lock_file, fcntl.LOCK_UN)

    def _evaluate(self):
        now = timezone.now()
        debounce = timedelta(minutes=(STOP_CONFIRMATION_MINUTES*0.5))

        # =====================================================
        # 0. PLC-BASED FAULT DETECTION (AUTHORITATIVE)
        # =====================================================
        faulty_plcs = PlcDevice.objects.exclude(plc_status="normal")

        for plc in faulty_plcs:
            if not plc.fault_detected_at:
                continue

            if now - plc.fault_detected_at < debounce:
                continue

            event_code = f"plc_{plc.plc_status}"
            plc_event, _ = Event.objects.get_or_create(
                plc=plc,
                drive=None,
                event_type="plc_error"
            )

            ##section_ = getattr(plc, "section", None) or "CRUSHING_PLANT"
            ##plant_ = getattr(plc, "plant", None) or "KIOM"

            #breakdown_state, _ = AssetState.objects.get_or_create(
            #    state="breakdown"
            #)

            # Map PLC status → AssetState.state
            state_map = {
                "fault": "plc_fault",
                "no_signal": "plc_no_signal",
                "not_connected": "plc_no_signal",
            }

            new_state = state_map.get(plc.plc_status)
            if not new_state:
                continue

            # 🔹 Close previous open state
            prev_state = AssetState.objects.filter(
                plc=plc,
                end_time__isnull=True
            ).last()

            if prev_state and prev_state.state == new_state:
                # already in correct state → idempotent
                continue

            if prev_state:
                prev_state.end_time = now
                prev_state.save(update_fields=["end_time"])

            fault_time = plc.fault_detected_at
            if timezone.is_naive(fault_time):
                fault_time = timezone.make_aware(fault_time, timezone.get_current_timezone())

            # 🔹 Open new AssetState
            AssetState.objects.create(
                plc=plc,
                state=new_state,
                start_time=fault_time,
            )

            open_state = AssetState.objects.filter(
                plc=plc,
                end_time__isnull=True
            ).last()

            if open_state and not PlantLog.objects.filter(
                asset_state=open_state
            ).exists():

                shift = ShiftLog.get_current_shift(plant_, section_, now)

                PlantLog.objects.create(
                    shift_log=shift,
                    #plc=plc,
                    asset_state=open_state,
                    event=plc_event,
                    start_time=open_state.start_time,
                    cause=CauseChoice.objects.filter(
                        plc=plc,
                        error_code=plc.plc_status
                    ).first(),
                    remarks=f"PLC {plc.plc_name} status: {plc.plc_status}"
                )

            self.stdout.write(
                f"[PLC EVENT] {plc.plc_name} → {plc.plc_status}"
            )

        # =====================================================
        # PLC RECOVERY HANDLING
        # =====================================================
        recovered_plcs = PlcDevice.objects.filter(plc_status="normal")

        for plc in recovered_plcs:
            #open_plc_logs = PlantLog.objects.filter(
            #    event__event_type__startswith="plc_",
            #    end_time__isnull=True,
            #    remarks__icontains=plc.plc_name
            #)
            open_plc_logs = PlantLog.objects.filter(
                event__plc=plc,
                end_time__isnull=True,
                event__event_type="plc_error"
            )

            for log in open_plc_logs:
                log.end_time = now
                log.duration_minutes = int(
                    (now - log.start_time).total_seconds() / 60
                )
                log.save(update_fields=["end_time", "duration_minutes"])

                self.stdout.write(
                    f"[PLC RECOVERY] {plc.plc_name} recovered"
                )


        # =====================================================
        # 1. Identify PRIORITY-1 drive(s) (PLANT MASTER)
        # =====================================================
        master_drives = (
            DriveData.objects
            .select_related("self_tag")
            .filter(priority_score=1)
        )

        if not master_drives.exists():
            self.stdout.write("[WARN] No priority-1 drive configured")
            return

        # -------------------------------------------------
        # 2. If ANY master drive running → recovery
        # -------------------------------------------------
        if master_drives.filter(self_tag__tag_cur_value=1).exists():
            self._recover_if_needed(now)
            return

        # -------------------------------------------------
        # 3. Plant stopped → all drives stopped?
        # -------------------------------------------------
        stopped_drives = DriveData.objects.filter(
            self_tag__tag_cur_value=0,
            priority_score__lte=41
        )

        if not stopped_drives.exists():
            return

        # Highest priority among stopped drives
        highest_priority = stopped_drives.aggregate(
            p=models.Max("priority_score")
        )["p"]

        affected_drives = stopped_drives.filter(
            priority_score=highest_priority
        )

        # -------------------------------------------------
        # 4. Mark stop timestamp (per drive)
        # -------------------------------------------------
        newly_detected = False

        for drive in affected_drives:
            if drive.stop_detected_at is None:
                drive.stop_detected_at = now
                drive.save(update_fields=["stop_detected_at"])
                newly_detected = True
                self.stdout.write(
                    f"[STOP DETECTED] Drive {drive.drive_id}"
                )

        if newly_detected:
            return

        # -------------------------------------------------
        # 5. Debounce window (plant-level)
        # -------------------------------------------------
        earliest_stop = min(
            d.stop_detected_at for d in affected_drives
            if d.stop_detected_at
        )

        if now - earliest_stop < debounce:
            return

        # -------------------------------------------------
        # 6. Create PlantLogs for ALL affected drives
        # -------------------------------------------------
        #breakdown_state = AssetState.objects.get(state="breakdown")
        #cause = CauseChoice.objects.filter(drive=drive, code="breakdown").first()
        #event = Event.objects.create(drive=drive, event_type="process_stop")

        ##breakdown_state = AssetState.objects.get(state="breakdown")

        breakdown_state = "breakdown"

        shift = ShiftLog.get_current_shift(plant_, section_, now)

        for drive in affected_drives:

            if not PlantLog.objects.filter(
                event__isnull=False,
                event__drive=drive,
                end_time__isnull=True
            ).exists():

                ## ✅ ensure cause exists
                #cause, _ = CauseChoice.objects.get_or_create(
                #    drive=drive,
                #    error_code="breakdown",
                #    defaults={
                #        "error_description": "Auto-detected breakdown"
                #    }
                #)

                try:
                    with transaction.atomic():
                        cause, _ = CauseChoice.objects.get_or_create(
                            drive=drive,
                            error_code="breakdown",
                            defaults={"error_description": "Auto-generated breakdown"}
                        )
                except IntegrityError:
                    cause = CauseChoice.objects.get(
                        drive=drive,
                        error_code="breakdown"
                    )

                # ✅ create event
                event = Event.objects.create(
                    drive=drive,
                    event_type="process_stop"
                )

                # ✅ create asset state (log)
                asset_state = AssetState.objects.create(
                    drive=drive,
                    state="breakdown",
                    start_time=drive.stop_detected_at
                )

                # ✅ create plant log
                PlantLog.objects.create(
                    shift_log=shift,
                    asset_state=asset_state,
                    start_time=drive.stop_detected_at,
                    event=event,
                    cause=cause,
                    remarks="Plant stopped (priority-based)"
                )

                self.stdout.write(
                    f"[LOG CREATED] Breakdown logged for Drive {drive.drive_id}"
                )


    ## =====================================================
    ## Core evaluation logic
    ## =====================================================
    #def _evaluate(self):
    #    now = timezone.now()
    #    debounce = timedelta(minutes=STOP_CONFIRMATION_MINUTES)

    #    # ------------------------------------------------
    #    # 1. Identify PRIORITY-1 drive (plant master)
    #    # ------------------------------------------------
    #    master_drive = (
    #        DriveData.objects
    #        .select_related("self_tag")
    #        .filter(priority_score=1)
    #        .first()
    #    )

    #    if not master_drive:
    #        self.stdout.write("[WARN] No priority-1 drive configured")
    #        return

    #    # ------------------------------------------------
    #    # 2. Plant running → recovery
    #    # ------------------------------------------------
    #    if master_drive.self_tag.tag_cur_value == 1:
    #        self._recover_if_needed(now)
    #        return

    #    # ------------------------------------------------
    #    # 3. Plant stopped → detect root drive
    #    # ------------------------------------------------
    #    stopped_drives = DriveData.objects.filter(
    #        self_tag__tag_cur_value=0
    #    )

    #    if not stopped_drives.exists():
    #        return

    #    primary_drive = stopped_drives.order_by("-priority_score").first()

    #    # ------------------------------------------------
    #    # 4. Mark stop timestamp (only once)
    #    # ------------------------------------------------
    #    if primary_drive.stop_detected_at is None:
    #        primary_drive.stop_detected_at = now
    #        primary_drive.save(update_fields=["stop_detected_at"])
    #        self.stdout.write(
    #            f"[STOP DETECTED] Drive {primary_drive.drive_id}"
    #        )
    #        return

    #    # ------------------------------------------------
    #    # 5. Debounce window
    #    # ------------------------------------------------
    #    if now - primary_drive.stop_detected_at < debounce:
    #        return

    #    # ------------------------------------------------
    #    # 6. Create PlantLog (idempotent)
    #    # ------------------------------------------------
    #    if not PlantLog.objects.filter(
    #        drive=primary_drive,
    #        end_time__isnull=True
    #    ).exists():
    #        breakdown_state = AssetState.objects.get(code="breakdown")

    #        PlantLog.objects.create(
    #            drive=primary_drive,
    #            asset_state=breakdown_state,
    #            start_time=primary_drive.stop_detected_at
    #        )

    #        self.stdout.write(
    #            f"[LOG CREATED] Breakdown logged for Drive {primary_drive.drive_id}"
    #        )

    # =====================================================
    # Recovery logic
    # =====================================================
    def _recover_if_needed(self, now):
        affected_drives = DriveData.objects.filter(
            stop_detected_at__isnull=False
        )

        for drive in affected_drives:
            open_logs = PlantLog.objects.filter(
                event__isnull=False,
                event__drive=drive,
                end_time__isnull=True            
            )
                ##PlantLog.objects.filter(
                ##drive=drive,
                ##end_time__isnull=True

            for log in open_logs:
                log.end_time = now
                log.duration_minutes = int(
                    (now - log.start_time).total_seconds() / 60
                )
                log.save(update_fields=["end_time", "duration_minutes"])

            drive.stop_detected_at = None
            drive.save(update_fields=["stop_detected_at"])

            self.stdout.write(
                f"[RECOVERY] Drive {drive.drive_id} restarted"
            )

    def _aggregate_shift_kpis(self, now):
        """
        Aggregates KPIs for the shift that just ended
        and locks the ShiftLog.
        """

        shift, shift_date = ShiftLog.get_previous_shift(plant_, section_, now)

        shift_logs = ShiftLog.objects.filter(
            date=shift_date,
            shift=shift,
            is_locked=False
        )

        for shift_log in shift_logs:
            shift_start, shift_end = get_shift_time_range(
                shift_log.date, shift_log.shift
            )

            # --------------------------------------------------
            # PLANT LOGS
            # --------------------------------------------------
            plant_logs = PlantLog.objects.filter(
                start_time__lt=shift_end,
                end_time__gte=shift_start
            )

            run_minutes = 0
            down_minutes = 0

            for log in plant_logs:
                start = max(log.start_time, shift_start)
                end = min(log.end_time or shift_end, shift_end)
                duration = int((end - start).total_seconds() / 60)

                if log.asset_state and log.asset_state.code == "running":
                    run_minutes += duration
                else:
                    down_minutes += duration

            shift_duration = int((shift_end - shift_start).total_seconds() / 60)

            # --------------------------------------------------
            # EVENTS
            # --------------------------------------------------
            events = Event.objects.filter(
                timestamp__gte=shift_start,
                timestamp__lt=shift_end
            )

            manual_stops = events.filter(event_type="manual_stop").count()
            auto_stops = events.filter(event_type="process_stop").count()

            trip_a = events.filter(event_type="trip", drive__line="A").count()
            trip_b = events.filter(event_type="trip", drive__line="B").count()

            # --------------------------------------------------
            # PLC EVENTS
            # --------------------------------------------------
            plc_logs = PlcLog.objects.filter(
                start_time__lt=shift_end,
                end_time__gte=shift_start
            )

            plc_down_minutes = 0
            plc_error_count = 0
            plc_no_signal_count = 0

            for plc_log in plc_logs:
                start = max(plc_log.start_time, shift_start)
                end = min(plc_log.end_time or shift_end, shift_end)
                duration = int((end - start).total_seconds() / 60)

                plc_down_minutes += duration

                if plc_log.status == "error":
                    plc_error_count += 1
                elif plc_log.status == "no_signal":
                    plc_no_signal_count += 1

            # --------------------------------------------------
            # FINAL ASSIGNMENTS
            # --------------------------------------------------
            shift_log.shift_duration_min = shift_duration
            shift_log.total_run_time_min = run_minutes
            shift_log.total_down_time_min = down_minutes

            shift_log.availability_percent = (
                (run_minutes / shift_duration) * 100
                if shift_duration else 0
            )

            shift_log.manual_stops = manual_stops
            shift_log.auto_stops = auto_stops

            shift_log.trip_a_line = trip_a
            shift_log.trip_b_line = trip_b
            shift_log.total_trips = trip_a + trip_b

            shift_log.plc_down_time_min = plc_down_minutes
            shift_log.plc_error_count = plc_error_count
            shift_log.plc_no_signal_count = plc_no_signal_count
            shift_log.plc_total_faults = plc_error_count + plc_no_signal_count

            shift_log.is_locked = True
            shift_log.locked_at = now

            shift_log.save()

            self.stdout.write(
                f"[SHIFT CLOSED] {shift_log.plant} {shift_log.date} Shift {shift_log.shift}"
            )


