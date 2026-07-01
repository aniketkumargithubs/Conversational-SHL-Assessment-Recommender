# Approach

## Design

I implemented a stateless FastAPI service with a bundled SHL catalog snapshot and a deterministic recommendation layer. Each `POST /chat` call receives the full conversation history, so the service reconstructs intent from scratch on every request instead of storing session state. That makes refinements straightforward: when the user says something like “actually add personality tests,” the agent simply re-parses the accumulated user messages and re-scores the catalog.

The catalog is organized as structured JSON with SHL URLs, test types, summaries, descriptions, and keywords. The runtime loads that catalog into typed objects and uses the same source for recommendation and comparison. This keeps the agent grounded and guarantees every returned URL comes from the catalog snapshot.

## Retrieval and Recommendation

I used a lightweight scoring approach instead of an LLM-first architecture. The agent extracts intent signals such as:

- role and domain cues like `java`, `frontend`, `devops`, `customer service`
- requested assessment families like `personality`, `behavioral`, `cognitive`, `language`
- seniority hints like `junior`, `mid`, `senior`, `manager`
- compare intents such as `difference between OPQ and GSA`

Each catalog item has searchable text and keyword metadata. Recommendations come from scoring token overlap plus a few explicit business-rule boosts, for example:

- Java or software-engineering roles boost coding and technical assessments
- stakeholder-heavy roles boost `OPQ`, `GSA`, and `SJT`
- customer-service roles boost `Call Center Simulations`, `SVAR`, and `SJT`

This approach is fast, predictable, and easy to defend in an interview. It also fits the assignment constraints because the evaluator caps turn count and request latency.

## Agent Behavior

The agent handles four core behaviors:

- Clarify: if the request is too vague, it asks for role and coverage type instead of recommending immediately.
- Recommend: when enough context exists, it returns a grounded shortlist of 1 to 10 items.
- Refine: because the full history is re-parsed each time, new constraints update the shortlist naturally.
- Compare: the agent resolves aliases such as `OPQ`, `GSA`, `MQ`, `SJT`, and responds with differences drawn from catalog fields only.

It also stays in scope. Prompt-injection patterns and off-topic legal or compensation requests are refused with empty recommendations.

## Evaluation

I added API tests for:

- health check
- vague-query clarification
- Java-role recommendation
- OPQ vs GSA comparison
- off-topic refusal

If I extended this further, I would add replay tests that mirror the public traces more closely and measure recommendation stability under paraphrased role descriptions.
