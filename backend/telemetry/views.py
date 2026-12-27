import json
import logging

from django.conf import settings
from django.http import Http404, JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from services.iot import huawei, local

from .auth import IngestTokenAuthentication, IngestTokenPermission
from .ingest import store_messages
from .models import Measurement

logger = logging.getLogger("telemetry")


class TelemetryIngestView(APIView):
    """POST /api/telemetry/ — local ingestion (DATA_CONTRACT §2).

    Always available: also used to upload history in bulk when IOT_BACKEND=huawei.
    """

    authentication_classes = [IngestTokenAuthentication]
    permission_classes = [IngestTokenPermission]

    def post(self, request):
        result = store_messages(local.messages_from_body(request.data))
        code = status.HTTP_201_CREATED if result.stored else status.HTTP_200_OK
        return Response(result.as_dict(), status=code)


@method_decorator(csrf_exempt, name="dispatch")
class IotdaPushView(View):
    """POST /api/iotda/push/ — notification from an IoTDA data forwarding rule.

    Enabled only when IOT_BACKEND=huawei. IoTDA expects `200 OK`; a timeout (15 s) or a 5xx
    discards the message (see services/iot/huawei.py for sources).
    """

    def post(self, request):
        if settings.IOT_BACKEND != "huawei":
            raise Http404("IoTDA push is disabled (IOT_BACKEND is not 'huawei').")
        try:
            huawei.verify_signature(
                request.headers, settings.IOTDA_PUSH_TOKEN, settings.IOTDA_PUSH_MAX_SKEW_S
            )
            try:
                notification = json.loads(request.body)
            except (json.JSONDecodeError, UnicodeDecodeError):
                raise huawei.PushRejected("Body is not JSON.")
            message = huawei.message_from_notification(notification)
        except huawei.PushRejected as exc:
            logger.warning("IoTDA push rejected (%s): %s", exc.status, exc)
            return JsonResponse({"error": str(exc)}, status=exc.status)

        if message is None:
            return JsonResponse({"stored": 0, "duplicates": 0, "ignored": 1})
        try:
            result = store_messages([message], source=Measurement.SOURCE_IOTDA)
        except serializers.ValidationError as exc:
            logger.warning("IoTDA push invalid message: %s", exc.detail)
            return JsonResponse({"error": exc.detail}, status=400)
        logger.info("IoTDA push %s: %s", message.get("device_id"), result.as_dict())
        return JsonResponse(result.as_dict(), status=200)
