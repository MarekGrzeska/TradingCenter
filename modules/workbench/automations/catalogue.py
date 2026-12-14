"""What a run may be given: the closed set of tools an automation's profile is chosen from (`automations-catalogue`).

A tool is in this set because a run reads with it, draws with it, saves its result with it, asks the operator with it, or
— the research tools — writes and tests its own automation's strategies. Nothing that writes to an account, sends a
message, runs or changes a team, writes an alert rule, a skill or an automation, or opens a shell is here, and a profile
naming one is refused at save — so no automation can be given it, whatever its skill says. A profile with a research tool
is given no tool that reads what strangers wrote — the web, posts, videos, prediction markets (`mixed`): such text never
meets a strategy write in one run.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RunTool:
    name: str
    surface: str
    description: str


def _surface(server: str, description: str, *tools: str) -> list[RunTool]:
    return [RunTool(name=f"mcp__{server}__{tool}", surface=server, description=description) for tool in tools]


# The names are Claude Code's: `mcp__<server>__<tool>` for a surface of this system, the bare name for its own tools.
RUN_TOOLS: tuple[RunTool, ...] = (
    RunTool("WebFetch", "claude-code", "read a web page or download a file the run then reads"),
    RunTool("WebSearch", "claude-code", "search the web"),
    RunTool("Read", "claude-code", "read a file of the run's skill, or one WebFetch downloaded"),
    RunTool("Glob", "claude-code", "list the run's skill files"),
    RunTool("Grep", "claude-code", "search the run's skill files"),
    *_surface(
        "tc-market", "candles, indicators and levels from the archive",
        "get_candles", "get_last_price", "compute_indicators", "describe_coverage", "describe_indicator",
        "levels_near_price", "list_indicators", "list_tracked_pairs", "list_tracked_symbols", "search_instruments",
        "summarize_range",
    ),
    *_surface("tc-chart-tools", "the operator's chart drawings: read them, draw and remove", "list_chart_drawings",
              "draw_on_chart"),
    *_surface(
        "tc-polymarket", "prediction markets, read only",
        "browse_events", "get_event", "get_price_changes", "get_price_history", "list_groups", "list_tracked_events",
        "search_events",
    ),
    *_surface("tc-social", "posts kept as an archive", "posts_in_window", "read_post", "recent_posts",
              "social_archive_status"),
    *_surface("tc-youtube", "videos kept as an archive", "read_transcript", "read_video", "recent_videos",
              "search_youtube", "youtube_archive_status"),
    *_surface(
        "tc-strategies", "strategies and their backtests, read only",
        "list_strategies", "read_strategy", "read_backtest", "read_backtest_trades", "compare_runs", "strategy_language",
        "strategy_signal", "formula_value", "validate_strategy",
    ),
    *_surface(
        "tc-strategies", "the run's own strategies: save, label and backtest them, within the run's budget",
        "automation_save_strategy", "automation_run_backtest", "automation_label_strategy",
    ),
    *_surface("tc-alerts", "the alert rules and their history, read only", "alert_rules", "alert_fires"),
    *_surface("tc-automations", "skills and artifacts; a run saves its result here", "list_skills", "read_skill",
              "list_artifacts", "read_artifact", "save_artifact"),
    *_surface("tc-automations", "questions for the operator, and the answers and hints since the last run",
              "leave_questions", "read_operator_input"),
)

RUN_TOOL_NAMES = frozenset(tool.name for tool in RUN_TOOLS)
RESEARCH_TOOLS = frozenset(
    f"mcp__tc-strategies__{tool}"
    for tool in ("automation_save_strategy", "automation_run_backtest", "automation_label_strategy")
)
WEB_TOOLS = frozenset({"WebFetch", "WebSearch"})
# Everything that hands a run what strangers wrote: the web, and the archives of posts, videos and prediction markets.
STRANGER_TEXT = WEB_TOOLS | frozenset(
    tool.name for tool in RUN_TOOLS if tool.surface in ("tc-social", "tc-youtube", "tc-polymarket")
)


def outside(tools: list[str]) -> list[str]:
    """The tools of `tools` a run may not be given, in the order named."""
    return [tool for tool in tools if tool not in RUN_TOOL_NAMES]


def mixed(tools: list[str]) -> list[str]:
    """The research tools of `tools` and those reading what strangers wrote, in the order named, when it has both."""
    if not (RESEARCH_TOOLS & set(tools) and STRANGER_TEXT & set(tools)):
        return []
    return [tool for tool in tools if tool in RESEARCH_TOOLS | STRANGER_TEXT]
