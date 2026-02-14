import os
import sys
import json
import re
import requests
import click
from rich.console import Console
from rich.markdown import Markdown
from rich.live import Live
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.syntax import Syntax
from rich.progress import Progress, SpinnerColumn, TextColumn

# Konfiguracija
OLLAMA_API_BASE = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "deepseek-coder:6.7b") # Promijeni ako trebas drugi default
VERSION = "1.5.0"

console = Console()

class OllamaClient:
    """Klijent za komunikaciju s Ollama API-jem."""
    def __init__(self, base_url=OLLAMA_API_BASE, model=DEFAULT_MODEL):
        self.base_url = base_url
        self.model = model
        self.chat_history = []  # Povijest za sesiju
        self.api_generate = f"{base_url}/api/generate"
        self.api_chat = f"{base_url}/api/chat"

    def check_connection(self):
        """Provjerava je li Ollama servis dostupan."""
        try:
            response = requests.get(self.base_url, timeout=2)
            return response.status_code == 200
        except requests.exceptions.ConnectionError:
            return False

    def stream_chat(self, prompt, system_prompt=None, remember=False):
        """Šalje zahtjev Ollami i streama odgovor u terminal koristeći Chat API."""
        
        headers = {"Content-Type": "application/json"}
        
        # Pripremi poruke
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        # Ako pamtimo povijest, dodajemo prijašnje poruke
        if remember:
            messages.extend(self.chat_history)
        
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True
        }

        full_response_text = ""
        
        try:
            with requests.post(self.api_chat, json=payload, headers=headers, stream=True) as response:
                response.raise_for_status()
                
                # Live prikaz Markdowna
                with Live(Markdown(""), console=console, refresh_per_second=8, auto_refresh=True) as live:
                    for line in response.iter_lines():
                        if line:
                            try:
                                chunk = json.loads(line)
                                if "message" in chunk:
                                    content = chunk["message"].get("content", "")
                                    full_response_text += content
                                    live.update(Markdown(full_response_text))
                                
                                if chunk.get("done", False):
                                    break
                            except json.JSONDecodeError:
                                continue
            
            # Ako pamtimo, spremi u povijest
            if remember:
                self.chat_history.append({"role": "user", "content": prompt})
                self.chat_history.append({"role": "assistant", "content": full_response_text})
                
            return full_response_text

        except requests.exceptions.ConnectionError:
            console.print(f"[bold red]❌ Greška: Ne mogu se spojiti na Ollamu na {self.base_url}.[/bold red]")
            console.print("[yellow]Provjeri je li Ollama servis pokrenut (npr. 'ollama serve').[/yellow]")
            return None
        except Exception as e:
            console.print(f"[bold red]❌ Greška u komunikaciji:[/bold red] {e}")
            return None

def extract_code_blocks(text):
    """
    Pronalazi blokove koda u tekstu.
    Povratna vrijednost: lista tuple-ova (jezik, sadrzaj, ime_datoteke_opcionalno)
    Podržava formate:
    1. ```python:ime_datoteke.py ... ``` (eksplicitno ime)
    2. # filename: ime_datoteke.py (unutar koda)
    3. ```python ... ``` (bez imena - tražimo korisnika)
    """
    
    # Prvo tražimo standardne markdown blokove
    # Regex hvata opcionalni jezik (:ime_datoteke) i sadržaj
    pattern = r'```(\w+)?(?::([\w\.\-/]+))?\n(.*?)```'
    matches = re.findall(pattern, text, re.DOTALL)
    
    blocks = []
    for lang, filename, content in matches:
        lang = lang.strip() if lang else "text"
        filename = filename.strip() if filename else None
        content = content.strip()
        
        # Ako filename nije u headeru, probaj ga naci u prvoj liniji koda (npr. # filename: script.py)
        if not filename:
             file_match = re.search(r'^(?:#|//|<!--)\s*(?:filename|file):\s*([\w\.\-/]+)', content, re.IGNORECASE | re.MULTILINE)
             if file_match:
                 filename = file_match.group(1).strip()
        
        blocks.append({
            "language": lang,
            "filename": filename,
            "content": content
        })
        
    return blocks

