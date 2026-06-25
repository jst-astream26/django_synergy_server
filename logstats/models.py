## logstats/models.py

from django.db import models

##Golden Rule (Remember This)

##Events say WHAT happened
##Activities say WHO worked and HOW LONG
##Logs say WHY it happened

# Create your models here.

from core.models import DriveData, PlcDevice
#from django.contrib.auth.models import User
from django.utils import timezone
#import datetime
import pandas as pd
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator


from datetime import datetime, time, timedelta, date

from django.utils import timezone

from django.db.models import Q
from django.utils import timezone
from django.db.models import UniqueConstraint

from simple_history.models import HistoricalRecords

from django.conf import settings

##ShiftLog (1 per plant per shift)
##│
##├── PlantLog (many)
##│     ├── drive
##│     ├── start_time
##│     ├── end_time
##│     ├── duration
##│     ├── department_activity
##│     ├── cause
##│     └── remarks
##│
##└── Shift Metadata
##      ├── operators
##      ├── production counters
##      ├── utilities
##      ├── signature
##      └── lock status

SHIFT_CHOICES = [
    ("A", "Shift A (06:00–14:00)"),
    ("B", "Shift B (14:00–22:00)"),
    ("C", "Shift C (22:00–06:00)"),
]


def get_shift_from_time(dt=None):
    """
    Returns shift code 'A', 'B', 'C' based on datetime `dt`.
    If dt is None, uses current local time.
    """
    if dt is None:
        dt = timezone.localtime()

    t = dt.time()

    if time(6, 0) <= t < time(14, 0):
        return "A"
    elif time(14, 0) <= t < time(22, 0):
        return "B"
    else:
        return "C"


def get_shift_and_date(dt=None):
    """
    Returns (shift_code, shift_date)
    Shift C (22:00–06:00) is attributed to the date when it starts (22:00).
    """
    if dt is None:
        dt = timezone.localtime()

    t = dt.time()
    shift_date = dt.date()

    if time(6, 0) <= t < time(14, 0):
        shift = "A"

    elif time(14, 0) <= t < time(22, 0):
        shift = "B"

    else:
        shift = "C"
        # After midnight → belongs to previous date
        if t < time(6, 0):
            shift_date -= timedelta(days=1)

    return shift, shift_date


