"""CLI script for processing manhwa pages."""
import json
import sys
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table

app = typer.Typer(name="process", help="Process manhwa pages through OCR pipeline")
console = Console()


def find_images(directory: Path, recursive: bool = False) -> List[Path]:
    """
    Find all image files in a directory.

    Args:
        directory: Directory to search
        recursive: Whether to search recursively

    Returns:
        List of image file paths
    """
    image_extensions = {'.png', '.jpg', '.jpeg', '.webp', '.bmp'}

    if recursive:
        images = [
            p for p in directory.rglob('*')
            if p.suffix.lower() in image_extensions
        ]
    else:
        images = [
            p for p in directory.iterdir()
            if p.is_file() and p.suffix.lower() in image_extensions
        ]

    return sorted(images)


@app.command()
def page(
    image_path: Path = typer.Argument(..., help="Path to manhwa page image"),
    output_dir: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output directory (default: same as image)"
    ),
    no_preprocess: bool = typer.Option(False, "--no-preprocess", help="Skip preprocessing"),
    no_detect: bool = typer.Option(False, "--no-detect", help="Skip bubble detection"),
    no_ocr: bool = typer.Option(False, "--no-ocr", help="Skip OCR"),
    use_celery: bool = typer.Option(False, "--celery", help="Use Celery worker (async)"),
    visualize: bool = typer.Option(True, "--visualize/--no-visualize", help="Generate visualizations"),
):
    """
    Process a single manhwa page.

    Runs: preprocessing → bubble detection → OCR
    """
    if not image_path.exists():
        console.print(f"[red]Error:[/red] Image not found: {image_path}")
        raise typer.Exit(1)

    console.print(f"[cyan]Processing:[/cyan] {image_path}")

    if use_celery:
        # Async processing with Celery
        from workers.tasks import process_page

        console.print("[yellow]Dispatching task to Celery worker...[/yellow]")

        task = process_page.delay(
            page_path=str(image_path),
            output_dir=str(output_dir) if output_dir else None,
            preprocess=not no_preprocess,
            detect_bubbles=not no_detect,
            run_ocr=not no_ocr,
        )

        console.print(f"[green]Task ID:[/green] {task.id}")
        console.print("[yellow]Waiting for result...[/yellow]")

        # Wait for result with progress
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            progress_task = progress.add_task("Processing...", total=None)

            result = task.get()

        console.print("[green]Processing complete![/green]")

        # Display results
        if result['success']:
            page_data = result['page']
            console.print(f"✓ Detected regions: {len(page_data['regions'])}")
            console.print(f"✓ Duration: {result['duration_seconds']:.2f}s")
        else:
            console.print(f"[red]✗ Processing failed[/red]")
            for error in result.get('errors', []):
                console.print(f"  {error}")

    else:
        # Synchronous processing (direct function call)
        console.print("[yellow]Processing synchronously...[/yellow]")

        # Import here to avoid loading heavy modules if using Celery
        import cv2
        from core.cv.preprocess import ImagePreprocessor
        from core.cv.bubbles import BubbleDetector
        from core.ocr.reader import OCRReader
        from core.schemas import Page, PageMetadata, ProcessingStatus

        # Load image
        original_image = cv2.imread(str(image_path))
        if original_image is None:
            console.print(f"[red]Error:[/red] Failed to load image")
            raise typer.Exit(1)

        h, w = original_image.shape[:2]
        console.print(f"Image size: {w}x{h}")

        # Create page metadata
        metadata = PageMetadata(
            original_filename=image_path.name,
            file_size=image_path.stat().st_size,
            image_width=w,
            image_height=h,
            format=image_path.suffix.lstrip('.')
        )

        page = Page(file_path=str(image_path), metadata=metadata)

        # Preprocessing
        processed_image = original_image
        if not no_preprocess:
            console.print("[yellow]Preprocessing...[/yellow]")
            preprocessor = ImagePreprocessor(max_dimension=2048)
            processed_image, applied_steps = preprocessor.process(
                str(image_path),
                resize=True,
                denoise=False,
                deskew=False,
                enhance_contrast=True
            )
            page.preprocessing_applied = applied_steps
            console.print(f"✓ Applied: {', '.join(applied_steps)}")

        # Bubble detection
        if not no_detect:
            console.print("[yellow]Detecting bubbles...[/yellow]")
            detector = BubbleDetector()
            regions = detector.detect(processed_image)
            page.regions = regions
            page.detection_status = ProcessingStatus.COMPLETED
            console.print(f"✓ Detected {len(regions)} regions")

            if visualize and output_dir:
                output_dir.mkdir(parents=True, exist_ok=True)
                vis_image = detector.visualize(processed_image, regions)
                vis_path = output_dir / f"{image_path.stem}_detected.png"
                cv2.imwrite(str(vis_path), vis_image)
                console.print(f"✓ Saved visualization: {vis_path}")

        # OCR
        if not no_ocr and page.regions:
            console.print(f"[yellow]Running OCR on {len(page.regions)} regions...[/yellow]")

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                console=console
            ) as progress:
                ocr_task = progress.add_task("OCR...", total=len(page.regions))

                ocr_reader = OCRReader(language="korean", use_gpu=False)

                for region in page.regions:
                    ocr_lines = ocr_reader.read_region(
                        processed_image,
                        region.bbox,
                        normalize=True,
                        min_confidence=0.3
                    )
                    region.ocr_lines = ocr_lines
                    region.ocr_status = ProcessingStatus.COMPLETED
                    progress.update(ocr_task, advance=1)

            total_lines = sum(len(r.ocr_lines) for r in page.regions)
            console.print(f"✓ Extracted {total_lines} text lines")

        # Sort regions
        if page.regions:
            page.sort_regions_by_reading_order()

        # Save JSON
        if output_dir:
            output_dir.mkdir(parents=True, exist_ok=True)
            json_path = output_dir / f"{image_path.stem}_result.json"

            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(page.model_dump(mode="json"), f, ensure_ascii=False, indent=2)

            console.print(f"✓ Saved results: {json_path}")

        # Display summary
        console.print("\n[green]Processing complete![/green]")
        display_page_summary(page)


