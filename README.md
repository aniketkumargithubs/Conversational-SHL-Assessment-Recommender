# Conversational SHL Assessment Recommender

This submission implements the take-home assignment as a stateless FastAPI service with:

- `GET /health`
- `POST /chat`

The recommender is grounded in a bundled SHL catalog snapshot under [`data/catalog.json`](/Users/aniketkumar/Shl%20Assignment/data/catalog.json). The agent:

- clarifies vague requests
- recommends 1 to 10 SHL assessments
- handles mid-conversation refinements by re-reading the full message history
- compares SHL assessments using only bundled catalog content
- refuses off-topic and prompt-injection style requests

## Run

```bash
python3 -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Test

```bash
pytest
```

## Notes

- The API is stateless: every `/chat` request is resolved from the full `messages` array.
- Recommendation URLs always come from the bundled SHL catalog snapshot.
- The implementation is intentionally simple and interview-defendable: rule-based parsing plus catalog scoring, with no hidden state.
