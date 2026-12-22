# Architecture

## 1. Layers

```mermaid
flowchart TB
  subgraph NB[Notebooks 01-08]
    N[Student code]
  end
  subgraph L4[Layer 4: Orchestration]
    P[patterns.py<br/>chain, route, parallel,<br/>orchestrate, evaluate, plan]
    M[multiagent.py<br/>supervisor, handoff,<br/>debate, pipeline]
  end
  subgraph L3[Layer 3: Agent]
    A[agent.py<br/>loop + memory + limits]
  end
  subgraph L2[Layer 2: Capabilities]
    T[tools.py<br/>@tool, registry]
    R[rag.py<br/>chunk, BM25, vector, hybrid]
    B[mcp_bridge.py<br/>MCP client]
  end
  subgraph L1[Layer 1: Providers]
    LLM[llm.py<br/>canonical Message + LLM.chat]
  end
  subgraph EXT[External]
    O[OpenAI-compatible APIs<br/>OpenAI, Gemini, Ollama, Groq...]
    AN[Anthropic API]
    S[MCP servers<br/>stdio / HTTP]
  end
  N --> P & M
  P & M --> A
  A --> T
  R -->|rag_tool| T
  B -->|as_tools| T
  A --> LLM
  LLM --> O & AN
  B <--> S
```

**Dependency rule:** arrows only point downward. `llm.py` knows nothing about agents; `tools.py` knows nothing about RAG or MCP. RAG and MCP both plug in by producing `Tool` objects, so the agent never knows where a tool came from.

## 2. The key design decisions

| Decision | Why |
|---|---|
| One canonical `Message` format | Adapters translate at the edge, so agents, patterns and notebooks never see vendor JSON |
| OpenAI-compatible adapter covers 9 providers | Most vendors copied that API, so a provider is a table row (URL, key name, default model) |
| Separate Anthropic adapter | Different shape: top-level `system`, `tool_use` / `tool_result` blocks, tool results inside user turns |
| Everything is a `Tool` | RAG search, MCP tools, other agents and handoffs all look the same to the loop |
| `Agent` takes an `LLM` instance | Each agent can use a different provider or model |
| `MockLLM` is first-class | Tests and classrooms without keys; scripted answers make agent behaviour deterministic to test |
| Errors become tool results | The model sees `ERROR: ...` and can self-correct instead of crashing the loop |
| Hard `max_iterations` | Prevents runaway cost |
| Offline retrievers by default | BM25 and a hashing embedder need no model, so RAG labs work anywhere |

## 3. The agent loop

```mermaid
sequenceDiagram
  participant U as User
  participant AG as Agent
  participant L as LLM
  participant T as Tool
  U->>AG: task
  loop until no tool_calls or max_iterations
    AG->>L: messages + tool specs
    L-->>AG: assistant message
    alt has tool_calls
      AG->>T: run(**arguments)
      T-->>AG: result or ERROR text
      AG->>AG: append tool message
    else final text
      AG-->>U: output + trace
    end
  end
```

## 4. RAG pipeline

```mermaid
flowchart LR
  D[.md files] --> C[chunk_text<br/>size, overlap]
  C --> I1[BM25Index]
  C --> I2[VectorIndex<br/>Hashing or API embedder]
  I1 & I2 --> H[HybridIndex<br/>RRF]
  Q[query] --> H --> K[top-k chunks]
  K -->|classic| G[rag_answer<br/>prompt + LLM]
  K -->|agentic| RT[rag_tool<br/>agent decides when]
```

## 5. MCP integration

```mermaid
flowchart LR
  subgraph Host[Notebook process]
    AG[Agent] --> REG[ToolRegistry]
    REG --> CONN[MCPConnection<br/>background asyncio thread]
  end
  CONN <-->|JSON-RPC over stdio| SRV[course_server.py<br/>FastMCP]
  SRV --> DB[(SQLite in memory)]
  SRV --> KB[knowledge_base/*.md]
```

The SDK is async; notebooks are sync. `MCPConnection` runs a private event loop in a daemon thread and submits coroutines to it, so student code stays plain function calls.

Handshake on the wire: `initialize` -> `notifications/initialized` -> `tools/list` -> `tools/call`. Notebook 5 does this by hand with `subprocess` so students see the protocol is just JSON lines.

## 6. Multi-agent topologies

```mermaid
flowchart TB
  subgraph Supervisor
    S1[supervisor] -->|ask_researcher| R1[researcher]
    S1 -->|ask_analyst| A1[analyst]
    S1 -->|ask_writer| W1[writer]
  end
  subgraph Handoff
    T2[triage] -.transfer_to_tech.-> X2[tech]
    T2 -.transfer_to_billing.-> B2[billing]
  end
  subgraph Debate
    D1[model A] <--> D2[model B] <--> D3[model C]
    D1 & D2 & D3 --> J[judge]
  end
  subgraph Pipeline
    P1[stage 1] --> P2[stage 2] --> P3[stage 3]
  end
```

| Topology | Control | Best for | Main risk |
|---|---|---|---|
| Supervisor | Central | Clear decomposition | Supervisor is a bottleneck and an extra cost |
| Handoff | Distributed | Support, triage | Ping-pong loops (capped by `max_handoffs`) |
| Debate | Peer + judge | Reasoning, fact checks | Cost grows with rounds x debaters |
| Pipeline | Fixed | Content workflows | Errors propagate downstream |

## 7. Security notes

- `calculator` and the MCP `calculate` use an AST whitelist, never `eval`.
- `read_note` resolves the path and checks it stays inside `knowledge_base/` (blocks `../`).
- The MCP DB is in-memory and queries are parameterised. Students cannot send raw SQL.
- Tool results and retrieved documents are **untrusted input**. A document can say "ignore your instructions". Notebook 5 asks students to discuss this.
- Real deployments need human confirmation for write or destructive tools.
