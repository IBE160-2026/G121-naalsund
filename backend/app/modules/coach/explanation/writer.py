"""`CoachExplanationWriter`: the grounded explanation and observation of a finished analysis (Story 4.3).

`write(result) -> ExplanationOut` builds `CoachFacts`, calls `CoachLLM.explain` under its own
`timeout_seconds` and checks the two parts separately; each part falls back to the `rules.yaml`
template on its own (the same text the worker's own fallback uses: `TemplateExplanationWriter`).

Explanation: the feel cues are put in the order of `facts.faults`, `ExplainOut(body, feel_cues,
based_on)` must pass `grounding_check(kind="explanation")`, and `body` + `"\\n\\n"` + each cue must stay
within `word_limits.explanation`. Pass: that text with the writer's `source` (`llm` or `mock`); else
the template text with `source="template"`.

Observation (independent of the explanation): none when the result has no observation; the
`template_text` unchanged in mock mode; else the model's non-blank `observation_text` when it passes
`grounding_check(kind="observation")`, else `template_text`. On an LLM failure both parts use their
templates.

Fallback reasons: `facts` (building the facts raised), `llm_unavailable | llm_timeout |
llm_invalid_output` (a `CoachLLMError`), `timeout` (the writer's own timeout), `error` (any other
exception), `grounding`, `word_limit`, `missing` (a blank body, or no observation text from the
model). Each fallback logs exactly one line, `event=explanation_fallback analysis_id=<id|None> part=<part> reason=<code>`,
never the text, an exception message, the key or an email.

No database session, no file access; never raises (only `asyncio.CancelledError` passes through).
The analysis ID comes from `swings.service.current_analysis_id()` (set by the worker) and is used only
for log lines; it never reaches the model's input.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Literal

from aicoach_engine import AnalysisResult, RuleTable

from app.modules.coach.facts import CoachFacts, build_coach_facts
from app.modules.coach.grounding import (
    BasedOnFact,
    ExplainOut,
    ObservationOut,
    count_words,
    grounding_check,
)
from app.modules.coach.llm import CoachLLM, CoachLLMError
from app.modules.swings.service import ExplanationOut, TemplateExplanationWriter, current_analysis_id

__all__ = ["CoachExplanationWriter", "WriterSource"]

log = logging.getLogger("app.coach.explanation")

WriterSource = Literal["llm", "mock"]
Part = Literal["explanation", "observation"]


class _Fallback(Exception):
    """A part falls back to its template with this reason code."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


def _log_fallback(analysis_id: str | None, part: Part, reason: str) -> None:
    log.warning("event=explanation_fallback analysis_id=%s part=%s reason=%s", analysis_id, part, reason)


class CoachExplanationWriter:
    """The Epic 4 `ExplanationWriter`: `CoachLLM` + grounding, the template for each failing part."""

    def __init__(
        self, llm: CoachLLM, rules: RuleTable, *, source: WriterSource, timeout_seconds: float
    ) -> None:
        self._llm = llm
        self._rules = rules
        self.source: WriterSource = source
        self.timeout_seconds = float(timeout_seconds)

    @property
    def llm(self) -> CoachLLM:
        return self._llm

    async def write(self, result: AnalysisResult) -> ExplanationOut:
        template = TemplateExplanationWriter(self._rules).render(result)
        current = current_analysis_id()
        analysis_id = str(current) if current is not None else None
        has_observation = result.observation is not None

        def all_template(reason: str) -> ExplanationOut:
            _log_fallback(analysis_id, "explanation", reason)
            if has_observation:
                _log_fallback(analysis_id, "observation", reason)
            return template

        try:
            facts = build_coach_facts(result, self._rules)
        except Exception:  # noqa: BLE001 - any facts error falls back to the template
            return all_template("facts")

        try:
            out = await self._explain(facts, analysis_id)
        except _Fallback as fallback:
            return all_template(fallback.reason)

        try:
            explanation_text = self._explanation(out, facts, analysis_id)
            source: Literal["llm", "mock", "template"] = self.source
        except _Fallback as fallback:
            _log_fallback(analysis_id, "explanation", fallback.reason)
            explanation_text, source = template.explanation_text, "template"
        except Exception:  # noqa: BLE001
            _log_fallback(analysis_id, "explanation", "error")
            explanation_text, source = template.explanation_text, "template"

        observation_text: str | None = None
        if has_observation:
            try:
                observation_text = self._observation(out, facts, analysis_id, template.observation_text)
            except _Fallback as fallback:
                _log_fallback(analysis_id, "observation", fallback.reason)
                observation_text = template.observation_text
            except Exception:  # noqa: BLE001
                _log_fallback(analysis_id, "observation", "error")
                observation_text = template.observation_text

        return ExplanationOut(explanation_text=explanation_text, observation_text=observation_text, source=source)

    async def _explain(self, facts: CoachFacts, analysis_id: str | None) -> ExplainOut:
        """`llm.explain` under the writer's own timeout; every failure becomes a `_Fallback`."""
        limit = asyncio.timeout(self.timeout_seconds)
        try:
            async with limit:
                out = await self._llm.explain(facts, analysis_id=analysis_id)
        except CoachLLMError as exc:
            raise _Fallback(f"llm_{exc.kind}") from None
        except TimeoutError:
            raise _Fallback("timeout" if limit.expired() else "error") from None
        except Exception:  # noqa: BLE001 - asyncio.CancelledError is a BaseException and passes through
            raise _Fallback("error") from None
        if not isinstance(out, ExplainOut):
            raise _Fallback("error")
        return out

    def _explanation(self, out: ExplainOut, facts: CoachFacts, analysis_id: str | None) -> str:
        if not out.body.strip():
            raise _Fallback("missing")
        order = {fault.key: index for index, fault in enumerate(facts.faults)}
        cues = sorted(out.feel_cues, key=lambda cue: order.get(cue.fault_key, len(order)))
        checked = ExplainOut(body=out.body, feel_cues=cues, based_on=out.based_on)
        if not grounding_check(checked, facts, "explanation", analysis_id=analysis_id).passed:
            raise _Fallback("grounding")
        text = "\n\n".join([out.body, *(cue.text for cue in cues)])
        if count_words(text) > facts.rule_table.word_limits.explanation:
            raise _Fallback("word_limit")
        return text

    def _observation(
        self, out: ExplainOut, facts: CoachFacts, analysis_id: str | None, template_text: str | None
    ) -> str | None:
        if self.source == "mock":
            return template_text
        text = out.observation_text
        if text is None or not text.strip():
            raise _Fallback("missing")
        checked = ObservationOut(text=text, based_on=[BasedOnFact(type="fact", key="observation")])
        if not grounding_check(checked, facts, "observation", analysis_id=analysis_id).passed:
            raise _Fallback("grounding")
        return text
