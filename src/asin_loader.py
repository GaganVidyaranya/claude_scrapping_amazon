"""
ASIN Loader - Load and manage ASINs from text files
"""
import re
from pathlib import Path
from typing import List, Set, Optional, Dict
from dataclasses import dataclass, field
from rich.console import Console
from rich.table import Table

console = Console()


@dataclass
class ASINProgress:
    """Track scraping progress for an ASIN"""
    asin: str
    marketplaces_completed: Set[str] = field(default_factory=set)
    marketplaces_failed: Set[str] = field(default_factory=set)
    total_reviews: int = 0
    current_page: Dict[str, int] = field(default_factory=dict)  # marketplace -> page

    @property
    def is_complete(self) -> bool:
        """Check if ASIN has been scraped for all marketplaces"""
        all_marketplaces = {'IT', 'DE', 'ES', 'FR', 'UK', 'US', 'IN', 'CA'}
        return self.marketplaces_completed | self.marketplaces_failed == all_marketplaces


class ASINLoader:
    """Load and validate ASINs from text files"""

    # Valid ASIN pattern (10 alphanumeric characters, usually starting with B0)
    ASIN_PATTERN = re.compile(r'^[A-Z0-9]{10}$')

    def __init__(self):
        self.asins: List[str] = []
        self.progress: Dict[str, ASINProgress] = {}
        self.invalid_entries: List[str] = []

    def load_from_file(self, file_path: str) -> List[str]:
        """
        Load ASINs from a text file

        Args:
            file_path: Path to text file with ASINs (one per line)

        Returns:
            List of valid ASINs
        """
        path = Path(file_path)

        if not path.exists():
            console.print(f"[red]Error: File not found: {file_path}[/red]")
            return []

        self.asins = []
        self.invalid_entries = []

        with open(path, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                # Clean the line
                entry = line.strip().upper()

                # Skip empty lines and comments
                if not entry or entry.startswith('#'):
                    continue

                # Validate ASIN format
                if self.ASIN_PATTERN.match(entry):
                    if entry not in self.asins:
                        self.asins.append(entry)
                        self.progress[entry] = ASINProgress(asin=entry)
                    else:
                        console.print(f"[yellow]Line {line_num}: Duplicate ASIN skipped: {entry}[/yellow]")
                else:
                    self.invalid_entries.append(f"Line {line_num}: {entry}")

        # Report results
        console.print(f"\n[green]✓ Loaded {len(self.asins)} valid ASINs[/green]")

        if self.invalid_entries:
            console.print(f"[yellow]⚠ {len(self.invalid_entries)} invalid entries skipped:[/yellow]")
            for entry in self.invalid_entries[:5]:  # Show first 5 invalid
                console.print(f"  [dim]{entry}[/dim]")
            if len(self.invalid_entries) > 5:
                console.print(f"  [dim]... and {len(self.invalid_entries) - 5} more[/dim]")

        return self.asins

    def load_from_list(self, asin_list: List[str]) -> List[str]:
        """Load ASINs from a Python list"""
        self.asins = []
        self.invalid_entries = []

        for entry in asin_list:
            entry = entry.strip().upper()
            if self.ASIN_PATTERN.match(entry):
                if entry not in self.asins:
                    self.asins.append(entry)
                    self.progress[entry] = ASINProgress(asin=entry)
            else:
                self.invalid_entries.append(entry)

        return self.asins

    def get_pending_asins(self, marketplace: str = None) -> List[str]:
        """Get ASINs that haven't been fully scraped yet"""
        pending = []
        for asin in self.asins:
            prog = self.progress.get(asin)
            if prog:
                if marketplace:
                    if marketplace.upper() not in prog.marketplaces_completed:
                        pending.append(asin)
                elif not prog.is_complete:
                    pending.append(asin)
        return pending

    def mark_marketplace_complete(self, asin: str, marketplace: str, review_count: int = 0):
        """Mark a marketplace as completed for an ASIN"""
        if asin in self.progress:
            self.progress[asin].marketplaces_completed.add(marketplace.upper())
            self.progress[asin].total_reviews += review_count

    def mark_marketplace_failed(self, asin: str, marketplace: str):
        """Mark a marketplace as failed for an ASIN"""
        if asin in self.progress:
            self.progress[asin].marketplaces_failed.add(marketplace.upper())

    def update_page(self, asin: str, marketplace: str, page: int):
        """Update the current page for an ASIN/marketplace"""
        if asin in self.progress:
            self.progress[asin].current_page[marketplace.upper()] = page

    def get_current_page(self, asin: str, marketplace: str) -> int:
        """Get the current page for an ASIN/marketplace"""
        if asin in self.progress:
            return self.progress[asin].current_page.get(marketplace.upper(), 1)
        return 1

    def show_progress(self):
        """Display progress table"""
        table = Table(title="ASIN Scraping Progress")
        table.add_column("ASIN", style="cyan")
        table.add_column("Completed", style="green")
        table.add_column("Failed", style="red")
        table.add_column("Reviews", style="yellow")

        for asin in self.asins[:20]:  # Show first 20
            prog = self.progress.get(asin, ASINProgress(asin=asin))
            completed = ', '.join(sorted(prog.marketplaces_completed)) or '-'
            failed = ', '.join(sorted(prog.marketplaces_failed)) or '-'
            table.add_row(asin, completed, failed, str(prog.total_reviews))

        console.print(table)

        if len(self.asins) > 20:
            console.print(f"[dim]... and {len(self.asins) - 20} more ASINs[/dim]")

    def get_summary(self) -> Dict:
        """Get summary statistics"""
        total = len(self.asins)
        completed = sum(1 for p in self.progress.values() if p.is_complete)
        total_reviews = sum(p.total_reviews for p in self.progress.values())

        return {
            'total_asins': total,
            'completed_asins': completed,
            'pending_asins': total - completed,
            'total_reviews': total_reviews,
        }


def validate_asin(asin: str) -> bool:
    """Quick ASIN validation"""
    return bool(ASINLoader.ASIN_PATTERN.match(asin.upper()))
