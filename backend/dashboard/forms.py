from django import forms
from django.utils import timezone

from herd.models import Animal, Treatment


class AnimalNameForm(forms.ModelForm):
    class Meta:
        model = Animal
        fields = ["name"]


class TreatmentForm(forms.ModelForm):
    class Meta:
        model = Treatment
        fields = ["given_on", "illness", "treatment", "vet_name"]
        labels = {"given_on": "Day", "illness": "What she had", "treatment": "What the vet gave",
                  "vet_name": "Vet's name"}

    def clean_given_on(self):
        day = self.cleaned_data["given_on"]
        if day > timezone.localdate():
            raise forms.ValidationError("the day cannot be in the future")
        return day
