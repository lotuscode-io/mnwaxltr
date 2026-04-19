"""mnwaxltr CLI - Command-line interface for manhwa translation pipeline."""
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

app = typer.Typer(
    name="mnwaxltr",
    help="AI-powered manhwa translation pipeline",
    add_completion=False
)
console = Console()


@app.command()
def import_image(
    path: Path = typer.Argument(..., help="Path to manhwa image or directory"),
    recursive: bool = typer.Option(False, "--recursive", "-r", help="Import images recursively"),
):
    """
    Import manhwa image(s) into the system.

    Supports single images or batch import from directories.
    """
    console.print(f"[yellow]Importing from:[/yellow] {path}")

    if not path.exists():
        console.print(f"[red]Error:[/red] Path does not exist: {path}")
        raise typer.Exit(1)

    # TODO: Implement image import logic
    console.print("[red]Not implemented yet[/red]")
    raise typer.Exit(1)


@app.command()
def process(
    path: Path = typer.Argument(..., help="Path to image file or directory"),
    output_dir: Optional[Path] = typer.Option(None, "--output", "-o", help="Output directory"),
    recursive: bool = typer.Option(False, "--recursive", "-r", help="Process directory recursively"),
    use_celery: bool = typer.Option(False, "--celery", help="Use Celery worker (async)"),
):
    """
    Run OCR and bubble detection on images.

    Extracts Korean text from speech bubbles.
    """
    from scripts.process import page as process_page_cmd, batch as process_batch_cmd

    if path.is_file():
        # Process single page
        process_page_cmd(
            image_path=path,
            output_dir=output_dir,
            use_celery=use_celery
        )
    elif path.is_dir():
        # Process batch
        process_batch_cmd(
            directory=path,
            output_dir=output_dir,
            recursive=recursive,
            use_celery=use_celery
        )
    else:
        console.print(f"[red]Error:[/red] Path not found: {path}")
        raise typer.Exit(1)


@app.command()
def translate(
    json_path: Path = typer.Argument(..., help="Path to processed page JSON file"),
    output_path: Optional[Path] = typer.Option(None, "--output", "-o", help="Output JSON path (overwrites input by default)"),
    genre: Optional[str] = typer.Option(None, "--genre", "-g", help="Manhwa genre (e.g., romance, action, fantasy)"),
    glossary: Optional[Path] = typer.Option(None, "--glossary", help="Path to glossary JSON file"),
    context: Optional[str] = typer.Option(None, "--context", "-c", help="Page context for better translation"),
    use_celery: bool = typer.Option(False, "--celery", help="Use Celery worker (async)"),
):
    """
    Translate extracted Korean text to English using Claude API.

    Requires a processed JSON file from the 'process' command.
    """
    if not json_path.exists():
        console.print(f"[red]Error:[/red] JSON file not found: {json_path}")
        raise typer.Exit(1)

    console.print(f"[cyan]Translating:[/cyan] {json_path}")

    if use_celery:
        # Async translation with Celery
        from workers.translation_tasks import translate_page as translate_page_task

        console.print("[yellow]Dispatching translation task...[/yellow]")

        task = translate_page_task.delay(
            page_json_path=str(json_path),
            genre=genre,
            glossary_path=str(glossary) if glossary else None,
            page_context=context
        )

        console.print(f"[green]Task ID:[/green] {task.id}")
        console.print("[yellow]Waiting for result...[/yellow]")

        result = task.get()

        if result['success']:
            console.print(f"[green]✓ Translated {result['translated_regions']}/{result['total_regions']} regions[/green]")
            console.print(f"[green]✓ Duration: {result['duration_seconds']:.2f}s[/green]")
        else:
            console.print("[red]✗ Translation failed[/red]")
            for error in result.get('errors', []):
                console.print(f"  {error}")
    else:
        # Synchronous translation
        import json
        from core.schemas import Page
        from core.translation.translator import TranslationService
        from core.translation.glossary import load_or_create_glossary

        console.print("[yellow]Translating synchronously...[/yellow]")

        # Load page JSON
        with open(json_path, 'r', encoding='utf-8') as f:
            page_dict = json.load(f)

        page = Page(**page_dict)

        if not page.regions:
            console.print("[yellow]No regions found to translate[/yellow]")
            return

        # Load glossary if provided
        glossary_dict = None
        if glossary and glossary.exists():
            glossary_obj = load_or_create_glossary(str(glossary))
            glossary_dict = glossary_obj.get_all()
            console.print(f"[green]✓ Loaded glossary with {len(glossary_dict)} entries[/green]")

        # Initialize translator
        translator = TranslationService()

        # Translate regions
        from rich.progress import Progress, SpinnerColumn, TextColumn

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task_id = progress.add_task(f"Translating {len(page.regions)} regions...", total=None)

            page.regions = translator.translate_regions(
                regions=page.regions,
                genre=genre,
                glossary=glossary_dict,
                page_context=context
            )

            progress.update(task_id, completed=True)

        # Update translation status
        from core.schemas import ProcessingStatus
        for region in page.regions:
            if region.translation:
                region.translation_status = ProcessingStatus.COMPLETED
            else:
                region.translation_status = ProcessingStatus.FAILED

        # Save result
        output_file = output_path or json_path
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(page.model_dump(mode="json"), f, ensure_ascii=False, indent=2)

        translated_count = sum(1 for r in page.regions if r.translation)
        console.print(f"\n[green]✓ Translated {translated_count}/{len(page.regions)} regions[/green]")
        console.print(f"[green]✓ Saved to: {output_file}[/green]")

        # Show sample translations
        console.print("\n[cyan]Sample translations:[/cyan]")
        for idx, region in enumerate(page.regions[:3]):
            if region.translation:
                console.print(f"  [{idx+1}] {region.combined_text[:40]}...")
                console.print(f"      → {region.translation.translated_text[:50]}...")
                console.print()


