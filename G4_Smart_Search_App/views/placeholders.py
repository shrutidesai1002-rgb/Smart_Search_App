"""Coming Soon pages for modules that will be built in later stages."""

from ui.components import empty_state, page_header
from views.algorithm_explorer import render_algorithm_explorer_view
from views.benchmark_studio import render_benchmark_studio_view
from views.complexity_lab import render_complexity_lab_view
from views.contact_finder import render_contact_finder_view
from views.data_manager import render_data_manager_view
from views.dictionary import render_dictionary_view


def _render_coming_soon(title: str) -> None:
    """Render a consistent placeholder for one future module."""
    page_header(title)
    empty_state("This module will be added in a later project stage.", "Coming soon")


def render_contact_finder() -> None:
    """Render the Smart Contact Finder page."""
    render_contact_finder_view()


def render_dictionary() -> None:
    """Render the Smart Dictionary page."""
    render_dictionary_view()


def render_algorithm_explorer() -> None:
    """Render the interactive Algorithm Explorer page."""
    render_algorithm_explorer_view()


def render_benchmark_studio() -> None:
    """Render the Benchmark Studio page."""
    render_benchmark_studio_view()


def render_complexity_lab() -> None:
    """Render the Complexity Lab page."""
    render_complexity_lab_view()


def render_data_manager() -> None:
    """Render the Data Manager page."""
    render_data_manager_view()