#core/models.py
#asgi.py → routing.py → consumers.py → utils.py → models

from email.policy import default
from django.db import models
#from django.contrib.auth.models import User
from django.utils import timezone
import datetime
import pandas as pd

from django.utils.timezone import now
from django.conf import settings

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.contrib.auth.models import AbstractUser

class EmployeeCategory(models.TextChoices):
    EXECUTIVE = "EXECUTIVE", "Executive"
    NON_EXECUTIVE = "NON_EXECUTIVE", "Non-Executive"
    CASUAL = "CASUAL", "Casual"
    CONTRACT = "CONTRACT", "Job-Contract"
    INTERN = "INTERN", "Intern"
    OTHER = "OTHER", "Other"

class QualificationLevel(models.TextChoices):
    SSC_10 = "10", "10"
    HSC_12 = "12", "12"
    ITI = "ITI", "ITI"
    DIPLOMA = "DIPLOMA", "Diploma"
    GRAD = "GRAD", "Graduate"
    PG = "PG", "Post Graduate"
    PHD = "PHD", "PhD"
    ENGINEERING = "ENGINEERING", "Engineering"
    OTHER = "OTHER", "Other"

class DutyGroup(models.TextChoices):
    GENERAL = "GENERAL", "General"
    A = "A", "A"
    B = "B", "B"
    C = "C", "C"
    AB = "A-B", "A-B"
    ABC = "A-B-C", "A-B-C"

class LoginActivity(models.Model):
    employee = models.ForeignKey(
        "Employee",
        on_delete=models.CASCADE,
        related_name="login_activities"
    )

    login_ip = models.GenericIPAddressField(null=True, blank=True)

    login_location = models.CharField(
        max_length=255,
        blank=True
    )

    login_time = models.DateTimeField(auto_now_add=True)

    logout_time = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.employee} - {self.login_time}"


class Employee(AbstractUser):
    """
    Extending Django's built-in user model
    """

    # -------------------------
    # Employee Identity
    # -------------------------
    employee_id = models.CharField(
        max_length=20,
        unique=True
    )

    middle_name = models.CharField(
        max_length=100,
        blank=True
    )

    profile_photo = models.ImageField(
        upload_to="employee_photos/",
        null=True,
        blank=True
    )

    date_of_birth = models.DateField(null=True, blank=True)

    gender = models.CharField(
        max_length=20,
        blank=True
    )

    # -------------------------
    # Employment Info
    # -------------------------
    date_of_joining = models.DateField(null=True, blank=True)

    designation = models.CharField(max_length=150)

    department = models.ForeignKey(
        "core.EntityNode",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="department_employees"
    )
    # -------------------------
    # Status
    # -------------------------
    class EmploymentStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ON_LEAVE = "ON_LEAVE", "On Leave"
        RESIGNED = "RESIGNED", "Resigned"
        TERMINATED = "TERMINATED", "Terminated"

    employment_status = models.CharField(
        max_length=20,
        choices=EmploymentStatus.choices,
        default=EmploymentStatus.ACTIVE
    )

    # -------------------------
    # Emergency Contact
    # -------------------------
    emergency_contact_name = models.CharField(
        max_length=150,
        blank=True
    )

    emergency_contact_phone = models.CharField(
        max_length=20,
        blank=True
    )

    # Classification
    category = models.CharField(
        max_length=20,
        choices=EmployeeCategory.choices
    )

    qualification_level = models.CharField(
        max_length=20,
        choices=QualificationLevel.choices,
        blank=True
    )

    duty_group = models.CharField(
        max_length=20,
        choices=DutyGroup.choices,
        blank=True
    )

    grade = models.CharField(
        max_length=20,
        blank=True
    )

    phone_validator = RegexValidator(
        regex=r'^\+?\d{7,15}$',
        message="Enter valid phone number with country code."
    )

    contact_no_primary = models.CharField(
        max_length=15,
        validators=[phone_validator]
    )

    contact_no_secondary = models.CharField(
        max_length=15,
        validators=[phone_validator],
        blank=True
    )

    def __str__(self):
        return f"{self.employee_id} - {self.get_full_name()}"


