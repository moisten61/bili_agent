# from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
import random
import struct
import time
from contextlib import asynccontextmanager

from openinference.instrumentation.agno import AgnoInstrumentor
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import IdGenerator, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from runtime import env


class BiliIdGenerator(IdGenerator):
    """自定义的ID生成器，用于生成与Go版本逻辑一致的TraceID"""

    def generate_trace_id(self) -> int:
        return generate_trace_id()

    def generate_span_id(self) -> int:
        """生成SpanID，使用默认的随机生成方式"""
        return generate_span_id()


def generate_trace_id() -> int:
    """
    按照特定规则生成TraceID: hash字段 + 时间字段
    """
    # 生成high部分 (64位随机值) - 对应Go的highGen函数
    high = random.randint(0, 2**63 - 1)  # 使用63位随机数，与Go的rand.Int63()对应

    # 生成low部分 - 对应Go的lowGen函数
    b = bytearray(8)
    timestamp = int(time.time()) >> 8  # 时间戳右移8位
    rand_value = random.randint(0, 2**31 - 1)  # 使用31位随机数，与Go的rand.Int31()对应

    # Go代码: binary.BigEndian.PutUint32(b[:4], uint32(rand.Int31()))
    struct.pack_into(">I", b, 0, rand_value & 0xFFFFFFFF)  # 随机数放在前4字节

    # Go代码: binary.BigEndian.PutUint32(b[4:], uint32(time.Now().Unix())>>8)
    struct.pack_into(">I", b, 4, timestamp & 0xFFFFFFFF)  # 时间戳放在后4字节

    low = int.from_bytes(b, byteorder="big")

    # 与Go一致的生成方式 - 对应idGen函数
    # fmt.Sprintf("%016x%016x", highGen(), lowGen())
    trace_id_hex = f"{high:016x}{low:016x}"
    # 转换为整数以兼容OpenTelemetry
    trace_id = int(trace_id_hex, 16)
    print(f"Generated TraceID: {trace_id_hex}")
    return trace_id


def generate_span_id() -> int:
    """生成SpanID，使用随机生成方式"""
    span_id = random.randint(0, 2**64 - 1)
    print(f"Generated SpanID: {span_id:016x}")
    return span_id


endpoint = "http://uat-otel-collector-office.bilibili.co/v1/traces"
if env.is_prod():
    endpoint = "http://otel-collector.bilibili.co/v1/traces"
elif env.is_pre():
    endpoint = "http://otel-collector.bilibili.co/v1/traces"
elif env.is_uat():
    endpoint = "http://uat-otel-collector.bilibili.co/v1/traces"


# 全局 tracer provider，仅初始化一次
_tracer_provider: TracerProvider | None = None
_instrumentor: AgnoInstrumentor | None = None


def initialize_trace(app_id: str):
    """在应用启动时调用一次，初始化全局 tracer provider 和 instrumentation"""
    global _tracer_provider, _instrumentor

    if _tracer_provider is not None:
        return  # 已经初始化过了

    id_generator = BiliIdGenerator()
    resource = Resource.create({"service.name": app_id})
    _tracer_provider = TracerProvider(resource=resource, id_generator=id_generator)
    otlp_exporter = OTLPSpanExporter(endpoint)
    _tracer_provider.add_span_processor(SimpleSpanProcessor(otlp_exporter))

    # 设置全局 tracer provider
    trace.set_tracer_provider(_tracer_provider)

    # 初始化 instrumentation
    _instrumentor = AgnoInstrumentor()
    _instrumentor.instrument(tracer_provider=_tracer_provider)


@asynccontextmanager
async def trace_context(response_id: str, trace_id: int | None = None):
    """为每个请求创建一个 span 并设置 response.id 属性"""
    if _tracer_provider is None:
        raise RuntimeError("Trace not initialized. Call initialize_trace() first.")

    tracer = trace.get_tracer(__name__)
    context = None
    if trace_id:
        span_context = trace.SpanContext(
            trace_id=trace_id,
            span_id=generate_span_id(),
            is_remote=True,
            trace_flags=trace.TraceFlags(trace.TraceFlags.SAMPLED),
        )
        context = trace.set_span_in_context(trace.NonRecordingSpan(span_context))

    with tracer.start_as_current_span(
        "request", kind=trace.SpanKind.SERVER, context=context
    ) as span:
        span.set_attribute("response.id", response_id)
        try:
            yield span
            span.set_status(trace.Status(trace.StatusCode.OK))
        except Exception as exc:
            span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc)))
            raise exc