@app.command()
def batch(
    directory: Path = typer.Argument(..., help="Directory containing manhwa pages"),
    output_dir: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Output directory (default: same as input)"
    ),
    recursive: bool = typer.Option(False, "--recursive", "-r", help="Search recursively"),
    pattern: Optional[str] = typer.Option(None, "--pattern", help="File name pattern (glob)"),
    use_celery: bool = typer.Option(True, "--celery/--no-celery", help="Use Celery worker"),
    max_workers: int = typer.Option(4, "--workers", help="Max parallel workers"),
):
    """
    Process multiple manhwa pages in batch.
    """
    if not directory.exists():
        console.print(f"[red]Error:[/red] Directory not found: {directory}")
        raise typer.Exit(1)

    # Find images
    console.print(f"[cyan]Scanning:[/cyan] {directory}")
    images = find_images(directory, recursive=recursive)

    if pattern:
        from fnmatch import fnmatch
        images = [img for img in images if fnmatch(img.name, pattern)]

    if not images:
        console.print("[yellow]No images found[/yellow]")
        return

    console.print(f"Found {len(images)} images")

    if use_celery:
        from workers.tasks import process_batch

        console.print(f"[yellow]Dispatching batch to Celery...[/yellow]")

        result = process_batch.delay(
            page_paths=[str(img) for img in images],
            output_dir=str(output_dir) if output_dir else None,
            parallel=True
        )

        console.print(f"[green]Batch ID:[/green] {result.id}")
        console.print("[yellow]Processing in background...[/yellow]")
    else:
        console.print(f"[yellow]Processing {len(images)} images sequentially...[/yellow]")

        for image_path in images:
            console.print(f"\n[cyan]Processing:[/cyan] {image_path.name}")
            # Call page command programmatically
            # (simplified - in practice would refactor shared logic)
            console.print("  [yellow](not implemented in sync mode)[/yellow]")


@app.command()
def status(
    task_id: str = typer.Argument(..., help="Celery task ID")
):
    """
    Check status of a processing task.
    """
    from celery.result import AsyncResult
    from workers.celery_app import app as celery_app

    result = AsyncResult(task_id, app=celery_app)

    console.print(f"[cyan]Task ID:[/cyan] {task_id}")
    console.print(f"[cyan]Status:[/cyan] {result.state}")

    if result.state == "PENDING":
        console.print("[yellow]Task is waiting to be processed...[/yellow]")
    elif result.state == "PROCESSING":
        info = result.info
        if isinstance(info, dict):
            console.print(f"[yellow]Status:[/yellow] {info.get('status', 'unknown')}")
    elif result.state == "SUCCESS":
        console.print("[green]Task completed successfully![/green]")
        data = result.get()
        if data.get('success'):
            page_data = data['page']
            console.print(f"Regions detected: {len(page_data.get('regions', []))}")
            console.print(f"Duration: {data.get('duration_seconds', 0):.2f}s")
    elif result.state == "FAILURE":
        console.print("[red]Task failed![/red]")
        console.print(f"Error: {result.info}")


def display_page_summary(page):
    """Display a summary table of page processing results."""
    table = Table(title="Page Summary")

    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total Regions", str(page.total_regions))

    ocr_complete = sum(1 for r in page.regions if r.ocr_status.value == "completed")
    table.add_row("OCR Complete", f"{ocr_complete}/{page.total_regions}")

    total_lines = sum(len(r.ocr_lines) for r in page.regions)
    table.add_row("Text Lines", str(total_lines))

    avg_conf = sum(r.avg_confidence for r in page.regions) / len(page.regions) if page.regions else 0
    table.add_row("Avg Confidence", f"{avg_conf:.2%}")

    console.print(table)


if __name__ == "__main__":
    app()
