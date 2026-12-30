from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

DEVICE_ID_VALIDATOR = RegexValidator(r"^COL-\d{4}$", "Device id must look like COL-0007.")


class Animal(models.Model):
    tag = models.CharField(max_length=16, unique=True, help_text="Ear tag number, shown as #0007.")
    name = models.CharField(max_length=64, blank=True)
    species = models.CharField(max_length=32, default="cattle")
    simulated = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["tag"]

    def __str__(self):
        label = f"#{self.tag}" + (f" ({self.name})" if self.name else "")
        return label + (" [SIMULATED]" if self.simulated else "")


class Collar(models.Model):
    device_id = models.CharField(max_length=16, unique=True, validators=[DEVICE_ID_VALIDATOR])
    animal = models.OneToOneField(
        Animal, null=True, blank=True, on_delete=models.SET_NULL, related_name="collar"
    )

    class Meta:
        ordering = ["device_id"]

    def __str__(self):
        return self.device_id


class Treatment(models.Model):
    """A treatment the vet gave, written down by the farmer (the vet does not use the app)."""

    animal = models.ForeignKey(Animal, on_delete=models.CASCADE, related_name="treatments")
    alert = models.ForeignKey("alerts.Alert", null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="treatments", help_text="the alert it followed, if any")
    given_on = models.DateField(help_text="day the treatment started")
    illness = models.CharField(max_length=200, help_text="what she had, in the vet's words")
    treatment = models.CharField(max_length=500, help_text="what the vet gave: medicine, dose, days")
    vet_name = models.CharField(max_length=100, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-given_on", "-id"]

    def __str__(self):
        return f"#{self.animal.tag} {self.given_on}: {self.illness}"