class AssetState(models.Model):
    STATE_TYPE = [
        ("running", "Running"),
        ("idle", "Idle"),
        ("breakdown", "Breakdown"),
        ("shutdown", "Shutdown"),
        ("stopped", "Stopped"),
        ("plc_fault", "PLC Fault"),
        ("plc_no_signal", "PLC No Signal"),
    ]

    drive = models.ForeignKey(
        DriveData,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    plc = models.ForeignKey(
        PlcDevice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    state = models.CharField(max_length=30, choices=STATE_TYPE)

    start_time = models.DateTimeField()
    end_time = models.DateTimeField(null=True, blank=True)

    # 🔒 Stored once — NEVER recomputed
    shift = models.CharField(max_length=1, choices=SHIFT_CHOICES, editable=False)
    #shift_date = models.DateField(editable=False)
    shift_date = models.DateField(editable=False, null=True)

    class Meta:
        ordering = ["start_time"]
        indexes = [
            models.Index(fields=["shift_date", "shift"]),
        ]

    def save(self, *args, **kwargs):
        # Assign shift + date only on creation
        if not self.pk:
            self.shift, self.shift_date = get_shift_and_date(self.start_time)

        # Safety: must belong to exactly one source
        if not self.drive and not self.plc:
            raise ValueError("AssetState must be linked to either Drive or PLC")

        super().save(*args, **kwargs)

    def __str__(self):
        source = self.drive or self.plc
        return f"{source} | {self.shift} | {self.shift_date} | {self.state}"

class DepartmentActivity(models.Model):

    ACTIVITY_TYPE = [
        ("repair", "Repair"),
        ("inspection", "Inspection"),
        ("troubleshooting", "Troubleshooting"),
        ("testing", "Testing"),
        ("maintenance", "Maintenance"),
        ("restoration", "Restoration"),
        ("misc", "Miscellaneous"),
        ("cleaning", "Cleaning"),
    ]

    DEPARTMENT_CHOICES = [
        ("mechanical", "Mechanical"),
        ("electrical", "Electrical"),
        ("civil", "Civil"),
        ("operations", "Operations"),
        ("services", "Services"),
        ("automation", "Automation"),
        ("personal", "Personal"),
        ("mining", "Mining"),
        ("environment_lease", "E&L"),
    ]

    # -------------------------------------------------
    # Optional linkage
    # -------------------------------------------------

    asset_state = models.ForeignKey(
        AssetState,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="department_activities",
        help_text="Related stoppage (null = misc / non-asset work)"
    )

    # -------------------------------------------------
    # Activity details
    # -------------------------------------------------

    department = models.CharField(
        max_length=30,
        choices=DEPARTMENT_CHOICES
    )

    activity_type = models.CharField(
        max_length=30,
        choices=ACTIVITY_TYPE
    )

    logged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="department_activities"
    )

    remarks = models.TextField(blank=True)

    start_time = models.DateTimeField()
    end_time = models.DateTimeField(null=True, blank=True)

    # -------------------------------------------------
    # Shift snapshot (IMMUTABLE)
    # -------------------------------------------------

    shift = models.CharField(max_length=1, choices=SHIFT_CHOICES, editable=False)
    shift_date = models.DateField(editable=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_time"]
        indexes = [
            models.Index(fields=["shift_date", "shift"]),
            models.Index(fields=["department"]),
        ]

    def save(self, *args, **kwargs):
        if not self.pk:
            self.shift, self.shift_date = get_shift_and_date(self.start_time)
        super().save(*args, **kwargs)

    def duration_min(self):
        if self.end_time:
            return int((self.end_time - self.start_time).total_seconds() / 60)
        return 0

    def __str__(self):
        target = self.asset_state or "MISC"
        return f"{self.department} | {self.activity_type} | {target}"

class CauseChoice(models.Model):
    DEPARTMENT_CHOICES = [
        ("mechanical", "Mechanical"),
        ("electrical", "Electrical"),
        ("civil", "Civil"),
        ("operations", "Operations"),
        ("services", "Services"),
        ("automation", "Automation"),
        ("personal", "Personal"),
        ("mining", "Mining"),
        ("environment_lease", "E&L"),
    ]

    drive = models.ForeignKey(
        DriveData,
        on_delete=models.CASCADE,
        related_name="cause_choices",
        blank=True,
        null=True
    )

    plc = models.ForeignKey(
        'core.PlcDevice',
        on_delete=models.CASCADE,
        related_name="cause_choices",
        blank=True,
        null=True
    )

    # High-level classification
    category = models.CharField(
        max_length=30,
        choices=[
            ("drive", "Drive"),
            ("plc", "PLC"),
            ("power", "Power"),
            ("water", "Water"),
            ("ir", "IR"),
            ("bad_material","Bad Material"),
            ("process", "Process"),
            ("external", "External"),
        ],
        default="external"
    )

    department_code = models.CharField(
        max_length=50,
        choices=DepartmentActivity.DEPARTMENT_CHOICES,
        blank=True,
        null=True
    )

    # Stable identifier
    error_code = models.CharField(
        max_length=50,
        #unique=True,
        null=True,
        blank=True
    )

    # Human readable
    error_description = models.CharField(max_length=200)

    #class Meta:
    #    constraints = [
    #        models.UniqueConstraint(
    #            fields=["error_code"],
    #            name="uniq_cause_code"
    #        )
    #    ]

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["drive", "error_code"],
                name="unique_drive_error_code"
            )
        ]

    def __str__(self):
        return f"[{self.category}] {self.error_code} – {self.error_description}"


