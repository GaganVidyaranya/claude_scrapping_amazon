"""
Detection Handler - Detects and handles captchas, blocks, and rate limiting
"""
import re
from enum import Enum
from typing import Optional, Tuple
from dataclasses import dataclass
from bs4 import BeautifulSoup
from rich.console import Console
from rich.panel import Panel

console = Console()


class DetectionType(Enum):
    """Types of detection/blocking"""
    NONE = "none"
    CAPTCHA = "captcha"
    BLOCKED = "blocked"
    RATE_LIMITED = "rate_limited"
    LOGIN_REQUIRED = "login_required"
    BOT_CHECK = "bot_check"
    PAGE_NOT_FOUND = "page_not_found"
    NO_REVIEWS = "no_reviews"
    NETWORK_ERROR = "network_error"


@dataclass
class DetectionResult:
    """Result of detection check"""
    detection_type: DetectionType
    message: str
    should_pause: bool = False
    should_rotate_proxy: bool = False
    should_retry: bool = False
    retry_delay: int = 0


class DetectionHandler:
    """Handles detection of blocks, captchas, and rate limiting"""

    # Patterns that indicate captcha
    CAPTCHA_PATTERNS = [
        r'captcha',
        r'robot',
        r'automated access',
        r'unusual traffic',
        r'verify you are a human',
        r'complete the security check',
        r'api-services-support@amazon',
        r'enter the characters',
    ]

    # Patterns that indicate blocking
    BLOCK_PATTERNS = [
        r'sorry.*trouble processing',
        r'access denied',
        r'request could not be satisfied',
        r'service unavailable',
        r'something went wrong',
        r'page not available',
    ]

    # Patterns that indicate rate limiting
    RATE_LIMIT_PATTERNS = [
        r'slow down',
        r'too many requests',
        r'try again later',
        r'temporarily unavailable',
    ]

    # Patterns that indicate login required
    LOGIN_PATTERNS = [
        r'sign.*in',
        r'log.*in.*continue',
        r'create.*account',
    ]

    # Patterns that indicate no reviews
    NO_REVIEWS_PATTERNS = [
        r'no customer reviews',
        r'be the first to review',
        r'0 global ratings',
        r'no reviews yet',
    ]

    def __init__(self):
        self.consecutive_blocks = 0
        self.total_captchas = 0
        self.total_blocks = 0

    def check_response(self, response_text: str, status_code: int) -> DetectionResult:
        """
        Check response for signs of detection/blocking

        Args:
            response_text: HTML response text
            status_code: HTTP status code

        Returns:
            DetectionResult with detection type and recommendations
        """
        text_lower = response_text.lower()

        # Check status code first
        if status_code == 503:
            self.consecutive_blocks += 1
            self.total_blocks += 1
            return DetectionResult(
                detection_type=DetectionType.RATE_LIMITED,
                message="Service unavailable (503) - Rate limited",
                should_pause=True,
                should_rotate_proxy=True,
                should_retry=True,
                retry_delay=60
            )

        if status_code == 403:
            self.consecutive_blocks += 1
            self.total_blocks += 1
            return DetectionResult(
                detection_type=DetectionType.BLOCKED,
                message="Access forbidden (403) - IP may be blocked",
                should_pause=True,
                should_rotate_proxy=True,
                should_retry=True,
                retry_delay=30
            )

        if status_code == 404:
            return DetectionResult(
                detection_type=DetectionType.PAGE_NOT_FOUND,
                message="Page not found (404) - Product may not exist",
                should_pause=False,
                should_retry=False
            )

        if status_code != 200:
            return DetectionResult(
                detection_type=DetectionType.NETWORK_ERROR,
                message=f"Unexpected status code: {status_code}",
                should_retry=True,
                retry_delay=10
            )

        # Check for captcha
        for pattern in self.CAPTCHA_PATTERNS:
            if re.search(pattern, text_lower):
                self.total_captchas += 1
                return DetectionResult(
                    detection_type=DetectionType.CAPTCHA,
                    message="CAPTCHA detected - Manual intervention required",
                    should_pause=True,
                    should_rotate_proxy=True,
                    should_retry=False
                )

        # Check for blocking
        for pattern in self.BLOCK_PATTERNS:
            if re.search(pattern, text_lower):
                self.consecutive_blocks += 1
                self.total_blocks += 1
                return DetectionResult(
                    detection_type=DetectionType.BLOCKED,
                    message="Access blocked - Rotating proxy",
                    should_pause=True,
                    should_rotate_proxy=True,
                    should_retry=True,
                    retry_delay=30
                )

        # Check for rate limiting
        for pattern in self.RATE_LIMIT_PATTERNS:
            if re.search(pattern, text_lower):
                return DetectionResult(
                    detection_type=DetectionType.RATE_LIMITED,
                    message="Rate limited - Slowing down",
                    should_pause=True,
                    should_retry=True,
                    retry_delay=45
                )

        # Check for no reviews
        for pattern in self.NO_REVIEWS_PATTERNS:
            if re.search(pattern, text_lower):
                return DetectionResult(
                    detection_type=DetectionType.NO_REVIEWS,
                    message="No reviews found for this product",
                    should_pause=False,
                    should_retry=False
                )

        # Success - reset consecutive blocks counter
        self.consecutive_blocks = 0

        return DetectionResult(
            detection_type=DetectionType.NONE,
            message="OK",
            should_pause=False
        )

    def alert_user(self, result: DetectionResult):
        """Display alert to user about detection"""
        if result.detection_type == DetectionType.CAPTCHA:
            console.print(Panel(
                "[bold red]🚨 CAPTCHA DETECTED 🚨[/bold red]\n\n"
                "Amazon is showing a CAPTCHA challenge.\n\n"
                "[yellow]Options:[/yellow]\n"
                "1. Wait - The scraper is paused\n"
                "2. Change proxy credentials\n"
                "3. Try again with different settings\n\n"
                "[dim]Press Enter when ready to continue...[/dim]",
                title="Manual Intervention Required",
                border_style="red"
            ))

        elif result.detection_type == DetectionType.BLOCKED:
            console.print(Panel(
                f"[bold yellow]⚠️ BLOCKED DETECTED ⚠️[/bold yellow]\n\n"
                f"{result.message}\n\n"
                f"[dim]Consecutive blocks: {self.consecutive_blocks}[/dim]\n"
                f"[dim]Total blocks: {self.total_blocks}[/dim]\n\n"
                "[cyan]Automatically rotating proxy and retrying...[/cyan]",
                title="Access Blocked",
                border_style="yellow"
            ))

        elif result.detection_type == DetectionType.RATE_LIMITED:
            console.print(Panel(
                f"[bold yellow]⏳ RATE LIMITED ⏳[/bold yellow]\n\n"
                f"{result.message}\n\n"
                f"[cyan]Waiting {result.retry_delay} seconds before retry...[/cyan]",
                title="Rate Limited",
                border_style="yellow"
            ))

    def should_abort(self) -> Tuple[bool, str]:
        """Check if scraping should be aborted due to too many blocks"""
        if self.consecutive_blocks >= 5:
            return True, "Too many consecutive blocks - consider changing proxy credentials"
        if self.total_captchas >= 3:
            return True, "Too many CAPTCHAs encountered - manual intervention recommended"
        return False, ""

    def get_stats(self) -> dict:
        """Get detection statistics"""
        return {
            'consecutive_blocks': self.consecutive_blocks,
            'total_blocks': self.total_blocks,
            'total_captchas': self.total_captchas,
        }

    def reset_stats(self):
        """Reset all statistics"""
        self.consecutive_blocks = 0
        self.total_blocks = 0
        self.total_captchas = 0
