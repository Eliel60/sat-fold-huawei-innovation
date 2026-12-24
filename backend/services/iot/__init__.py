"""Device ingestion (IoTDA).

- local:  the collar / simulator POSTs DATA_CONTRACT messages to /api/telemetry/.
- huawei: the collar publishes over MQTTS to IoTDA; an IoTDA data forwarding rule
          (HTTP push) POSTs a notification to /api/iotda/push/, handled by `huawei.py`.
"""