class Event(models.Model):
    EVENT_TYPE = [
        ("staff_initialization", "Staff site inspection"),
        ("staff_leaving_site", "Staff receding time"),
        ("canteen_time", "Canteen time"),
        ("delayed_canteen", "Canteen delayed"),
        ("staff_transportation_delay", "Transportation Delay"),
        ("injury_to_staff", "Staff care time"),
        ("trip", "Trip"),
        ("alarm", "Alarm"),
        ("restart", "Restart"),
        ("manual_stop", "Manual Stop"),
        ("process_stop", "Process Stop"),
        ("start", "Start"),
        ("plc_error", "PLC Error"),
        ("plc_warning", "PLC Warning"),
        ("plc_no_signal", "PLC No Signal"),
        ("ir issue", "IR issue"),
        ("others", "Others"),
    ]

    SOURCE_CHOICES = [
        ("MANUAL", "Manual"),
        ("PLC", "PLC"),
        ("SHIFT_EVAL", "Shift Evaluation"),
    ]

    source = models.CharField(
        max_length=20,
        choices=SOURCE_CHOICES,
        default="MANUAL"
    )

    drive = models.ForeignKey(
        DriveData,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    plc = models.ForeignKey(
        PlcDevice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    event_type = models.CharField(max_length=30, choices=EVENT_TYPE)

    # Authority time
    #timestamp = models.DateTimeField(default=timezone.now, editable=False)
    timestamp = models.DateTimeField(editable=False)

    # 🔒 Stored once
    shift = models.CharField(max_length=1, choices=SHIFT_CHOICES, editable=False)
    shift_date = models.DateField(editable=False)

    class Meta:
        ordering = ["timestamp"]
        indexes = [
            models.Index(fields=["shift_date", "shift"]),
            models.Index(fields=["event_type"]),
        ]

    def clean(self):
        if self.source in ("PLC", "SHIFT_EVAL"):
            if not self.drive and not self.plc:
                raise ValidationError(
                    "PLC/Shift events must be linked to Drive or PLC"
                )

    def save(self, *args, **kwargs):

        # Authoritative time (local plant time)
        now = timezone.localtime()

        self.timestamp = now
        # Assign shift/date only on creation
        if not self.pk:
            self.shift, self.shift_date = get_shift_and_date(self.timestamp)

        ## Safety: must belong to exactly one source
        #if not self.drive and not self.plc:
        #    raise ValueError("Event must be linked to Drive or PLC")

        self.full_clean()

        super().save(*args, **kwargs)

    def __str__(self):
        src = self.drive or self.plc
        return f"{src} | {self.event_type} | {self.shift}-{self.shift_date}"

class ShiftLog(models.Model):
    SHIFT_CHOICES = [
        ("A", "Shift A"),
        ("B", "Shift B"),
        ("C", "Shift C"),
    ]

    SHIFT_TIMINGS = {
        "A": (time(6, 0), time(14, 0)),
        "B": (time(14, 0), time(22, 0)),
        "C": (time(22, 0), time(6, 0)),  # Cross-midnight
    }

    SECTION_CHOICES = [
        ("CRUSHING_PLANT", "CRUSHING_PLANT"),
        ("SERVICES_DUMPER", "SERVICES_DUMPER"),
        ("SERVICES_DOZER", "SERVICES_DOZER"),
        ("SERVICES_SHOVEL", "SERVICES_SHOVEL"),
        ("BUNKER_MECHANICAL", "BUNKER_MECHANICAL"),
        ("FINE_ORE_SUBSTATION", "FINE_ORE_SUBSTATION"),
        ("PLANT_MECHANICAL", "PLANT_MECHANICAL"),
        ("MINING", "MINING"),
        ("AUTO_GARAGE", "AUTO_GARAGE"),
        ("ERS", "ERS"),
    ]

    # -------------------------------------------------
    # Shift identity
    # -------------------------------------------------
    plant = models.CharField(max_length=100,default="KIOM")
    section = models.CharField(max_length=100,choices=SECTION_CHOICES, default="CRUSHING_PLANT" )
    sub_section = models.CharField(max_length=100, blank=True)
    date = models.DateField()
    shift = models.CharField(max_length=1, choices=SHIFT_CHOICES)

    start_time = models.DateTimeField(null=True, blank=True)
    end_time = models.DateTimeField(null=True, blank=True)


    operator_1 = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="shift_op1"
    )
    operator_2 = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="shift_op2"
    )

    supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="shift_supervisor"
    )

    # =================================================
    # SHIFT KPIs (Derived from drives + events)
    # =================================================

    shift_duration_min = models.PositiveIntegerField(
        default=0,
        help_text="Total shift duration in minutes"
    )

    total_run_time_min_A = models.PositiveIntegerField(
        default=0,
        help_text="Total plant running time"
    )

    total_down_time_min_A = models.PositiveIntegerField(
        default=0,
        help_text="Total plant downtime"
    )

    availability_percent_A = models.FloatField(
        default=0.0,
        help_text="(Run Time / Shift Duration) * 100"
    )

    total_run_time_min_B = models.PositiveIntegerField(
        default=0,
        help_text="Total plant running time"
    )

    total_down_time_min_B = models.PositiveIntegerField(
        default=0,
        help_text="Total plant downtime"
    )

    availability_percent_B = models.FloatField(
        default=0.0,
        help_text="(Run Time / Shift Duration) * 100"
    )

    # -------------------------------------------------
    # Trips & process KPIs
    # -------------------------------------------------
    trip_a_line = models.PositiveIntegerField(default=0)
    trip_b_line = models.PositiveIntegerField(default=0)
    total_trips = models.PositiveIntegerField(default=0)

    manual_stops = models.PositiveIntegerField(
        default=0,
        help_text="Number of manual stops during shift"
    )

    auto_stops = models.PositiveIntegerField(
        default=0,
        help_text="Number of automatic/process stops"
    )

    # -------------------------------------------------
    # Production / utilities KPIs
    # -------------------------------------------------
    raw_water_level = models.FloatField(null=True, blank=True)
    drinking_water_level = models.FloatField(null=True, blank=True)
    dumpers_count = models.PositiveIntegerField(null=True, blank=True)

    # -------------------------------------------------
    # Shift closure & audit
    # -------------------------------------------------
    operator_signature = models.ImageField(
        upload_to="signatures/", null=True, blank=True
    )

    is_locked = models.BooleanField(default=False)
    locked_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    ######### property and save do not work together...if db for total_trips is needed...then no property..########
    #@property
    #def total_trips(self):
    #    return max(0, (self.trip_a_line or 0) + (self.trip_b_line or 0))

    def save(self, *args, **kwargs):
        self.total_trips = (self.trip_a_line or 0) + (self.trip_b_line or 0)
        super().save(*args, **kwargs)
 
    def calculate_kpis_from_logs(self):
        """
        KPI calculation where:
        - PlantLog exists ONLY for downtime
        - Uptime = Shift Duration - Downtime
        - Handles A / B / BOTH
        - Safe for cross-midnight shifts
        """

        print("Calculate_kpis_from_logs_called")

        if not self.start_time or not self.end_time:
            return

        shift_start = self.start_time
        shift_end = self.end_time

        # ---------------------------------
        # Fetch overlapping downtime logs
        # ---------------------------------
        logs = (
            PlantLog.objects
            .filter(
                Q(start_time__lt=shift_end) &
                (
                    Q(end_time__gt=shift_start) |
                    Q(end_time__isnull=True)
                ),
                shift_log=self
            )
            .select_related("event")
        )

        # ---------------------------------
        # Shift duration (minutes)
        # ---------------------------------
        shift_duration = int((shift_end - shift_start).total_seconds() / 60)
        self.shift_duration_min = max(shift_duration, 0)

        # ---------------------------------
        # Helper: overlap minutes
        # ---------------------------------
        def overlap_minutes(log):
            effective_start = max(log.start_time, shift_start)
            effective_end = min(log.end_time or shift_end, shift_end)

            if effective_end > effective_start:
                return int((effective_end - effective_start).total_seconds() / 60)

            return 0

        # ---------------------------------
        # Initialize accumulators
        # ---------------------------------
        down_a = 0
        down_b = 0

        manual_stops = 0
        auto_stops = 0

        # ---------------------------------
        # Process each downtime log
        # ---------------------------------
        for log in logs:

            minutes = overlap_minutes(log)

            if minutes <= 0:
                continue

            line = log.asset_line
            event_type = log.event.event_type if log.event else None

            # ----- Downtime accumulation -----
            if line in ("A", "BOTH"):
                down_a += minutes

            if line in ("B", "BOTH"):
                down_b += minutes

            # ----- Stop counting -----
            if event_type == "MANUAL_STOP":
                manual_stops += 1
            else:
                auto_stops += 1

        # ---------------------------------
        # Clamp downtime
        # ---------------------------------
        down_a = min(down_a, self.shift_duration_min)
        down_b = min(down_b, self.shift_duration_min)

        # ---------------------------------
        # Calculate runtime (IMPORTANT CHANGE)
        # ---------------------------------
        run_a = max(self.shift_duration_min - down_a, 0)
        run_b = max(self.shift_duration_min - down_b, 0)

        # ---------------------------------
        # Assign totals
        # ---------------------------------
        self.total_run_time_min_A = run_a
        self.total_down_time_min_A = down_a

        self.total_run_time_min_B = run_b
        self.total_down_time_min_B = down_b

        self.manual_stops = manual_stops
        self.auto_stops = auto_stops

        # ---------------------------------
        # Availability %
        # ---------------------------------
        if self.shift_duration_min > 0:
            self.availability_percent_A = round(
                (run_a / self.shift_duration_min) * 100, 2
            )
            self.availability_percent_B = round(
                (run_b / self.shift_duration_min) * 100, 2
            )
        else:
            self.availability_percent_A = 0
            self.availability_percent_B = 0

        #print("A line runtime:", run_a)
        #print("A line DOWNtime:", down_a)
        #print("B line runtime:", run_b)
        #print("B line DOWNtime:", down_b)
        #print("A line availability %", self.availability_percent_A)
        #print("B line availability %", self.availability_percent_B)


    def is_active(self):
        now = timezone.localtime()
        return self.start_time <= now < self.end_time


    def finalize_shift(self):
        self.calculate_kpis_from_logs()
        self.is_locked = True
        self.locked_at = timezone.now()
        self.save()
        

    @classmethod
    def get_current_shift(cls, plant, section, sub_section=None, now=None):
        if now is None:
            now = timezone.localtime()

        today = now.date()
        now_time = now.time()

        for shift_code, (start, end) in cls.SHIFT_TIMINGS.items():

            # ----------------------------------
            # NORMAL SHIFT (same day)
            # ----------------------------------
            if start < end and start <= now_time < end:

                shift_date = today
                start_dt = timezone.make_aware(datetime.combine(shift_date, start))
                end_dt = timezone.make_aware(datetime.combine(shift_date, end))

                shift_obj, created = cls.objects.get_or_create(
                    plant=plant,
                    section=section,
                    sub_section=sub_section,
                    date=shift_date,
                    shift=shift_code,
                )

                # Always ensure timings are correct
                if shift_obj.start_time != start_dt or shift_obj.end_time != end_dt:
                    shift_obj.start_time = start_dt
                    shift_obj.end_time = end_dt
                    shift_obj.save(update_fields=["start_time", "end_time"])

                return shift_obj

            # ----------------------------------
            # NIGHT SHIFT (cross midnight)
            # ----------------------------------
            if start > end:
                if now_time >= start or now_time < end:

                    shift_date = today if now_time >= start else today - timedelta(days=1)

                    start_dt = timezone.make_aware(datetime.combine(shift_date, start))
                    end_dt = timezone.make_aware(
                        datetime.combine(shift_date + timedelta(days=1), end)
                    )

                    shift_obj, created = cls.objects.get_or_create(
                        plant=plant,
                        section=section,
                        sub_section=sub_section,
                        date=shift_date,
                        shift=shift_code,
                    )

                    if shift_obj.start_time != start_dt or shift_obj.end_time != end_dt:
                        shift_obj.start_time = start_dt
                        shift_obj.end_time = end_dt
                        shift_obj.save(update_fields=["start_time", "end_time"])

                    return shift_obj

        raise RuntimeError("No matching shift found")

    @classmethod
    def get_previous_shift(cls, plant, section, sub_section=None, now=None):
        current = cls.get_current_shift(plant, section, now)

        previous_shift_order = ["A", "B", "C"]
        idx = previous_shift_order.index(current.shift)
        prev_shift_code = previous_shift_order[idx - 1]

        if current.shift == "A":
            prev_date = current.date - timedelta(days=1)
        else:
            prev_date = current.date

        return cls.objects.get(
            date=prev_date,
            shift=prev_shift_code
        )

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["plant", "section", "sub_section", "date", "shift"],
                name="unique_shift_per_section_per_day"
            )
        ]

    def __str__(self):
        return f"{self.plant} | {self.date} | Shift {self.shift}"


