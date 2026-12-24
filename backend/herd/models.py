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