@app.command()
def render(
    json_path: Path = typer.Argument(..., help="Path to translated page JSON file"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output image path"),
    no_remove_text: bool = typer.Option(False, "--no-remove-text", help="Don't remove original text"),
    remove_sfx: bool = typer.Option(False, "--remove-sfx", help="Also remove SFX text"),
    formats: Optional[str] = typer.Option("png", "--formats", "-f", help="Export formats (comma-separated: png,jpg,pdf)"),
    use_celery: bool = typer.Option(False, "--celery", help="Use Celery worker (async)"),
):
    """
    Re-typeset translated text into the original image.

    Requires a translated JSON file from the 'translate' command.
    Generates the final translated manhwa image.
    """
    if not json_path.exists():
        console.print(f"[red]Error:[/red] JSON file not found: {json_path}")
        raise typer.Exit(1)

    console.print(f"[cyan]Rendering:[/cyan] {json_path}")

    # Parse export formats
    export_formats = [fmt.strip() for fmt in formats.split(',')]

    if use_celery:
        # Async rendering with Celery
        from workers.rendering_tasks import render_page as render_page_task

        console.print("[yellow]Dispatching rendering task...[/yellow]")

        task = render_page_task.delay(
            page_json_path=str(json_path),
            output_path=str(output) if output else None,
            remove_text=not no_remove_text,
            remove_sfx=remove_sfx,
            export_formats=export_formats
        )

        console.print(f"[green]Task ID:[/green] {task.id}")
        console.print("[yellow]Waiting for result...[/yellow]")

        result = task.get()

        if result['success']:
            console.print(f"[green]✓ Rendered {result['rendered_regions']} regions[/green]")
            console.print(f"[green]✓ Output: {result['output_path']}[/green]")
            console.print(f"[green]✓ Duration: {result['duration_seconds']:.2f}s[/green]")

            if len(result.get('exported_paths', [])) > 1:
                console.print(f"[green]✓ Exported {len(result['exported_paths'])} formats[/green]")
        else:
            console.print("[red]✗ Rendering failed[/red]")
            for error in result.get('errors', []):
                console.print(f"  {error}")
    else:
        # Synchronous rendering
        import json
        from core.schemas import Page
        from core.rendering.compositor import ManhwaCompositor

        console.print("[yellow]Rendering synchronously...[/yellow]")

        # Load page JSON
        with open(json_path, 'r', encoding='utf-8') as f:
            page_dict = json.load(f)

        page = Page(**page_dict)

        if not page.regions:
            console.print("[yellow]No regions found to render[/yellow]")
            return

        # Check for translations
        translated_count = sum(1 for r in page.regions if r.translation)
        if translated_count == 0:
            console.print("[red]Error:[/red] No translations found. Run 'translate' command first.")
            raise typer.Exit(1)

        # Determine output path
        if not output:
            output = json_path.parent / f"{json_path.stem}_rendered.png"

        # Initialize compositor
        compositor = ManhwaCompositor()

        # Render page
        from rich.progress import Progress, SpinnerColumn, TextColumn

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task_id = progress.add_task("Rendering image...", total=None)

            rendered_image = compositor.render_page(
                image_path=page.file_path,
                regions=page.regions,
                remove_text=not no_remove_text,
                remove_sfx=remove_sfx,
                output_path=str(output)
            )

            progress.update(task_id, completed=True)

        console.print(f"\n[green]✓ Rendered {translated_count} regions[/green]")
        console.print(f"[green]✓ Saved to: {output}[/green]")

        # Export additional formats
        if len(export_formats) > 1:
            console.print(f"\n[yellow]Exporting additional formats...[/yellow]")
            base_path = str(output.with_suffix(''))
            exported = compositor.export_multiple_formats(
                rendered_image,
                base_path,
                formats=export_formats
            )
            console.print(f"[green]✓ Exported {len(exported)} formats[/green]")


@app.command()
def export(
    image_id: str = typer.Argument(..., help="Image ID to export"),
    format: str = typer.Option("png", "--format", "-f", help="Output format (png, jpg, pdf)"),
    output_dir: Path = typer.Option("./output", "--output", "-o", help="Output directory"),
):
    """
    Export final translated image(s).

    Supports various output formats.
    """
    console.print(f"[yellow]Exporting to:[/yellow] {output_dir}")

    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)

    # TODO: Implement export logic
    console.print("[red]Not implemented yet[/red]")
    raise typer.Exit(1)


@app.command()
def status(
    image_id: Optional[str] = typer.Argument(None, help="Specific image ID"),
):
    """
    Check processing status of images.
    """
    if image_id:
        console.print(f"[yellow]Status for:[/yellow] {image_id}")
    else:
        console.print("[yellow]Overall status:[/yellow]")

    # TODO: Implement status check
    console.print("[red]Not implemented yet[/red]")
    raise typer.Exit(1)


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", help="API host"),
    port: int = typer.Option(8000, "--port", "-p", help="API port"),
    reload: bool = typer.Option(False, "--reload", help="Enable auto-reload"),
):
    """
    Start the FastAPI web server.
    """
    import uvicorn

    console.print(f"[green]Starting API server on {host}:{port}[/green]")

    uvicorn.run(
        "api.app:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


def main():
    """Main entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
