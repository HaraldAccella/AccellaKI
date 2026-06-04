# Recommended Open WebUI Settings

Create Workspace models named `Service AI` and `Process AI`.

Base model:

- `qwen3:8b`

Knowledge:

- Attach only the matching department knowledge collection to each model wrapper.
- `Service AI` uses `Service AI Knowledge`.
- `Process AI` uses `Process AI Knowledge`.
- Use Focused Retrieval/RAG by default.
- Use Full Context only for very short policy/style documents.

Documents/RAG:

- Embedding engine: Ollama
- Embedding model: `nomic-embed-text`
- Enable Markdown header splitting.
- Start with chunk size around 2000 characters and chunk overlap around 200 characters.
- Increase Ollama context length to at least 8192; prefer 16000+ if responses remain stable.
- Keep native/agentic function calling disabled for this pilot unless you explicitly test that the model reliably uses knowledge tools.

Access:

- Keep the first admin account restricted.
- Create named accounts for pilot users.
- Use Open WebUI groups such as `ai-service` and `ai-process` for department expert access.
- Do not enable public sharing.
- Do not expose port 3000 beyond localhost until access control and backup routines are reviewed.