def handle_code_saving(response_text):
    """Interaktivno spremanje detektiranog koda."""
    blocks = extract_code_blocks(response_text)
    
    if not blocks:
        return

    console.print(f"\n[bold cyan]� Detektirano {len(blocks)} blokova koda.[/bold cyan]")
    
    for i, block in enumerate(blocks, 1):
        filename = block['filename']
        language = block['language']
        content = block['content']
        
        # Prikaz previewa
        preview_len = min(5, len(content.splitlines()))
        preview = "\n".join(content.splitlines()[:preview_len]) + ("..." if len(content.splitlines()) > preview_len else "")
        
        panel_title = f"Blok {i}/{len(blocks)} ({language})"
        if filename:
            panel_title += f" -> {filename}"
            
        console.print(Panel(Syntax(preview, language or "text", theme="monokai", line_numbers=True), title=panel_title))
        
        if filename:
            action = Confirm.ask(f"Spremi datoteku [bold green]{filename}[/bold green]?", default=True)
            target_name = filename
        else:
            if Confirm.ask("Ovaj blok nema ime datoteke. Želiš li ga spremiti?", default=False):
                target_name = Prompt.ask("Unesi ime datoteke")
                action = True
            else:
                action = False
                target_name = None

        if action and target_name:
            try:
                # Osiguraj direktorij
                directory = os.path.dirname(target_name)
                if directory and not os.path.exists(directory):
                    os.makedirs(directory)
                    
                with open(target_name, "w", encoding="utf-8") as f:
                    f.write(content)
                console.print(f"[bold green]✔ Uspješno spremljeno: {target_name}[/bold green]")
            except Exception as e:
                console.print(f"[bold red]❌ Greška pri spremanju:[/bold red] {e}")

# --- CLI COMMANDS ---

@click.group()
@click.version_option(VERSION)
def cli():
    """Forge CLI: Tvoj moćni AI asistent za kodiranje."""
    pass

@cli.command()
@click.argument('prompt', nargs=-1)
@click.option('--model', '-m', default=DEFAULT_MODEL, help="Model koji se koristi (npr. llama3, deepseek-coder)")
@click.option('--sys', '-s', default="Ti si stručan senior developer. Piši čist, siguran i optimiziran kod.", help="Sistemski prompt.")
def do(prompt, model, sys):
    """Jednokratna naredba: Generiraj kod ili odgovor."""
    query = " ".join(prompt)
    if not query:
        console.print("[yellow]Bok! Što mogu učiniti za tebe? (koristi 'forge do \"Tvoj upit\"')[/yellow]")
        return
    
    client = OllamaClient(model=model)
    
    # Brza provjera veze
    with console.status("[bold green]Provjeravam Ollama servis...[/bold green]", spinner="dots"):
        if not client.check_connection():
            console.print("[bold red]❌ Ollama nije dostupna![/bold red] Provjeri je li pokrenuta na localhost:11434.")
            return

    console.print(Panel(f"[bold blue]Upit:[/bold blue] {query}", title="Forge AI", border_style="blue"))
    
    response = client.stream_chat(query, system_prompt=sys)
    
    if response:
        handle_code_saving(response)

@cli.command()
@click.option('--model', '-m', default=DEFAULT_MODEL, help="Model koji se koristi.")
@click.option('--sys', '-s', default="Ti si ljubazan i koristan AI asistent.", help="Sistemski prompt.")
def chat(model, sys):
    """Interaktivni chat mod (pamti kontekst)."""
    client = OllamaClient(model=model)
    
    if not client.check_connection():
        console.print("[bold red]❌ Ollama nije dostupna![/bold red]")
        return
        
    console.print(f"[bold green]Dobrodošao u Forge Chat! (Model: {model})[/bold green]")
    console.print("[dim]Utipkaj 'exit' ili 'quit' za izlaz, 'save' za spremanje koda iz zadnjeg odgovora.\n[/dim]")

    try:
        while True:
            user_input = Prompt.ask("[bold cyan]Ti[/bold cyan]")
            
            if user_input.lower() in ('exit', 'quit'):
                console.print("Pozdrav! 👋")
                break
            
            if not user_input.strip():
                continue
            
            # Posebna naredba za ponovno skeniranje zadnjeg odgovora
            if user_input.lower() == 'save' and client.chat_history:
                last_response = client.chat_history[-1]['content']
                handle_code_saving(last_response)
                continue

            console.print(f"[bold purple]AI ({model})[/bold purple]:")
            response = client.stream_chat(user_input, system_prompt=sys if not client.chat_history else None, remember=True)
            
            # Automatski ponudi spremanje ako ima koda
            if response and "```" in response:
                 handle_code_saving(response)
                 
    except KeyboardInterrupt:
        console.print("\nPrekinuto. Pozdrav! 👋")

@cli.command()
def list_models():
    """Izlista dostupne lokalne modele."""
    try:
        resp = requests.get(f"{OLLAMA_API_BASE}/api/tags")
        if resp.status_code == 200:
            models = resp.json().get('models', [])
            console.print(f"[bold]Dostupni modeli na {OLLAMA_API_BASE}:[/bold]")
            for m in models:
                size_gb = m.get('size', 0) / (1024**3)
                console.print(f" - [cyan]{m['name']}[/cyan] ({size_gb:.1f} GB)")
        else:
            console.print("[red]Greška pri dohvaćanju modela.[/red]")
    except Exception as e:
        console.print(f"[red]Ne mogu dohvatiti modele: {e}[/red]")

if __name__ == "__main__":
    cli()