class EntityLevel(models.IntegerChoices):
    ORG = 1, "Organization"
    DIV = 2, "Division"
    PLANT = 3, "Plant"
    SECTION = 4, "Section"
    SUBSECTION = 5, "Subsection"
    UNIT = 6, "Unit"


class EntityNode(models.Model):
    name = models.CharField(max_length=150)

    level = models.IntegerField(
        choices=EntityLevel.choices,
        db_index=True
    )

    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children"
    )

    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    
    # Location
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20)

    # Operations
    head = models.ForeignKey("Employee", null=True, blank=True, on_delete=models.SET_NULL)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )

    timezone = models.CharField(
        max_length=50,
        help_text="e.g., Asia/Kolkata",
        blank=True
    )

    official_email = models.EmailField()

    phone_validator = RegexValidator(
        regex=r'^\+?\d{7,15}$',
        message="Enter valid phone number with country code."
    )

    contact_no_1 = models.CharField(
        max_length=15,
        validators=[phone_validator]
    )

    contact_no_2 = models.CharField(
        max_length=15,
        validators=[phone_validator],
        blank=True
    )

    def get_expected_parent_level(self):
        for key, value in self.LEVEL_ORDER.items():
            if value == self.LEVEL_ORDER[self.level] - 1:
                return key

    def clean(self):

        # 1️⃣ Organization must not have parent
        if self.level == EntityLevel.ORG and self.parent is not None:
            raise ValidationError("Organization cannot have a parent.")

        # 2️⃣ All non-ORG must have parent
        if self.level != EntityLevel.ORG and self.parent is None:
            raise ValidationError(
                f"{self.get_level_display()} must have a parent."
            )

        # 3️⃣ Enforce strict hierarchy order
        if self.parent:

            if self.level != self.parent.level + 1:
                raise ValidationError(
                    f"{self.get_level_display()} must be directly under "
                    f"{EntityLevel(self.level - 1).label}."
                )

    class Meta:
        ordering = ["level", "name"]

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

class PlcDevice(models.Model):
    STATUS_TYPES = [
        ("normal", "normal"),
        ("warning", "warning"),
        ("error", "error"),
        ("no_signal", "no_signal"),
        ("not_connected", "not_connected"),
    ]
    plc_id = models.PositiveIntegerField(unique=True)
    plc_name = models.CharField(max_length=40, unique=True)
    plc_userdefined_name = models.CharField(max_length=40, blank=True, null=True, unique=True)
    plc_plant = models.CharField(max_length=40, blank=True, null=True)
    plc_section = models.CharField(max_length=40, blank=True, null=True)
    plc_location = models.CharField(max_length=40, blank=True, null=True)
    plc_make = models.CharField(max_length=40)
    plc_model = models.CharField(max_length=40)
    plc_status = models.CharField(max_length=50, choices=STATUS_TYPES, default="normal")

    fault_detected_at = models.DateTimeField(null=True, blank=True)
    recovered_at = models.DateTimeField(null=True, blank=True)

    # Optional general characteristics
    plc_info1 = models.CharField(max_length=200, blank=True, null=True)
    plc_info2 = models.CharField(max_length=200, blank=True, null=True)
    plc_info3 = models.CharField(max_length=200, blank=True, null=True)
    plc_info4 = models.CharField(max_length=200, blank=True, null=True)
    #IP address
    plc_ip1 = models.GenericIPAddressField(unique = True, blank = True, null=True)
    plc_ip2 = models.GenericIPAddressField(unique = True, blank = True, null=True)
    plc_ip3 = models.GenericIPAddressField(unique = True, blank = True, null=True)
    plc_ip4 = models.GenericIPAddressField(unique = True, blank = True, null=True)

    class Meta:
        ordering = ["plc_id"]

    def __str__(self):
        return f"{self.plc_id}"

