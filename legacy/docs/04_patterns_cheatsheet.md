# Patterns cheat sheet

**Rule:** use the simplest thing that works. Single LLM call, then workflow, then single agent, then multi-agent.

```mermaid
flowchart TD
  Q1{One prompt<br/>enough?} -->|yes| S[Single call + RAG]
  Q1 -->|no| Q2{Steps known<br/>in advance?}
  Q2 -->|yes| Q3{Same step on<br/>many inputs?}
  Q3 -->|yes| PAR[Parallelization]
  Q3 -->|no| Q4{Different input<br/>types?}
  Q4 -->|yes| RT[Routing]
  Q4 -->|no| CH[Prompt chaining]
  Q2 -->|no| Q5{Needs tools and<br/>open-ended search?}
  Q5 -->|yes| Q6{Context or tools<br/>too big for one?}
  Q6 -->|no| AG[Single agent]
  Q6 -->|yes| MA[Multi-agent]
  Q5 -->|no| ORCH[Orchestrator-workers]
```

| Pattern | Function | Cost | Latency | Predictable | Use when |
|---|---|---|---|---|---|
| Prompt chain | `prompt_chain` | n calls | sum | high | fixed pipeline with checkable steps |
| Routing | `route` | 2 calls | low | high | inputs need different handling |
| Parallel sections | `parallel` | n calls | max | high | independent subtasks |
| Voting | `vote` | n calls | max | medium | one answer, want confidence |
| Orchestrator-workers | `orchestrate` | 2 + n | medium | medium | subtasks unknown upfront |
| Evaluator-optimizer | `evaluator_optimizer` | 2 per round | high | medium | clear quality criteria |
| Plan-and-execute | `plan_and_execute` | 2 + n | high | medium | long goal, tools needed |
| Agent | `Agent.run` | unbounded | high | low | path cannot be scripted |
| Supervisor | `make_supervisor` | high | high | low | distinct skills or contexts |
| Handoff | `run_swarm` | medium | medium | low | conversational routing |
| Debate | `debate` | rounds x agents | high | low | reasoning accuracy |

## Failure modes to demo

| Failure | Where | Guard |
|---|---|---|
| Infinite tool loop | Agent | `max_iterations` |
| Hallucinated tool name | Agent | unknown tool returns an error listing valid names |
| Malformed JSON plan | orchestrate, plan_and_execute | `extract_json` strips fences; add retry |
| Handoff ping-pong | swarm | `max_handoffs` |
| Retrieval miss | RAG | measure with `hit_rate`, try hybrid, resize chunks |
| Prompt injection via documents or tool results | RAG, MCP | treat as untrusted, restrict tools, confirm risky actions |
| Cost blow-up | multi-agent | count calls, use cheaper models for simple roles |
