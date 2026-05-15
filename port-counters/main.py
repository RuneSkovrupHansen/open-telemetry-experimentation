import json
import os

from typing import Literal
from pydantic import BaseModel, Field

# Setup OpenTelemetry
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    AggregationTemporality,
    PeriodicExportingMetricReader,
)
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.metrics import (
    Counter,
    Histogram,
    ObservableCounter,
    ObservableGauge,
    ObservableUpDownCounter,
    UpDownCounter,
)
from opentelemetry.sdk.resources import Resource

resource = Resource(attributes={
    "service.name": "port-counters",
    "service.version": "1.0.0",
    "deployment.environment.name": "dev",
    "team": "observability",
})

# Datadog's OTLP metrics intake only accepts DELTA temporality.
delta_temporality = {
    Counter: AggregationTemporality.DELTA,
    UpDownCounter: AggregationTemporality.CUMULATIVE,
    Histogram: AggregationTemporality.DELTA,
    ObservableCounter: AggregationTemporality.DELTA,
    ObservableUpDownCounter: AggregationTemporality.CUMULATIVE,
    ObservableGauge: AggregationTemporality.CUMULATIVE,
}

exporter = OTLPMetricExporter(
    # EU site (datadoghq.eu). Use https://otlp.datadoghq.com/v1/metrics for US1.
    endpoint="https://otlp.datadoghq.eu/v1/metrics",
    headers={
        "dd-api-key": os.environ["DD_API_KEY"],
        "dd-otel-metric-config": '{"resource_attributes_as_tags": true}',
    },
    preferred_temporality=delta_temporality,
)


metric_reader = PeriodicExportingMetricReader(exporter=exporter)
provider = MeterProvider(metric_readers=[metric_reader], resource=resource)

metrics.set_meter_provider(provider)

port_counter = metrics.get_meter(__name__).create_counter(
    name="netbox.open_ports",
    description="Number of open ports",
    unit="1",
)

class PortEntry(BaseModel):
    team: Literal["a", "b", "c"]
    uptime: int = Field(ge=1, le=60, description="Uptime in days")

def send_email():
    ...

def parse_ports() -> None:
    ports: list[PortEntry] = []
    with open("ports.json", "r") as f:
        for entry in json.load(f):
            try:
                ports.append(PortEntry(**entry))
            except Exception as e:
                print(f"Error parsing entry {entry}: {e}")

    for port in ports:
        port_counter.add(1, {"port_team": port.team, "expired": port.uptime>=30})

def main():
    parse_ports()
    provider.force_flush()

if __name__ == "__main__":
    main()
