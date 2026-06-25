# drives/forms.py
from django import forms

class LogReasonForm(forms.Form):
    start_time = forms.DateTimeField(required=False)
    end_time = forms.DateTimeField(required=False)
    reason = forms.CharField(widget=forms.Textarea(attrs={"rows":4}), required=False)
