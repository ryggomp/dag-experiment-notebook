"""Application entry point for DAG Experiment Notebook."""

from __future__ import annotations

import os

from nicegui import ui

from src.ui import register_pages

register_pages()

if __name__ in {'__main__', '__mp_main__'}:
    port = int(os.environ.get('PORT', '8080'))
    ui.run(
        title='DAG Experiment Notebook',
        port=port,
        reload=False,
        show=False,
    )
