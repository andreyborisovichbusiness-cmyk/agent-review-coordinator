"""Optional single-turn reviewers built with the OpenAI Agents SDK."""

from collections.abc import Iterable

from agents import (
    Agent,
    ModelBehaviorError,
    ModelRefusalError,
    ModelSettings,
    OpenAIResponsesModel,
    RunConfig,
    Runner,
)
from openai import AsyncOpenAI

from .core import Assignment, InvalidReport, Report, Reviewer
from .provider import ReviewOutput, review_prompt
from .reviews import QUESTIONS, RefusedReport


def agents_reviewers(
    client: AsyncOpenAI, model: str, language: str, names: Iterable[str] = QUESTIONS
) -> dict[str, Reviewer]:
    """Use one tool-free Agent per invocation. The host owns the HTTP client."""
    if not model.strip():
        raise ValueError("provide a model")
    backend = OpenAIResponsesModel(model=model, openai_client=client)

    async def ask(doc: Assignment, question: str) -> Report:
        instructions, payload = review_prompt(doc, question, language)
        agent: Agent[None] = Agent(
            name=doc.reviewer,
            instructions=instructions,
            model=backend,
            model_settings=ModelSettings(store=False, max_tokens=1500),
            output_type=ReviewOutput,
        )
        try:
            result = await Runner.run(
                agent,
                payload,
                max_turns=1,
                run_config=RunConfig(tracing_disabled=True, trace_include_sensitive_data=False),
            )
        except ModelRefusalError as exc:
            raise RefusedReport("agent declined the review") from exc
        except ModelBehaviorError as exc:
            raise InvalidReport("invalid agent output") from exc
        parsed = result.final_output
        if not isinstance(parsed, ReviewOutput):
            raise InvalidReport("no completed review")
        for response in result.raw_responses:
            for item in response.output:
                if item.type == "message":
                    if any(c.type == "refusal" for c in item.content):
                        raise RefusedReport("agent declined the review")
                    if item.status != "completed":
                        raise InvalidReport("incomplete review")
        return Report(**parsed.model_dump())

    return dict.fromkeys(names, ask)
