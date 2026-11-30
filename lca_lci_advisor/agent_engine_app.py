"""Agent Runtime entrypoint on Gemini Enterprise Agent Platform (source-based deployment)."""

from vertexai.agent_engines import AdkApp

from .agent import app
from .runtime import build_memory_service, build_session_service

agent_engine = AdkApp(
    app=app,
    session_service_builder=build_session_service,
    memory_service_builder=build_memory_service,
)
