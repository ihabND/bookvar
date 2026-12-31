"""Shows every model call in a trace viewer such as Phoenix. Off unless OTEL_EXPORTER_OTLP_ENDPOINT is set."""
import os

from opentelemetry import trace

tracer = trace.get_tracer("book-simplifier")


def start() -> None:
    """The exporter reads the address from OTEL_EXPORTER_OTLP_ENDPOINT itself."""
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": "book-simplifier"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)


def span(name: str, **attributes):
    return tracer.start_as_current_span(name, attributes=attributes)


def add(**numbers: int) -> None:
    """Adds to the numbers of the current span: one question can need two calls."""
    current = trace.get_current_span()
    before = getattr(current, "attributes", None) or {}
    current.set_attributes({name: before.get(name, 0) + number for name, number in numbers.items()})
