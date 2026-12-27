"""Pastures (virtual fences) and fence alerts (DATA_CONTRACT §11).

A fence alert means "this animal's collar is outside every pasture". It is about where the
animal is, not about its health.
"""
import math

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from herd.models import Animal


def validate_polygon(value):
    if not isinstance(value, list) or len(value) < 3:
        raise ValidationError("A pasture needs at least 3 points [[lat, lon], ...].")
    for p in value:
        if (not isinstance(p, (list, tuple)) or len(p) != 2
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                           for v in p)
                or not -90 <= p[0] <= 90 or not -180 <= p[1] <= 180):
            raise ValidationError(f"Invalid point {p!r}: expected [lat, lon] in degrees.")


class Pasture(models.Model):
    name = models.CharField(max_length=80)
    polygon = models.JSONField(validators=[validate_polygon],
                               help_text='Corners in order: [[lat, lon], [lat, lon], ...]')
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def contains(self, lat, lon):
        """Ray casting on lat/lon (fine for pasture-sized areas, not across the antimeridian)."""
        inside = False
        pts = self.polygon
        j = len(pts) - 1
        for i in range(len(pts)):
            (yi, xi), (yj, xj) = pts[i], pts[j]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
        return inside


class FenceBreach(models.Model):
    animal = models.ForeignKey(Animal, on_delete=models.PROTECT, related_name="fence_breaches")
    opened_at = models.DateTimeField()
    last_outside_at = models.DateTimeField()
    lat = models.FloatField()
    lon = models.FloatField()
    simulated = models.BooleanField()
    closed_at = models.DateTimeField(null=True, blank=True)  # back inside: closed automatically
    sms_text = models.CharField(max_length=160, blank=True)
    sms_sent_at = models.DateTimeField(null=True, blank=True)
    sms_error = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-opened_at"]
        constraints = [
            models.UniqueConstraint(fields=["animal"], condition=Q(closed_at__isnull=True),
                                    name="one_open_breach_per_animal")
        ]

    def __str__(self):
        state = "open" if self.closed_at is None else "closed"
        return f"Fence alert #{self.pk} animal #{self.animal.tag} ({state})"

    @property
    def is_open(self):
        return self.closed_at is None
