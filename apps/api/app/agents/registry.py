from __future__ import annotations

from collections.abc import Sequence

from app.agents.base import Agent, Intent, ProposalExecutor


class AgentRegistry:
    """Registry mapping intents and proposal kinds to specialist agent instances."""

    def __init__(self) -> None:
        self._intent_agents: dict[Intent, Agent] = {}
        self._proposal_agents: dict[str, ProposalExecutor] = {}

    def register_intent(self, intent: Intent, agent: Agent) -> None:
        """Bind a specialist agent to handle an Intent."""
        self._intent_agents[intent] = agent

    def register_proposal(self, kind: str, agent: ProposalExecutor) -> None:
        """Bind an executor agent to execute approved proposals of a given kind."""
        if not callable(getattr(agent, "execute_proposal", None)):
            raise TypeError(f"Agent for proposal kind {kind!r} must define execute_proposal")
        self._proposal_agents[kind] = agent

    def register(
        self,
        intent: Intent,
        agent: Agent,
        *,
        proposal_kinds: Sequence[str] = (),
    ) -> None:
        """Register an agent for an intent and optional proposal kinds."""
        self.register_intent(intent, agent)
        for kind in proposal_kinds:
            if not isinstance(agent, ProposalExecutor):
                raise TypeError(
                    f"Agent for proposal kind {kind!r} must implement execute_proposal"
                )
            self.register_proposal(kind, agent)

    def get_for_intent(self, intent: Intent) -> Agent | None:
        """Return the specialist agent registered for intent, or None."""
        return self._intent_agents.get(intent)

    def get_for_proposal(self, kind: str) -> ProposalExecutor | None:
        """Return the executor agent registered for proposal kind, or None."""
        return self._proposal_agents.get(kind)

    def registered_intents(self) -> frozenset[Intent]:
        """Return the set of intents currently backed by a registered agent."""
        return frozenset(self._intent_agents)

    def registered_proposal_kinds(self) -> frozenset[str]:
        """Return the set of proposal kinds currently backed by an executor."""
        return frozenset(self._proposal_agents)


def default_registry() -> AgentRegistry:
    """Return an empty registry; app.deps wires the specialist agents into it."""
    return AgentRegistry()
