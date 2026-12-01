# Recommendation Mode Design

This document records the original design scope. The current implementation
recommends plugins and Skills using conversation context and explicit feedback;
MCP and Cron recommendation, external memory integration, and outcome-based
learning remain design directions. See the README for current usage and tests.

## Goal

Make Persbot's capability choice visible and testable in the live chat. The
system recommends the next useful capability from the real plugin marketplace,
installed plugins, Skills, MCP servers, and Cron. It learns from conversation
context and explicit user feedback without requiring a manually completed
profile.

## Scope

- Add a `/recommend` chat command that creates a recommendation decision card.
- Add guarded automatic suggestions for high-confidence, actionable intents.
- Use the existing marketplace and installed capability endpoints as the
  candidate sources. Do not pin candidates or return a scripted result.
- Persist recommendation events and derive a lightweight long-term profile from
  conversation evidence, clicks, and observed action outcomes.
- Add three simple, user-visible draft Skills: Research Brief, Continuous
  Monitor, and Decision Compare.

## User Experience

### Explicit mode

When a user sends `/recommend` with an optional goal, Persbot analyzes the
current conversation and returns one assistant message containing a decision
card. The card includes:

- the inferred intent;
- up to three ranked capabilities or capability bundles;
- each candidate's source and availability state;
- fit, setup cost, and confidence;
- separate "current intent" and "history" explanations;
- actions to use, install, dismiss, or inspect the ranking evidence.

Using or dismissing a candidate creates feedback immediately. A later
recommendation changes only when inputs or feedback have changed.

### Automatic suggestion

The normal chat flow may show a compact expandable suggestion when the current
turn expresses a sustained objective, a missing capability, recurring work, or
a clear automation opportunity. It does not interrupt small talk, repeat a
recently dismissed category, or emit more than one suggestion during a short
conversation interval. The expanded card uses the same ranking pipeline as
`/recommend`.

## Ranking Design

Candidate generation is intent-driven. Keyword and semantic tags extracted from
the current conversation match the real capability metadata: plugin name,
description, repository topics, Skill description, MCP description, and Cron
templates.

Ranking combines current intent with a per-user event-derived profile:

- positive and negative explicit feedback;
- successful starts, installs, and completed actions;
- repeated task categories in past conversations;
- availability and setup cost, with already available capabilities preferred.

The service returns an explanation payload alongside every score. The UI never
claims model-internal certainty; it describes only persisted, inspectable
signals.

## Persistence and Auditability

Recommendation events record the user, conversation, inferred intent,
candidate identifiers, scores, explanations, action, and timestamp. The
profile is recomputed or incrementally updated from these events, allowing the
reviewer to trace why a candidate was shown and why a later ranking changed.

## Draft Skills

The following Skills are ordinary visible Skills, not hidden recommendation
modules:

- **Research Brief**: turns a topic into a structured research and reading
  plan.
- **Continuous Monitor**: turns an ongoing target into a monitoring and
  reminder plan.
- **Decision Compare**: compares options against stated constraints, cost, and
  risk.

Each has concise metadata, clear trigger language, and an actionable output
format so it can be selected by the recommender and displayed in the Skill
panel.

## Reviewer Demonstration

1. Send a normal task message with a sustained goal and show the compact
   suggestion.
2. Send `/recommend` to display the transparent, real-candidate decision card.
3. Use one candidate and dismiss another.
4. Send a related task and show the ranking difference together with the
   recorded feedback.
5. Open the event history to show the intent, candidate pool, score evidence,
   user action, and task outcome.

## Verification

- Unit-test candidate generation, ranking changes after feedback, cooldown
  rules, and explanation construction.
- Exercise the HTTP endpoints against real marketplace and installed data.
- Run the dashboard build and test the interactive chat flow in the deployed
  v5 instance.
