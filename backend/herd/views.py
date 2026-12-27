from django.db import transaction
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from telemetry.auth import IngestTokenAuthentication, IngestTokenPermission

from .models import DEVICE_ID_VALIDATOR, Animal, Collar


class AnimalRegisterSerializer(serializers.Serializer):
    tag = serializers.RegexField(r"^[0-9]{4}$")
    name = serializers.CharField(max_length=64, allow_blank=True, required=False, default="")
    species = serializers.CharField(max_length=32, required=False, default="cattle")
    device_id = serializers.CharField(max_length=16, validators=[DEVICE_ID_VALIDATOR])
    simulated = serializers.BooleanField()


class AnimalRegisterView(APIView):
    """POST /api/herd/animals/ — idempotent registration (DATA_CONTRACT §3)."""

    authentication_classes = [IngestTokenAuthentication]
    permission_classes = [IngestTokenPermission]

    def post(self, request):
        ser = AnimalRegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        with transaction.atomic():
            animal, created = Animal.objects.update_or_create(
                tag=d["tag"],
                defaults={"name": d["name"], "species": d["species"], "simulated": d["simulated"]},
            )
            Collar.objects.filter(animal=animal).exclude(device_id=d["device_id"]).update(animal=None)
            collar, _ = Collar.objects.get_or_create(device_id=d["device_id"])
            collar.animal = animal
            collar.save()
        return Response(
            {"tag": animal.tag, "device_id": collar.device_id, "created": created},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
