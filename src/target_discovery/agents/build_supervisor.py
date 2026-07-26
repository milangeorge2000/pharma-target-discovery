from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq

from target_discovery.config.harness_config import HarnessConfig
from target_discovery.config.prompts import (
    CLINICAL_TRIALS_AGENT_PROMPT,
    DRUG_REPURPOSING_AGENT_PROMPT,
    OPEN_TARGETS_AGENT_PROMPT,
    PUBMED_AGENT_PROMPT,
)
from target_discovery.config.settings import settings
from target_discovery.tools.clinical_trials_tools import get_trial_details, search_trials
from target_discovery.tools.drug_tools import search_drugcentral, search_openfda
from target_discovery.tools.open_targets_tools import get_target_info, query_target_disease
from target_discovery.tools.pubmed_tools import fetch_abstract, search_pubmed

logger = logging.getLogger(__name__)


def build_llm() -> ChatGroq:
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY not set in environment")
    return ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        temperature=0.1,
        max_tokens=4000,
    )


def build_pubmed_sub_agent(llm: BaseChatModel, disease: str) -> Any:
    prompt = PUBMED_AGENT_PROMPT.replace("{disease}", disease)
    return create_deep_agent(
        model=llm,
        tools=[search_pubmed, fetch_abstract],
        system_prompt=prompt,
        name="pubmed-literature-agent",
    )


def build_open_targets_sub_agent(llm: BaseChatModel, disease: str) -> Any:
    prompt = OPEN_TARGETS_AGENT_PROMPT.replace("{disease}", disease)
    return create_deep_agent(
        model=llm,
        tools=[query_target_disease, get_target_info],
        system_prompt=prompt,
        name="open-targets-agent",
    )


def build_trials_sub_agent(llm: BaseChatModel, disease: str) -> Any:
    prompt = CLINICAL_TRIALS_AGENT_PROMPT.replace("{disease}", disease)
    return create_deep_agent(
        model=llm,
        tools=[search_trials, get_trial_details],
        system_prompt=prompt,
        name="clinical-trials-agent",
    )


def build_drug_sub_agent(llm: BaseChatModel, disease: str) -> Any:
    prompt = DRUG_REPURPOSING_AGENT_PROMPT.replace("{disease}", disease)
    return create_deep_agent(
        model=llm,
        tools=[search_drugcentral, search_openfda],
        system_prompt=prompt,
        name="drug-repurposing-agent",
    )


def load_skills(config: HarnessConfig) -> list[str]:
    skills_dir = Path(__file__).parent.parent / "skills"
    loaded = []
    for skill_file in config.skill_files:
        path = skills_dir / skill_file
        if path.exists():
            content = path.read_text()
            loaded.append(content)
            logger.info(f"Loaded skill: {skill_file}")
        else:
            logger.warning(f"Skill file not found: {path}")
    return loaded


def build_supervisor_agent(
    disease: str,
    config: HarnessConfig,
) -> Any:
    llm = build_llm()
    sub_agents = [
        build_pubmed_sub_agent(llm, disease),
        build_open_targets_sub_agent(llm, disease),
        build_trials_sub_agent(llm, disease),
        build_drug_sub_agent(llm, disease),
    ]

    prompt_template = config.supervisor_prompt
    prompt = prompt_template.replace("{disease}", disease)
    for addition in config.prompt_additions:
        prompt += f"\n\n## Additional Instruction\n{addition}"
    prompt += "\n\n## Skills\n"
    for skill_text in load_skills(config):
        prompt += f"\n---\n{skill_text}\n---\n"

    enabled_tools = []
    all_tools = {
        "pubmed": [search_pubmed, fetch_abstract],
        "open_targets": [query_target_disease, get_target_info],
        "clinical_trials": [search_trials, get_trial_details],
        "drugcentral": [search_drugcentral],
        "openfda": [search_openfda],
    }
    for tool_name in config.tools_enabled:
        if tool_name in all_tools:
            enabled_tools.extend(all_tools[tool_name])

    agent = create_deep_agent(
        model=llm,
        tools=enabled_tools,
        subagents=sub_agents,
        system_prompt=prompt,
        name=f"target-discovery-supervisor-{disease.lower().replace(' ', '-')}",
    )
    logger.info(
        f"Built supervisor agent for '{disease}' with "
        f"{len(sub_agents)} sub-agents and {len(enabled_tools)} tools"
    )
    return agent
