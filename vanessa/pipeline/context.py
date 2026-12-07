import time
from dataclasses import dataclass, field
from typing import Literal

from vanessa.config.channels import ChannelProfile, load_channel_profile
from vanessa.config.content import MemeDefContent
from vanessa.core.hermes_pending import PendingLookup
from vanessa.core.messages import ContextBlock, ContextMessage, StoredMessage, WebResult
from vanessa.core.session.chat_session_state import ChatSessionState
from vanessa.core.turn import ChatTurnInput, ConversationTurnResult
from vanessa.knowledge.metrics.retriever import SenderProfile
from vanessa.knowledge.metrics.schema import PersonMetrics
from vanessa.knowledge.schema import KnowledgeBlock
from vanessa.pipeline.decision.models import DecisionResult
from vanessa.pipeline.decision.turn_plan import TurnPlan
from vanessa.pipeline.proxy.mode import TurnProxyMode


@dataclass
class TurnPipelineContext:
    turn: ChatTurnInput
    started: float = field(default_factory=time.perf_counter)
    user_msg: StoredMessage | None = None
    sender_name: str = ""
    session: ChatSessionState | None = None
    recent: list[ContextMessage] = field(default_factory=list)
    planner_skipped: bool = False
    turn_plan: TurnPlan | None = None
    decision: DecisionResult | None = None
    context_blocks: list[ContextBlock] = field(default_factory=list)
    humor_quotes: list[str] = field(default_factory=list)
    knowledge_blocks: list[KnowledgeBlock] = field(default_factory=list)
    # Live web search results (the "googling" skill), fetched by the Retrieve
    # stage when the planner flagged the turn and injected into the compose
    # prompt as a "live web results" block.
    web_blocks: list[WebResult] = field(default_factory=list)
    # Hermes ask outcome from the Retrieve stage: "asked" (task queued for the
    # worker, Vanessa promises a later answer), "deferred" (the same task, but
    # the addressee is an agent: the late answer is the ONLY reply), "offline"
    # (health check failed), "answered" (a result posted lately already answers
    # it, nothing queued), "pending" (no new ask, but the sender's earlier
    # lookup still runs), None (not requested).
    hermes_status: (
        Literal["asked", "deferred", "offline", "answered", "pending"] | None
    ) = None
    # The sender's lookups that still run in this chat (set by the gate):
    # the planner decides whether this message stops one.
    hermes_pending: tuple[PendingLookup, ...] = ()
    # Compose directive for a schedule request (add / list / cancel a post
    # Vanessa schedules for herself); None when the turn has none.
    schedule_note: str | None = None
    meme_blocks: list[MemeDefContent] = field(default_factory=list)
    meme_menu: list[MemeDefContent] = field(default_factory=list)
    sender_profile: SenderProfile | None = None
    # Loop-repetition signal from the gate: how deep the same-topic loop is and
    # how annoyed Vanessa is (drives LowAttitudeRule + the cold compose note).
    loop_strength: int = 0
    annoyance: float = 0.0
    reply: str | None = None
    # When the compose stage decides to refuse the answer (repeated same-sender
    # message / spam, or the model returned an empty "stay silent" reply), the
    # orchestrator finalizes the turn as an IGNORE via ``FinalizeStage.skip``
    # with this reason instead of sending a reply.
    refuse_reason: str | None = None
    # When the compose model picks a photo from the album, the resolved Telegram
    # file_id of the photo to re-send (via the [photo:<index>] marker).
    photo_file_id: str | None = None
    # Base64 data URL of the same photo (the stored bytes) — lets the bot fall
    # back to an upload when the Telegram file_id is stale at delivery time.
    photo_data_url: str | None = None
    result: ConversationTurnResult | None = None
    plan_ms: float = 0.0
    decision_ms: float = 0.0
    # Latency of the lightweight pre-planner Decision Gate (reaction classifier).
    reaction_gate_ms: float = 0.0
    # Live web-search latency (only set when the turn was flagged for search).
    web_ms: float = 0.0
    llm_ms: float = 0.0
    scene_description: str | None = None
    outbound_chat_id: int | None = None
    outbound_text: str | None = None
    # An agent's question for the owner, or the owner's DM turn.
    proxy: TurnProxyMode = field(default_factory=TurnProxyMode)
    # Another bot wrote Vanessa's name in text (see bot_peer.bot_names_vanessa).
    bot_mentions_name: bool = False
    # Text the compose model wrote for the owner's DM (proxy questions only).
    owner_dm_text: str | None = None

    @property
    def profile(self) -> ChannelProfile:
        return load_channel_profile(self.turn.channel)

    @property
    def context_count(self) -> int:
        return sum(len(block.messages) for block in self.context_blocks)

    @property
    def sender_metrics(self) -> PersonMetrics | None:
        return self.sender_profile.metrics if self.sender_profile else None
