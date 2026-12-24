from django import forms

from .models import LabSample

DT = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


class SampleForm(forms.ModelForm):
    class Meta:
        model = LabSample
        fields = ["sample_type", "test", "tested_for", "lab_name", "taken_at", "note"]
        widgets = {"taken_at": DT,
                   "tested_for": forms.TextInput(attrs={"placeholder": "e.g. foot-and-mouth disease"}),
                   "lab_name": forms.TextInput(attrs={"placeholder": "Laboratory"}),
                   "note": forms.TextInput(attrs={"placeholder": "Note (optional)"})}
        labels = {"taken_at": "Taken at (your local time)", "tested_for": "Tested for"}


class ResultForm(forms.Form):
    result = forms.ChoiceField(choices=LabSample.RESULTS)
    result_at = forms.DateTimeField(required=False, widget=DT, label="Result date")
    note = forms.CharField(required=False, max_length=500,
                           widget=forms.TextInput(attrs={"placeholder": "Lab comment (optional)"}))