class PlcTag(models.Model):
    TAG_TYPES = [
        ("DI", "Digital Input"),
        ("DO", "Digital Output"),
        ("AI", "Analog Input"),
        ("AO", "Analog Output"),
    ]
    id = models.AutoField(primary_key=True)

    tag_mem_address = models.PositiveIntegerField()
    tag_name = models.CharField(max_length=30, unique=True, blank=True, null=True)
    tag_io_address = models.CharField(max_length=20, blank=True, null=True)
    tag_plc = models.ForeignKey(PlcDevice, on_delete=models.PROTECT, related_name="tags")
    tag_cur_value = models.FloatField(default = 0)

    tag_last_sampled_at = models.DateTimeField(
        null=True,
        blank=True
    )
    # Scale fields
    tag_type = models.CharField(max_length=20, choices=TAG_TYPES, default="DI")
    tag_description = models.CharField(max_length=100, blank=True, null=True)
    tag_rtp_address = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        ordering = ["tag_mem_address"]
        unique_together = ("tag_mem_address", "tag_plc")

    def __str__(self):
        return f"{self.tag_mem_address}"


class TagReading(models.Model):
    tag = models.ForeignKey(
        PlcTag,
        on_delete=models.CASCADE,
        related_name="tagreadings",
        db_index=True
    )

    timestamp = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    current_value = models.FloatField()

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["tag", "timestamp"]),
        ]

    def __str__(self):
        return (
            f"{self.tag.tag_name} "
            f"{self.tag.tag_mem_address} "
            f"@ {self.timestamp:%Y-%m-%d %H:%M:%S} "
            f"= {self.current_value}"
        )

#class TagReading(models.Model):
#    tag = models.ForeignKey(PlcTag, on_delete=models.CASCADE, related_name="tagreadings")
#    timestamp = models.DateTimeField(default=timezone.now)
#    current_value = models.FloatField()

#    def __str__(self):
#        return f"{self.tag} @ {self.timestamp:%Y-%m-%d %H:%M:%S} = {self.value}"

class Coordinate(models.Model):
    x = models.FloatField()
    y = models.FloatField()

    def __str__(self):
        return f"({self.x}, {self.y})"

class DriveData(models.Model):
    STATUS_TYPES = [
        ("normal", "normal"),
        ("shutdown", "shutdown"),
        ("breakdown", "breakdown"),
        ("operating", "operating"),
        ("idle", "idle"),
    ]
    DEPT_WORKING = [
        ("Mechanical", "Mechanical"),
        ("Mining", "Mining"),
        ("Electrical", "Electrical"),
        ("Civil", "Civil"),
        ("Services", "Services"),
        ("Finance", "Finance"),
        ("HR", "HR"),
        ("none", "none"),
    ]
    drive_id = models.FloatField(unique=True)
    drive_name = models.CharField(max_length=100, unique=True)
    drive_cur_value = models.BooleanField(default = False)
    last_updated = models.DateTimeField(null=True, blank=True)
    last_stopped = models.DateTimeField(null=True, blank=True)
    plc_fault_detected_at = models.DateTimeField(null=True, blank=True)
    priority_score = models.FloatField(default=0.0)
    dept_working = models.CharField(max_length=50, choices=DEPT_WORKING, default="none")
    wh_plant = models.CharField(max_length=100, blank=True, null=True)
    wh_section = models.CharField(max_length=100, blank=True, null=True)
    wh_subsection1 = models.CharField(max_length=100, blank=True, null=True)
    wh_subsection2 = models.CharField(max_length=100, blank=True, null=True)
    wh_equipment = models.CharField(max_length=100, blank=True, null=True)
    ei_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_ei_tags')
    fh_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_fh_tags')
    lstp_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_lstp_tags')
    olr_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_olr_tags')
    pc_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_pc_tags')
    pi_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_pi_tags')
    self_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_self_tags')
    interlock_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_interlock_tags')
    coordinate = models.OneToOneField('Coordinate', on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_coord')

    # ⬇️ ADD HERE ⬇️
    stop_detected_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when self_tag first went to 0"
    )

    class Meta:
        ordering = ["drive_id"]

    def __str__(self):
        return f"{self.drive_id}"

class AutoLogConfig(models.Model):
    """
    Single-row configuration for automatic logging.
    """
    auto_enabled = models.BooleanField(default=True, help_text="Enable automatic generation of logs")
    time_gap_minutes = models.PositiveIntegerField(default=10, help_text="Drive must be stopped this many minutes to auto-create a log")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Auto Log Config"
        verbose_name_plural = "Auto Log Configs"

    def __str__(self):
        return f"AutoLog(enabled={self.auto_enabled}, gap={self.time_gap_minutes}m)"


