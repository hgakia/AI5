"""Agent graph for LCA & LCI YouTube Investment Advisor (Coordinator + Specialists + 4-step Pipeline)."""

from __future__ import annotations

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.tools import VertexAiSearchTool
from google.adk.tools.preload_memory_tool import PreloadMemoryTool
from google.genai import types

from .config import build_model, get_settings
from .prompts import (
    ANALYST_INSTRUCTION,
    COLLECTOR_INSTRUCTION,
    CONSTITUTION,
    CRITIC_INSTRUCTION,
    KNOWLEDGE_INSTRUCTION,
    PUBLISHER_INSTRUCTION,
    QUICK_DATA_INSTRUCTION,
)
from .schemas import CriticVerdict
from .tools.investment_tools import (
    calculate_lca_lci_cdb_equivalence_tool,
    calculate_weighted_investment_ranking_tool,
    list_supported_lca_lci_filters_tool,
)
from .tools.mcp_youtube import (
    YOUTUBE_LCA_LCI_DATA_TOOLS,
    YOUTUBE_LCA_LCI_REFERENCE_TOOLS,
    build_youtube_lca_lci_toolset,
)

_DETERMINISTIC = types.GenerateContentConfig(temperature=0.1)
_NO_TRANSFER = {"disallow_transfer_to_parent": True, "disallow_transfer_to_peers": True}
_ANALYTICAL = types.GenerateContentConfig(temperature=0.3)


def build_knowledge_agent() -> LlmAgent:
    settings = get_settings()
    tools: list = [build_youtube_lca_lci_toolset(YOUTUBE_LCA_LCI_REFERENCE_TOOLS)]
    if settings.vertex_search_datastore:
        tools.append(
            VertexAiSearchTool(
                data_store_id=settings.vertex_search_datastore,
                max_results=5,
                bypass_multi_tools_limit=True,
            )
        )
    return LlmAgent(
        **_NO_TRANSFER,
        name="knowledge_agent",
        description=(
            "Explains Brazilian LCA/LCI rules, IR exemption, CDB gross-up math, CMN 5.119/2024 "
            "lockups, FGC limits, Basileia/Imobilização and monitored YouTube/BCB sources."
        ),
        model=build_model(settings.models.router),
        static_instruction=CONSTITUTION,
        instruction=KNOWLEDGE_INSTRUCTION,
        tools=tools,
        generate_content_config=_DETERMINISTIC,
    )


def build_quick_data_agent() -> LlmAgent:
    settings = get_settings()
    return LlmAgent(
        **_NO_TRANSFER,
        name="quick_data_agent",
        description=(
            "Fast factual lookups of one LCA/LCI pillar (weekly videos, single issuer Basileia/FGC, "
            "or deterministic LCA/LCI vs. CDB tax equivalence calculation)."
        ),
        model=build_model(settings.models.collector),
        static_instruction=CONSTITUTION,
        instruction=QUICK_DATA_INSTRUCTION,
        tools=[
            PreloadMemoryTool(),
            build_youtube_lca_lci_toolset(YOUTUBE_LCA_LCI_DATA_TOOLS),
            list_supported_lca_lci_filters_tool,
            calculate_lca_lci_cdb_equivalence_tool,
        ],
        generate_content_config=_DETERMINISTIC,
    )


def build_report_pipeline() -> SequentialAgent:
    settings = get_settings()

    collector = LlmAgent(
        **_NO_TRANSFER,
        name="youtube_data_collector",
        description=(
            "Retrieves weekly YouTube videos, extracted LCA/LCI offers, CDB gross-up metrics, "
            "issuer Basileia/FGC solvency and CMN lockup data via MCP."
        ),
        model=build_model(settings.models.collector),
        static_instruction=CONSTITUTION,
        instruction=COLLECTOR_INSTRUCTION,
        tools=[
            PreloadMemoryTool(),
            build_youtube_lca_lci_toolset(YOUTUBE_LCA_LCI_DATA_TOOLS),
            list_supported_lca_lci_filters_tool,
        ],
        output_key="collected_data",
        generate_content_config=_DETERMINISTIC,
    )
    analyst = LlmAgent(
        **_NO_TRANSFER,
        name="fixed_income_analyst",
        description=(
            "Senior Brazilian fixed-income analyst (Gemini Pro) that ranks weekly LCA/LCI offers, "
            "runs custom-weighted rankings and highlights Basileia/FGC/CMN trade-offs."
        ),
        model=build_model(settings.models.analyst),
        static_instruction=CONSTITUTION,
        instruction=ANALYST_INSTRUCTION,
        tools=[
            calculate_weighted_investment_ranking_tool,
            calculate_lca_lci_cdb_equivalence_tool,
        ],
        output_key="analysis_draft",
        generate_content_config=_ANALYTICAL,
        include_contents="default",
    )
    critic = LlmAgent(
        **_NO_TRANSFER,
        name="quality_critic",
        description=(
            "LLM-as-judge that verifies every rate, CDB equivalence, Basileia ratio, CMN lockup, "
            "YouTube link, FGC warning and CVM educational disclaimer against MCP tool outputs."
        ),
        model=build_model(settings.models.critic),
        static_instruction=CONSTITUTION,
        instruction=CRITIC_INSTRUCTION,
        output_schema=CriticVerdict,
        output_key="critic_verdict",
        include_contents="default",
        generate_content_config=_DETERMINISTIC,
    )
    publisher = LlmAgent(
        **_NO_TRANSFER,
        name="report_publisher",
        description="Applies critic fixes and presents the final audited weekly LCA/LCI report.",
        model=build_model(settings.models.critic),
        static_instruction=CONSTITUTION,
        instruction=PUBLISHER_INSTRUCTION,
        output_key="final_report",
        include_contents="none",
        generate_content_config=_DETERMINISTIC,
    )
    return SequentialAgent(
        name="report_pipeline",
        description=(
            "Weekly 4-pillar LCA & LCI rankings from YouTube videos, custom-weighted fixed-income "
            "comparisons, credit-risk audits and weekly executive digests."
        ),
        sub_agents=[collector, analyst, critic, publisher],
    )
