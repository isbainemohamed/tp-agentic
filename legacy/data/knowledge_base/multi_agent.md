# Multi-Agent Systems

Multi-agent systems split a problem across several specialized agents, each with its own prompt, tools and context. Benefits: focus, smaller contexts, parallelism and independent verification. Costs: more tokens, latency and coordination complexity.

Supervisor pattern: a manager agent delegates sub-tasks to specialists, which are exposed to it as tools, then merges the results. Handoff (swarm) pattern: an agent transfers control to another agent that is better suited. Debate pattern: several agents argue and a judge decides, which reduces individual errors. Pipeline pattern: agents run in a fixed assembly line.

Orchestrator-workers is a workflow where one LLM dynamically plans sub-tasks and workers execute them. Evaluator-optimizer loops a generator and a critic until quality passes.

Rule of thumb: use a single agent first; go multi-agent only when tools or context become too large for one agent.
