## How it works

```mermaid
flowchart TD
    U[User: chat UI] -->|question| API[FastAPI: /chat_stream]
    API --> G[LangGraph agent]

    subgraph G[LangGraph agent]
        direction TB
        S((START)) --> L[llm node: Llama 3.3 70B]
        L --> R{route}
        R -->|no tool call| E((END))
        R -->|read tool| T[tools node: order, city, customer lookups]
        R -->|issue_refund| A[[Pause: human approval]]
        T --> L
        A -->|approved| RT[refund_tools node: issue_refund]
        A -->|rejected| L
        RT --> L
    end

    T -->|SQL| DB[(Databricks SQL warehouse: Unity Catalog tables)]
    RT -->|INSERT| DB
    G -->|streamed answer| U
    U -->|Approve or Reject| AP[FastAPI: /approve]
    AP --> A
    G -.->|traces| M[MLflow tracing]
```

1. The user asks a question in the chat UI, which calls `/chat_stream`.
2. The `llm` node lets Llama decide whether to answer or call a tool.
3. Read tools run SQL on Databricks and send the result back to the LLM.
4. A refund request pauses the graph until a human clicks Approve or Reject.
5. Every LLM and tool call is recorded in MLflow.