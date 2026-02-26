# OpenRouter Meta-Agent Plan

## Overview
A locally run AI agent designed to receive a user task, determine the optimal free model available on OpenRouter for that specific task, execute the task using the selected model, and return the final result to the user.

## Core Features
1. **Model Discovery**: Fetch the list of available *free* models from OpenRouter.
2. **Task Evaluation (The Router)**: Analyze the user's prompt to determine its complexity, domain (e.g., coding, creative writing, general QA), and select the best-suited free model.
3. **Execution Engine**: Forward the user's prompt to the chosen model and handle the streaming/response.
4. **Local Interface**: A simple Command Line Interface (CLI) for user interaction, with potential to expand to a Web UI.

## Architecture & Flow

### 1. Initialization
- Load environment variables (OpenRouter API Key).
- Fetch and cache the list of currently available free models from `https://openrouter.ai/api/v1/models`. Filter for models where pricing is zero (`$0` for prompt and completion).

### 2. Task Intake
- User provides a prompt/task via the local interface.

### 3. Model Selection Strategy
Since the router itself needs to evaluate the prompt, it should use a fast, reliable free model (like `google/gemini-2.5-flash:free` or `meta-llama/llama-3.3-70b-instruct:free`) to act as the "Meta-Agent", or use simple heuristics.
- **Option A (AI Router)**: Send a prompt to the Meta-Agent: *"Given this user task: '{task}', which of these free models is best suited to answer it? Models: [List of Free Models]. Return only the model ID."*
- **Option B (Heuristic Router)**: Use keyword matching (e.g., "code" or "python" -> a free coder model, "write" -> a large parameter model for creative writing). 

### 4. Task Execution
- The agent constructs a new OpenRouter API request using the selected model's ID and the user's original prompt.
- Handled via the OpenAI Python SDK, pointing the base URL to OpenRouter.

### 5. Response Delivery
- The response is streamed from OpenRouter.
- The agent displays the output to the user, prepended with metadata: *"Selected Model: {selected_model}"*.

## Technology Stack
- **Language**: Python 3.10+
- **API Integration**: `openai` (Python SDK) and `requests` (for fetching the models list).
- **Interface**: `rich` (for beautiful CLI formatting, markdown rendering, and spinners).
- **Environment Management**: `python-dotenv`.

## Implementation Steps

### Phase 1: Setup & Basic Connection
- [ ] Initialize Python project directory.
- [ ] Install dependencies: `pip install openai requests python-dotenv rich`.
- [ ] Create `.env` template for `OPENROUTER_API_KEY`.
- [ ] Write a basic utility to verify the OpenRouter API connection.

### Phase 2: Model Discovery
- [ ] Implement a function to call the OpenRouter `/api/v1/models` endpoint.
- [ ] Write a filter to parse models and identify the completely free options.
- [ ] Extract model IDs and descriptions to feed to the Router.

### Phase 3: The Router Logic
- [ ] Implement the `Meta-Agent` router function.
- [ ] Define the default "Router Model" (e.g., `google/gemini-2.5-flash:free`).
- [ ] Create the system prompt used strictly for model selection.
- [ ] Handle edge cases (e.g., selected model ID doesn't exist, generic fallback).

### Phase 4: Execution Engine
- [ ] Implement the core execution function to forward the user's prompt to the selected model.
- [ ] Add try/except blocks to handle OpenRouter rate limits or "model overloaded" errors, gracefully falling back to a secondary free model.
- [ ] Implement response streaming for better user experience.

### Phase 5: Polish & CLI UX
- [ ] Build the interactive CLI loop using `rich.prompt`.
- [ ] Add real-time markdown rendering (`rich.markdown`) for the model's output.
- [ ] Keep conversation history (optional, or treat every request as an isolated task).