def update_active_shift_kpis():
    now = timezone.localtime()

    active_shifts = ShiftLog.objects.filter(
        is_locked=False,
        start_time__lte=now,
        end_time__gt=now
    )

    for shift in active_shifts:
        shift.calculate_kpis_from_logs()


def finalize_completed_shifts():
    now = timezone.localtime()

    shifts_to_lock = ShiftLog.objects.filter(
        is_locked=False,
        end_time__lte=now
    )

    for shift in shifts_to_lock:
        shift.finalize_shift()

    ## -------------------------------------------------
    ## PLC KPIs (NEW)
    ## -------------------------------------------------
    #plc_down_time_min = models.PositiveIntegerField(
    #    default=0,
    #    help_text="Total PLC communication downtime"
    #)

    #plc_error_count = models.PositiveIntegerField(
    #    default=0,
    #    help_text="PLC error events"
    #)

    #plc_no_signal_count = models.PositiveIntegerField(
    #    default=0,
    #    help_text="PLC no-signal events"
    #)

    #plc_total_faults = models.PositiveIntegerField(
    #    default=0,
    #    help_text="PLC error + no-signal events"
    #)

class PlantLog(models.Model):
    LINE_CHOICES = [
        ("A", "A Line"),
        ("B", "B Line"),
        ("BOTH", "Both"),
    ]

    timestamp = models.DateTimeField(auto_now_add=True)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)

    asset_line = models.CharField(max_length=50, choices=LINE_CHOICES, default="BOTH")

    shift_log = models.ForeignKey(
        ShiftLog,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="plant_logs"
    )

    asset_state = models.ForeignKey(
        AssetState,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    department_activity = models.ForeignKey(
        DepartmentActivity,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    event = models.ForeignKey(
        Event,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    cause = models.ForeignKey(
        CauseChoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="operator_logs"
    )

    supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supervisor_logs"
    )

    remarks = models.TextField(blank=True)

     # Audit Fields
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, 
        related_name="created_logs"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, 
        related_name="updated_logs"
    )
    updated_at = models.DateTimeField(auto_now=True)

    # Soft Delete
    is_deleted = models.BooleanField(default=False)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="deleted_logs"
    )
    deleted_at = models.DateTimeField(null=True, blank=True)

    # Full History
    history = HistoricalRecords()

    def clean(self):
        # 1️⃣ Ensure required downtime info exists
        if not any([
            self.event,
            self.department_activity,
            self.cause,
            self.remarks.strip() if self.remarks else False
        ]):
            raise ValidationError(
                "Downtime log must contain event, department, cause or remarks."
            )

        # 2️⃣ Ensure valid time sequence
        if self.start_time and self.end_time:
            if self.end_time <= self.start_time:
                raise ValidationError(
                    "End time must be after start time."
                )

    def save(self, *args, user=None, **kwargs):

        # Calculate duration first
        if self.start_time and self.end_time:
            duration = self.end_time - self.start_time
            self.duration_minutes = int(duration.total_seconds() / 60)

        # Audit fields
        if user:
            if not self.pk:
                self.created_by = user
            self.updated_by = user

        self.full_clean()

        super().save(*args, **kwargs)

    def __str__(self):
        return f"PlantLog {self.id}"
