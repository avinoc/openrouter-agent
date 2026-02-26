import os
import sys
import json
import requests
from dotenv import load_dotenv
from openai import OpenAI
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.spinner import Spinner
from rich.status import Status

# Initialize
load_dotenv()
console = Console()

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
if not OPENROUTER_API_KEY or OPENROUTER_API_KEY == "your_openrouter_api_key_here":
    console.print(Panel("[red]Error: OPENROUTER_API_KEY environment variable not set or is using the default template.[/red]\nPlease update the .env file.", title="Initializaton Error"))
    sys.exit(1)

# The Meta-Agent used for routing
META_AGENT_MODEL = "meta-llama/llama-3.3-70b-instruct:free"
# Fallback model if routing fails
FALLBACK_MODEL = "meta-llama/llama-3.3-70b-instruct:free"

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)


def fetch_free_models() -> list[dict]:
    """Fetches the list of all available models from OpenRouter and filters for the free ones."""
    url = "https://openrouter.ai/api/v1/models"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        models = data.get("data", [])
        
        free_models = []
        for model in models:
            pricing = model.get("pricing", {})
            # Check if both prompt and completion are free
            # Some models might have them as strings "0" or "0.0" or floats depending on the API changes,
            # but usually it's a string "0"
            try:
                prompt_cost = float(pricing.get("prompt", -1))
                completion_cost = float(pricing.get("completion", -1))
                
                if prompt_cost == 0.0 and completion_cost == 0.0:
                    free_models.append({
                        "id": model["id"],
                        "name": model["name"],
                        "description": model.get("description", "")
                    })
            except (ValueError, TypeError):
                continue
                
        return free_models
    except Exception as e:
        console.print(f"[bold red]Failed to fetch models from OpenRouter:[/bold red] {e}")
        return []

def route_task(task: str, available_models: list[dict]) -> str:
    """Uses a fast and free Meta-Agent to determine the best model for the given task."""
    if not available_models:
        return FALLBACK_MODEL
        
    models_str = "\n".join([f"- {m['id']} ({m['name']})" for m in available_models])
    
    system_prompt = f"""You are the Router Agent. Your job is to select the BEST open-source/free language model to handle the user's task from the provided list.
Evaluate the user's task to determine its domain (e.g., coding, creative writing, logic, math, general QA) and select the most appropriate model.
For code, prefer models with "coder" or large parameter count. For general complex tasks, prefer larger models (like 70b). For simple or fast tasks, smaller or flash models are fine.

Available Models:
{models_str}

Output EXACTLY AND ONLY the Model ID you have selected from the list. Do not output any explanation or markdown formatting. 
If unsure, return '{FALLBACK_MODEL}'."""

    # Try up to 3 models for routing in case of rate limits
    router_models_to_try: list[str] = [META_AGENT_MODEL]
    llama_models: list[str] = [str(m['id']) for m in available_models if 'llama' in str(m['id']).lower()]
    for i in range(min(2, len(llama_models))):
        router_models_to_try.append(llama_models[i])
    
    for router_model in router_models_to_try:
        try:
            response = client.chat.completions.create(
                model=router_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"User Task: {task}"}
                ],
                temperature=0.0,
                max_tokens=100
            )
            selected_model = response.choices[0].message.content.strip()
            
            if any(selected_model == m["id"] for m in available_models) or selected_model == FALLBACK_MODEL:
                return selected_model
            else:
                return available_models[0]['id'] if available_models else FALLBACK_MODEL
                
        except Exception as e:
            if "429" in str(e) or "rate" in str(e).lower():
                console.print(f"[yellow]Router {router_model} is rate limited. Trying another router...[/yellow]")
                continue
            console.print(f"[yellow]Router {router_model} failed ({e}).[/yellow]")
            continue
            
    console.print(f"[yellow]All routers failed. Reverting to first available free model.[/yellow]")
    return available_models[0]['id'] if available_models else FALLBACK_MODEL

def execute_task(task: str, model_id: str, available_models: list[dict] | None = None):
    """Executes the task using the chosen model and streams the response. Handles fallbacks on 429."""
    # List of models to try if the first one fails
    models_to_try = [model_id]
    if available_models:
        models_to_try.extend([m['id'] for m in available_models if m['id'] != model_id])
    
    for current_model in models_to_try:
        console.print(Panel(f"Running task with: [bold cyan]{current_model}[/bold cyan]", border_style="cyan"))
        
        try:
            stream = client.chat.completions.create(
                model=current_model,
                messages=[
                    {"role": "user", "content": task}
                ],
                stream=True
            )
            
            console.print("\n[bold green]Response:[/bold green]")
            full_response_parts: list[str] = []
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    content_str = str(chunk.choices[0].delta.content)
                    full_response_parts.append(content_str)
                    console.print(content_str, end="", markup=False)
                    
            console.print("\n")
            return # Success, exit the fallback loop
            
        except Exception as e:
            if "429" in str(e) or "rate" in str(e).lower():
                console.print(f"\n[red]Model {current_model} is temporarily rate limited upstream.[/red] Automatically falling back...\n")
                continue # Try the next model
            else:
                console.print(f"\n[red]Error during execution with {current_model}:[/red] {e}")
                return # Unhandled error, stop trying


def main():
    console.print(Panel("[bold cyan]Welcome to the OpenRouter Meta-Agent[/bold cyan]\nType 'exit' or 'quit' to stop.", title="Initialization"))
    
    with Status("[bold green]Fetching available free models from OpenRouter...", spinner="dots"):
        free_models = fetch_free_models()
        
    if not free_models:
        console.print("[red]Could not load any free models. Using defaults and crossing fingers![/red]")
    else:
        console.print(f"[green]Successfully loaded {len(free_models)} free models![/green]")
        
    while True:
        try:
            task = Prompt.ask("\n[bold yellow]Agent Prompt[/bold yellow]")
            if task.lower() in ['exit', 'quit']:
                console.print("[cyan]Goodbye![/cyan]")
                break
            if not task.strip():
                continue
                
            with Status("[bold magenta]Routing task...", spinner="bouncingBar"):
                selected_model = route_task(task, free_models)
                
            execute_task(task, selected_model, free_models)
            
        except KeyboardInterrupt:
            console.print("\n[cyan]Goodbye![/cyan]")
            break

if __name__ == "__main__":
    main()
