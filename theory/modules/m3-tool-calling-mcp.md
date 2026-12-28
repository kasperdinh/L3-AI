# 3 · Tool Calling & MCP — Secure External Tool Integration

> **Expected outcome:** Secure external tool integration.  
> **Category:** Building block · **Source:** [roadmap-m3](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m3)  
> **Deep dive:** [agent-topics.md](../deep-dives/agent-topics.md) (T03 Tool calling, T14 MCP vs A2A)

## Flow

```mermaid
flowchart LR
    P["Model requests tool"] --> T01["T01 · Validate schema"]
    T01 -->|"valid"| T03["T03 · allow / ask / deny"]
    T01 -->|"invalid args"| D["Denied -> is_error"]
    T03 -->|"allowed (ask -> human)"| T02["T02 · MCP server runs it"]
    T03 -->|"deny"| D
    T02 --> R["tool_result or is_error"]
    D --> R
    R --> M["Model reads observation"]
    M -->|"measure"| G["Evaluation gateway"]
```

## Checkpoints

### T01 · Tool schemas

- **Concept:** Function calling
- **Definition:** Models request typed operations through a host.
- **Apply when:** External lookups and actions.
- **How it works:** Model selects a tool and arguments; host validates, executes, and returns observations.
- **Case study:** Look up issue status.
- **Best practice:** Use precise descriptions and validated inputs.
- **Core knowledge:** `tool_use` -> `tool_result` cycle; `stop_reason: tool_use`; `tool_choice` (`auto`, `any`, named tool, `none`); parallel tool calls; `is_error` results; strict schema mode where supported.

### T02 · MCP architecture

- **Concept:** Standardized tool integration
- **Definition:** MCP connects clients to servers exposing tools and resources.
- **Apply when:** Cross-tool integrations.
- **How it works:** Clients discover server capabilities and invoke operations via a shared protocol.
- **Case study:** Issue search MCP server.
- **Best practice:** Document contracts and separate authorization.
- **Core knowledge:** Host / client / server roles; JSON-RPC 2.0 messages; transports: `stdio` (local) and Streamable HTTP (remote); server primitives: `tools`, `resources`, `prompts`; client primitives: `sampling`, `roots`, `elicitation`; capability negotiation at initialization.

### T03 · MCP permissions

- **Concept:** Access boundary
- **Definition:** Credentials and authorization protect tool operations.
- **Apply when:** Sensitive enterprise systems.
- **How it works:** Permission checks reject unauthorized calls; sensitive operations are audited.
- **Case study:** Read-only connector rejects deletion.
- **Best practice:** Least privilege and secure token handling.
- **Core knowledge:** OAuth 2.1 for remote HTTP servers; token audience binding (no token passthrough); confused-deputy risk; per-tool scopes; `allow` / `ask` / `deny` rules in the host.

## Runtime & Design Notes

- **Model proposes, host acts:** The model never runs anything itself (`stop_reason: tool_use`); the host validates, executes, and returns observations.
- **Denied / invalid calls:** Authorization is decided by host and server policy, never by the model. Return `is_error` with the reason; auth errors are logged, never retried, and escalated.
- **Tool results are untrusted:** Keep responses concise with actionable errors. Treat every tool response as untrusted input; tool results — not model text — are the source of truth for external state.
- **Cycle protection:** Host rejects repeated identical calls beyond a limit; tools never call back into the model in a cycle without a depth cap.

## Evaluation Gateway

- **Gate criteria:** Tool-selection accuracy and argument validity meet threshold on a labelled set; denied-call test passes; no credential appears in any trace.
- **Infinite-loop guard:** Reject repeated identical calls beyond limit; cap tool -> model recursion depth.
- **Hallucination guard:** Unknown tool names and invalid arguments fail schema validation (strict mode where available); trust tool results over model prose.
- **Max-retries policy:** Transient (`429`, `529`, `5xx`, timeout) -> exponential backoff + jitter, honour `retry-after`, max 3. Validation errors -> `is_error`, model may fix 1–2 times. Auth errors -> no retry, escalate.
- **Architect key point:** Tools are the agent's API — design for the model's ergonomics, enforce authorization server-side, and treat every tool response as untrusted input.

## Outcome Checklist

- [ ] Tool schemas with clear names, descriptions, typed inputs, and actionable errors (`T01`).
- [ ] Configured MCP server explaining host / client / server, transports, and primitives (`T02`).
- [ ] Connector threat model and demonstrated denied unauthorized call (`T03`).
- [ ] Measured tool-selection accuracy on a labelled set.
