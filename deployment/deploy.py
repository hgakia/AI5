"""Deploys (or updates) the LCA & LCI YouTube Investment Advisor on Vertex AI Agent Runtime."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DISPLAY_NAME = os.getenv("AGENT_DISPLAY_NAME", "lca-lci-youtube-advisor")
REQUIREMENTS_FILE = "requirements.txt"
ENTRYPOINT_MODULE = "lca_lci_advisor.agent_engine_app"
ENTRYPOINT_OBJECT = "agent_engine"


def load_environment() -> None:
    project = os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("PROJECT_ID")
    candidates = [os.getenv("DEPLOY_ENV_FILE")]
    if project:
        candidates.append(str(ROOT / "deployment" / "environments" / f"{project}.env"))
    envs = sorted((ROOT / "deployment" / "environments").glob("*.env"))
    if not project and len(envs) == 1:
        candidates.append(str(envs[0]))
    for candidate in filter(None, candidates):
        path = Path(candidate)
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip() and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())
            return
    sys.exit("No environment file found. Configure deployment/environments/<project>.env or DEPLOY_ENV_FILE.")


def get_client():
    import vertexai

    return vertexai.Client(
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1"),
    )


def find_engine(client) -> str | None:
    matches = [
        e.api_resource.name
        for e in client.agent_engines.list(config={"filter": f'display_name="{DISPLAY_NAME}"'})
    ]
    if len(matches) > 1:
        sys.exit(f"Ambiguous: {len(matches)} Agent Runtime instances named '{DISPLAY_NAME}': {matches}")
    return matches[0] if matches else None


def _runtime_env() -> dict[str, str]:
    keys = [
        "REPORTS_BUCKET",
        "LCA_LCI_MCP_URL_SECRET_ID",
        "MODEL_ARMOR_TEMPLATE",
        "VERTEX_SEARCH_DATASTORE",
    ]
    env = {k: os.environ[k] for k in keys if os.getenv(k)}
    env.update(
        {
            "GOOGLE_GENAI_USE_VERTEXAI": "TRUE",
            "PII_REDACTION_MODE": "dlp",
            "LOG_LEVEL": "INFO",
            "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY": "true",
            "OTEL_SEMCONV_STABILITY_OPT_IN": "gen_ai_latest_experimental",
            "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "NO_CONTENT",
            "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": "false",
        }
    )
    return env


def _smoke_test(client, name: str, query: str) -> None:
    remote = client.agent_engines.get(name=name)

    async def _run():
        session = await remote.async_create_session(user_id="cli-tester")
        async for event in remote.async_stream_query(
            user_id="cli-tester", session_id=session["id"], message=query
        ):
            for part in (event.get("content") or {}).get("parts", []):
                if part.get("text"):
                    print(f"[{event.get('author')}] {part['text']}")

    asyncio.run(_run())


def deploy(client, existing: str | None) -> str:
    from google.protobuf import json_format
    from vertexai._genai import _agent_engines_utils as ae_utils

    from lca_lci_advisor.agent_engine_app import agent_engine

    class_methods = [
        json_format.MessageToDict(spec)
        for spec in ae_utils._generate_class_methods_spec_or_raise(
            agent=agent_engine,
            operations=ae_utils._get_registered_operations(agent=agent_engine),
        )
    ]
    os.chdir(ROOT)
    config = {
        "display_name": DISPLAY_NAME,
        "description": "Multi-agent weekly Brazilian YouTube analyst for top LCA & LCI fixed-income investments (4 Pillars + MCP).",
        "source_packages": ["lca_lci_advisor", REQUIREMENTS_FILE],
        "entrypoint_module": ENTRYPOINT_MODULE,
        "entrypoint_object": ENTRYPOINT_OBJECT,
        "requirements_file": REQUIREMENTS_FILE,
        "class_methods": class_methods,
        "agent_framework": "google-adk",
        "service_account": os.environ["AGENT_SERVICE_ACCOUNT"],
        "env_vars": _runtime_env(),
        "min_instances": int(os.getenv("AGENT_MIN_INSTANCES", "1")),
        "max_instances": int(os.getenv("AGENT_MAX_INSTANCES", "5")),
        "labels": {"app": "lca-lci-advisor", "managed-by": "deploy-py"},
    }
    if existing:
        print(f"Updating {existing} ...")
        remote = client.agent_engines.update(name=existing, config=config)
    else:
        print("Creating Agent Runtime instance (this takes a few minutes) ...")
        remote = client.agent_engines.create(config=config)
    return remote.api_resource.name


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--delete", action="store_true")
    parser.add_argument("--print-name", action="store_true")
    parser.add_argument("--test", metavar="QUERY")
    args = parser.parse_args()

    load_environment()
    client = get_client()
    existing = find_engine(client)

    if args.print_name:
        print(existing or "")
        return
    if args.delete:
        if existing:
            client.agent_engines.delete(name=existing, force=True)
            print(f"Deleted {existing}")
        return
    if args.test:
        if not existing:
            sys.exit("No deployment found. Run without --test first.")
        _smoke_test(client, existing, args.test)
        return

    name = deploy(client, existing)
    location = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1")
    print(f"Deployed: {name}")
    print(
        "Console: https://console.cloud.google.com/vertex-ai/agents/agent-engines/"
        f"locations/{location}/agent-engines/{name.split('/')[-1]}"
        f"?project={os.environ['GOOGLE_CLOUD_PROJECT']}"
    )


if __name__ == "__main__":
    main()