class LogSheet(models.Model):
    """
    Log sheet entry for drives/machines.
    """
    # Link to drive model in drives app (adjust "drives.DriveData" if your model uses another name)
    drive = models.ForeignKey(DriveData, on_delete=models.CASCADE, related_name="logs")
    start_time = models.DateTimeField(default=now)
    end_time = models.DateTimeField(null=True, blank=True)
    reason = models.TextField(blank=True, null=True)
    auto_generated = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    shift = models.CharField(max_length=32, blank=True)

    class Meta:
        ordering = ["-start_time"]

    def __str__(self):
        return f"{self.drive} @ {self.start_time:%Y-%m-%d %H:%M} ({'auto' if self.auto_generated else 'manual'})"

class Sensor(models.Model):
    #SENSOR_TYPES = [
    #    ("single_phase", "Single Phase Motor"),
    #    ("three_phase", "Three Phase Motor"),
    #    ("temperature", "Temperature Sensor"),
    #    ("single_value", "Single Value Sensor"),
    #]
    SENSOR_TYPES = [
        ("single_phase", "single_phase"),
        ("three_phase", "three_phase"),
        ("temperature", "temperature"),
        ("single_value", "single_value"),
    ]
    STATUS_TYPES = [
        ("normal", "normal"),
        ("overcurrent", "overcurrent"),
        ("trip", "trip"),
    ]
    sensor_id = models.CharField(max_length=100, unique=True)
    sensor_type = models.CharField(max_length=50, choices=SENSOR_TYPES, default="single_phase")
    location = models.CharField(max_length=100, blank=True, null=True)

    # Thresholds & Dashboard settings
    overcurrent_threshold = models.FloatField(default=50.0)   # amps
    undercurrent_threshold = models.FloatField(default=5.0)   # amps
    buzzer_enabled = models.BooleanField(default=True)        # toggle per sensor
    panel_height = models.IntegerField(default=300)           # px, adjustable in dashboard

    last_status = models.CharField(max_length=50, choices=STATUS_TYPES, default="normal")
    last_value = models.FloatField(default=0.0)
    last_updated = models.DateTimeField(default=timezone.now)

    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to="sensor_images/", blank=True, null=True)

    # Optional general characteristics
    characteristic1 = models.CharField(max_length=200, blank=True, null=True)
    characteristic2 = models.CharField(max_length=200, blank=True, null=True)
    characteristic3 = models.CharField(max_length=200, blank=True, null=True)
    characteristic4 = models.CharField(max_length=200, blank=True, null=True)

    class Meta:
        ordering = ["sensor_id"]   # or ["id"], ["name"], whatever makes sense

    def __str__(self):
        return f"{self.sensor_id} ({self.get_sensor_type_display()})"


