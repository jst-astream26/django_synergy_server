# logstats/forms.py
from django import forms
from .models import ShiftLog
from .models import Event, DepartmentActivity, PlantLog, CauseChoice

#class CommonDepartmentForm(forms.Form):
#    department = forms.ChoiceField(
#        choices=DepartmentActivity._meta.get_field("department").choices,
#        required=True,
#        widget=forms.Select(attrs={"class": "form-select"})
#    )

class EventLiteForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ["event_type", "drive", "plc"]

class ActivityLiteForm(forms.ModelForm):
    class Meta:
        model = DepartmentActivity
        fields = ["department", "activity_type"]

#class ActivityLiteForm(forms.ModelForm):
#    department = forms.ChoiceField(
#        choices=DepartmentActivity.DEPARTMENT_CHOICES,
#        required=False
#    )

#    class Meta:
#        model = DepartmentActivity
#        fields = ["department", "activity_type"]


class CauseLiteForm(forms.ModelForm):
    class Meta:
        model = CauseChoice
        fields = ["category", "department_code"]

#class CauseLiteForm(forms.ModelForm):
#    department = forms.ChoiceField(
#        choices=CauseChoice.DEPARTMENT_CHOICES,
#        required=False
#    )

#    class Meta:
#        model = CauseChoice
#        fields = ["category", "department"]


class PlantLogCoreForm(forms.ModelForm):
    class Meta:
        model = PlantLog
        fields = ["start_time", "end_time", "remarks", "asset_line"]
        widgets = {
            "start_time": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M"
            ),
            "end_time": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M"
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["start_time"].input_formats = ["%Y-%m-%dT%H:%M"]
        self.fields["end_time"].input_formats = ["%Y-%m-%dT%H:%M"]


#class PlantLogCoreForm(forms.ModelForm):
#    class Meta:
#        model = PlantLog
#        fields = ["start_time", "end_time", "remarks"]
#        widgets = {
#            "start_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
#            "end_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
#        }



class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ["event_type", "drive", "plc"]


class ActivityForm(forms.ModelForm):
    class Meta:
        model = DepartmentActivity
        fields = ["department", "activity_type", "start_time", "end_time", "remarks"]


class MiscPlantLogForm(forms.ModelForm):
    class Meta:
        model = PlantLog
        fields = ["cause", "start_time", "end_time", "remarks"]

# logstats/forms.py
class ManualPlantLogForm(forms.ModelForm):

    # ===== Manual entry fields =====
    event_type = forms.CharField(
        required=False,
        label="Event",
        widget=forms.TextInput(attrs={"placeholder": "Enter event"})
    )

    activity_department = forms.ChoiceField(
        choices=DepartmentActivity.DEPARTMENT_CHOICES,
        required=False
    )

    activity_type = forms.CharField(
        required=False,
        label="Activity"
    )

    cause_category = forms.ChoiceField(
        choices=CauseChoice._meta.get_field("category").choices,
        required=False
    )

    cause_department = forms.ChoiceField(
        choices=DepartmentActivity.DEPARTMENT_CHOICES,
        required=False
    )

    class Meta:
        model = PlantLog
        fields = [
            "asset_state",
            "start_time",
            "end_time",
            "remarks",
        ]
        widgets = {
            "start_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "end_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "remarks": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned = super().clean()

        start = cleaned.get("start_time")
        end = cleaned.get("end_time")

        if start and end and end < start:
            self.add_error("end_time", "End time cannot be before start time")

        if not any([
            cleaned.get("asset_state"),
            cleaned.get("event_type"),
            cleaned.get("activity_type"),
            cleaned.get("cause_category"),
            cleaned.get("remarks"),
        ]):
            raise forms.ValidationError(
                "At least one of Asset State, Event, Activity, Cause or Remarks is required"
            )

        return cleaned

    def save(self, commit=True, shift_log=None, operator=None, supervisor=None):
        plantlog = super().save(commit=False)

        plantlog.shift_log = shift_log
        plantlog.operator = operator
        plantlog.supervisor = supervisor

        # ===== EVENT =====
        if self.cleaned_data.get("event_type"):
            event = Event.objects.create(
                event_type=self.cleaned_data["event_type"],
                drive=None,
                plc=None
            )
            plantlog.event = event

        # ===== DEPARTMENT ACTIVITY =====
        if self.cleaned_data.get("activity_type"):
            activity = DepartmentActivity.objects.create(
                department=self.cleaned_data.get("activity_department"),
                activity_type=self.cleaned_data["activity_type"],
                start_time=plantlog.start_time,
                end_time=plantlog.end_time,
                remarks=plantlog.remarks
            )
            plantlog.department_activity = activity

        # ===== CAUSE =====
        if self.cleaned_data.get("cause_category"):
            cause = CauseChoice.objects.create(
                category=self.cleaned_data["cause_category"],
                department_code=self.cleaned_data.get("cause_department")
            )
            plantlog.cause = cause

        if commit:
            plantlog.save()

        return plantlog




## logstats/forms.py
#class ManualPlantLogForm(forms.ModelForm):
#    class Meta:
#        model = PlantLog
#        fields = [
#            "event",
#            "department_activity",
#            "cause",
#            "start_time",
#            "end_time",
#            "remarks",
#        ]
#        widgets = {
#            "start_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
#            "end_time": forms.DateTimeInput(attrs={"type": "datetime-local"}),
#            "remarks": forms.Textarea(attrs={"rows": 3}),
#        }

#    def clean(self):
#        cleaned = super().clean()

#        start = cleaned.get("start_time")
#        end = cleaned.get("end_time")

#        if start and end and end < start:
#            self.add_error("end_time", "End time cannot be before start time")

#        if not any([
#            cleaned.get("event"),
#            cleaned.get("department_activity"),
#            cleaned.get("cause"),
#            cleaned.get("remarks"),
#        ]):
#            raise forms.ValidationError(
#                "At least one of Event, Activity, Cause or Remarks is required"
#            )

#        return cleaned


class ShiftKPIForm(forms.ModelForm):
    class Meta:
        model = ShiftLog
        fields = [
            "trip_a_line",
            "trip_b_line",
            "raw_water_level",
            "drinking_water_level",
            "dumpers_count",
        ]

    def clean(self):
        cleaned = super().clean()

        # Default empty numeric fields to 0
        for f in ["trip_a_line", "trip_b_line", "dumpers_count"]:
            cleaned[f] = cleaned.get(f) or 0

        return cleaned

