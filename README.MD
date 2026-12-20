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



## Demo

![Chat](C:\Users\RajatJain\Downloads\order-agent\chat.png)

![Human approval before a refund](C:\Users\RajatJain\Downloads\order-agent\approval.png)

### Tracing and data

![MLflow trace](C:\Users\RajatJain\Downloads\order-agent\trace.png)

![Refunds table written by the agent](C:\Users\RajatJain\Downloads\order-agent\refunds_table.png)




## Features

- Tool calling: the LLM chooses between order, customer, city and all-cities lookups, each running SQL on Unity Catalog tables
- Conversation memory per `thread_id`
- Human approval before any refund is issued (LangGraph `interrupt_before`)
- Streaming responses with a Claude-style chat UI (suggested questions, formatted answers, dark mode)
- MLflow tracing of every LLM and tool call
- Reused SQL connection and parameterized queries