class SensorReading(models.Model):
    """
    Readings per sensor with computed moving averages.
    """
    sensor = models.ForeignKey(Sensor, on_delete=models.CASCADE, related_name="readings")

    # --- Raw values ---
    current_value = models.FloatField(null=True, blank=True)
    voltage = models.FloatField(null=True, blank=True)

    current_r = models.FloatField(null=True, blank=True)
    current_y = models.FloatField(null=True, blank=True)
    current_b = models.FloatField(null=True, blank=True)

    voltage_r = models.FloatField(null=True, blank=True)
    voltage_y = models.FloatField(null=True, blank=True)
    voltage_b = models.FloatField(null=True, blank=True)

    temperature = models.FloatField(null=True, blank=True)
    single_value = models.FloatField(null=True, blank=True)

    #timestamp = models.DateTimeField(default=timezone.now)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["sensor", "timestamp"],
                name="unique_sensor_timestamp"
            )
        ]
        indexes = [
            models.Index(fields=["sensor", "timestamp"]),
        ]

    def __str__(self):
        return f"{self.sensor.sensor_id} @ {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"

    ## --- Moving Averages ---
    #sma_50 = models.FloatField(null=True, blank=True)
    #ema_20 = models.FloatField(null=True, blank=True)
    #dma_100 = models.FloatField(null=True, blank=True)

    #def save(self, *args, **kwargs):
    #    """Save and compute moving averages."""
    #    super().save(*args, **kwargs)
    #    ##....Do not compute on every save, but run celery task instead......########
    #    #self.compute_moving_averages()

    #do not compute for every reading update....run task periodically
    #def compute_moving_averages(self):
    #        qs = (
    #            SensorReading.objects
    #            .filter(sensor=self.sensor)
    #            .order_by("timestamp")
    #            .values_list(
    #                "timestamp",
    #                "current_value",
    #                "current_r",
    #                "current_y",
    #                "current_b",
    #                "single_value",
    #                "temperature",
    #            )[:500]   # 🔥 limit for safety
    #        )

    #        if not qs:
    #            return

    #        df = pd.DataFrame(list(qs), columns=[
    #            "timestamp", "current_value", "current_r", "current_y",
    #            "current_b", "single_value", "temperature"
    #        ])

    #        s_type = self.sensor.sensor_type
    #        if s_type == "three_phase":
    #            df["signal"] = df[["current_r", "current_y", "current_b"]].mean(axis=1)
    #        elif s_type == "single_phase":
    #            df["signal"] = df["current_value"]
    #        elif s_type == "temperature":
    #            df["signal"] = df["temperature"]
    #        else:
    #            df["signal"] = df["single_value"]

    #        if df["signal"].isnull().all():
    #            return

    #        df["SMA50"] = df["signal"].rolling(window=50, min_periods=1).mean()
    #        df["EMA20"] = df["signal"].ewm(span=20, adjust=False).mean()
    #        df["DMA100"] = df["signal"].diff(periods=100)

    #        latest = df.iloc[-1]
    #        SensorReading.objects.filter(pk=self.pk).update(
    #            sma_50=latest["SMA50"],
    #            ema_20=latest["EMA20"],
    #            dma_100=latest["DMA100"],
    #        )



class PlcSensorBridge(models.Model):
    #SENSOR_TYPES = [
    #    ("single_phase", "Single Phase Motor"),
    #    ("three_phase", "Three Phase Motor"),
    #    ("temperature", "Temperature Sensor"),
    #    ("single_value", "Single Value Sensor"),
    #]
    SENSOR_FIELDS = [
        ("current_value", "Current (Single Phase)"),
        ("voltage", "Voltage (Single Phase)"),
        ("current_r", "R-Phase Current"),
        ("current_y", "Y-Phase Current"),
        ("current_b", "B-Phase Current"),
        ("voltage_r", "R-Phase Voltage"),
        ("voltage_y", "Y-Phase Voltage"),
        ("voltage_b", "B-Phase Voltage"),
        ("temperature", "Temperature"),
        ("single_value", "Single Value Sensor"),
    ]

    plcBridge_sensor = models.ForeignKey(Sensor, on_delete=models.SET_NULL, null=True, blank=True, related_name='sensor_bridge')
    plcBridge_drive = models.ForeignKey(DriveData, on_delete=models.SET_NULL, null=True, blank=True, related_name='drive_bridge')
    plcBridge_tag = models.ForeignKey(PlcTag, on_delete=models.SET_NULL, null=True, blank=True, related_name='tag_bridge')
    field_name = models.CharField(max_length=50, choices=SENSOR_FIELDS)

    class Meta:
        unique_together = ("plcBridge_sensor", "field_name")
        indexes = [
            models.Index(fields=["plcBridge_tag"]),
        ]

    def __str__(self):
        return f"{self.plcBridge_sensor.sensor_id}: {self.field_name} ← {self.plcBridge_tag.tag_name}"


class DashboardSlot(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    slot = models.PositiveIntegerField()
    sensor = models.ForeignKey(Sensor, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        unique_together = ("user", "slot")

    def __str__(self):
        return f"User {self.user.username} - Slot {self.slot} -> {self.sensor.sensor_id if self.sensor else 'Empty'}"


class UserDashboardPreference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    selected_sensors = models.JSONField(default=dict)

    def __str__(self):
        return f"Dashboard preferences for {self.user.username}"

class UserSensorOrder(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    order = models.TextField(default="[]")

    def get_order_list(self):
        try:
            return json.loads(self.order)
        except json.JSONDecodeError:
            return []

    def set_order_list(self, lst):
        self.order = json.dumps(lst)

class LoginOTP(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_valid(self):
        return self.created_at >= timezone.now() - datetime.timedelta(minutes=5)