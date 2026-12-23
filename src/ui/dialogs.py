"""Modal dialogs for project creation, project deletion, JSON import, and node deletion."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import events, ui

from src.domain import ExperimentNode, PRESET_AI_TEMPLATE, PRESET_BLANK, Project


class NewProjectDialog:
    """Modal dialog for creating a new research project (UC-01)."""

    def __init__(self, on_create: Callable[[str, str, str], None]) -> None:
        self._on_create = on_create
        with ui.dialog() as self.dialog, ui.card().classes('w-[440px] max-w-[95vw] p-6 rounded-2xl'):
            ui.label('Create New Research Project').classes('text-lg font-bold text-slate-800')
            ui.label('Each project is an isolated DAG experiment notebook.').classes(
                'text-xs text-slate-500 mb-3'
            )

            self.name_input = (
                ui.input(
                    'Project Name',
                    placeholder='e.g. Transformer Hyperparameter Sweep',
                    validation={'Project Name is required': lambda v: bool((v or '').strip())},
                )
                .props('outlined dense')
                .classes('w-full mb-2')
                .mark('new-project-name-input')
            )

            self.topic_input = (
                ui.input(
                    'Research Topic',
                    placeholder='e.g. NLP / Time-Series Forecasting',
                    validation={'Research Topic is required': lambda v: bool((v or '').strip())},
                )
                .props('outlined dense')
                .classes('w-full mb-3')
                .mark('new-project-topic-input')
            )

            ui.label('Starter Preset').classes('text-xs font-semibold text-slate-600 mb-1')
            self.preset_radio = (
                ui.radio(
                    {
                        PRESET_BLANK: 'Blank Canvas',
                        PRESET_AI_TEMPLATE: 'AI Model Template',
                    },
                    value=PRESET_BLANK,
                )
                .classes('w-full text-sm mb-1')
                .mark('new-project-preset-radio')
            )
            ui.label(
                'AI Model Template pre-fills Baseline Model v1 with alpha, learning_rate, and batch_size.'
            ).classes('text-[11px] text-slate-400 mb-4')

            with ui.row().classes('w-full justify-end gap-2'):
                ui.button('Cancel', on_click=self.dialog.close).props('flat no-caps color=slate-600')
                ui.button('Create Project', on_click=self._submit, color='primary').props(
                    'unelevated no-caps'
                ).mark('create-project-submit-btn')

    def open(self) -> None:
        self.name_input.value = ''
        self.topic_input.value = ''
        self.preset_radio.value = PRESET_BLANK
        self.name_input.error = None
        self.topic_input.error = None
        self.dialog.open()

    def _submit(self) -> None:
        name_ok = self.name_input.validate()
        topic_ok = self.topic_input.validate()
        name = (self.name_input.value or '').strip()
        topic = (self.topic_input.value or '').strip()
        if not name_ok or not topic_ok or not name or not topic:
            ui.notify('Project Name and Research Topic are required.', type='warning')
            return
        preset = str(self.preset_radio.value or PRESET_BLANK)
        self._on_create(name, topic, preset)
        self.dialog.close()


class DeleteProjectDialog:
    """Confirmation modal before deleting a research project."""

    def __init__(self, on_confirm: Callable[[str], None]) -> None:
        self._on_confirm = on_confirm
        self._target_project_id: str | None = None
        with ui.dialog() as self.dialog, ui.card().classes('w-[400px] max-w-[95vw] p-6 rounded-2xl'):
            ui.label('Delete Research Project').classes('text-lg font-bold text-slate-800')
            self.message_label = ui.label('').classes('text-sm text-slate-600 my-2')
            with ui.row().classes('w-full justify-end gap-2 mt-3'):
                ui.button('Cancel', on_click=self.dialog.close).props('flat no-caps color=slate-600')
                ui.button('Delete Project', on_click=self._confirm, color='negative').props(
                    'unelevated no-caps'
                ).mark('confirm-delete-project-btn')

    def open_for(self, project: Project) -> None:
        self._target_project_id = project.id
        locked = project.lockedNodeCount()
        extra = f' (includes {locked} locked Completed node(s))' if locked else ''
        self.message_label.set_text(
            f'Delete "{project.name}" with {len(project.nodes)} node(s){extra}? This cannot be undone.'
        )
        self.dialog.open()

    def _confirm(self) -> None:
        if self._target_project_id:
            self._on_confirm(self._target_project_id)
        self.dialog.close()


class ImportProjectDialog:
    """Modal dialog with file uploader for importing a project .json graph."""

    def __init__(self, on_import_json_text: Callable[[str], bool]) -> None:
        self._on_import_json_text = on_import_json_text
        with ui.dialog() as self.dialog, ui.card().classes('w-[420px] max-w-[95vw] p-6 rounded-2xl'):
            ui.label('Import Project from JSON').classes('text-lg font-bold text-slate-800')
            ui.label(
                'Select a valid project .json file containing nodes and acyclic edges.'
            ).classes('text-xs text-slate-500 mb-3')

            self.uploader = (
                ui.upload(
                    label='Choose .json file',
                    auto_upload=True,
                    multiple=False,
                    on_upload=self._handle_upload,
                )
                .props('accept=.json,application/json flat bordered')
                .classes('w-full')
                .mark('import-json-upload')
            )

            with ui.row().classes('w-full justify-end mt-4'):
                ui.button('Close', on_click=self.dialog.close).props('flat no-caps color=slate-600')

    def open(self) -> None:
        self.uploader.reset()
        self.dialog.open()

    async def _handle_upload(self, e: events.UploadEventArguments) -> None:
        try:
            raw_text = await e.file.text()
        except Exception:
            ui.notify('Invalid JSON file format.', type='negative')
            self.uploader.reset()
            return

        ok = self._on_import_json_text(raw_text)
        self.uploader.reset()
        if ok:
            self.dialog.close()


class DeleteNodeDialog:
    """Confirmation modal before deleting an unlocked ExperimentNode."""

    def __init__(self, on_confirm: Callable[[str], None]) -> None:
        self._on_confirm = on_confirm
        self._target_node_id: str | None = None
        with ui.dialog() as self.dialog, ui.card().classes('w-[380px] max-w-[95vw] p-6 rounded-2xl'):
            ui.label('Delete Experiment Node').classes('text-lg font-bold text-slate-800')
            self.message_label = ui.label('').classes('text-sm text-slate-600 my-2')
            with ui.row().classes('w-full justify-end gap-2 mt-3'):
                ui.button('Cancel', on_click=self.dialog.close).props('flat no-caps color=slate-600')
                ui.button('Confirm Delete', on_click=self._confirm, color='negative').props(
                    'unelevated no-caps'
                ).mark('confirm-delete-node-btn')

    def open_for(self, node: ExperimentNode) -> None:
        self._target_node_id = node.id
        self.message_label.set_text(
            f'Delete "{node.title or node.id}" ({node.id}) and all connected edges?'
        )
        self.dialog.open()

    def _confirm(self) -> None:
        if self._target_node_id:
            self._on_confirm(self._target_node_id)
        self.dialog.close()
