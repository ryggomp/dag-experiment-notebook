"""Main single-screen NiceGUI page wiring WorkspaceStore, Header, Drawers, and DAG Canvas."""

from __future__ import annotations

from nicegui import ui

from src.domain import (
    LinkResult,
    ORIENTATION_LR,
    ORIENTATION_TB,
    WorkspaceStore,
    sanitize_filename,
)
from .canvas import render_dag_canvas
from .dialogs import DeleteNodeDialog, DeleteProjectDialog, ImportProjectDialog, NewProjectDialog
from .inspector import render_node_inspector
from .markdown_renderer import APP_GLOBAL_CSS, APP_HEAD_HTML


def build_notebook_page(store: WorkspaceStore | None = None) -> WorkspaceStore:
    """Build the DAG Experiment Notebook single-screen interface for the current client."""
    workspace = store if store is not None else WorkspaceStore()

    ui.page_title('DAG Experiment Notebook')
    ui.add_head_html(APP_HEAD_HTML)
    ui.add_css(APP_GLOBAL_CSS)
    ui.colors(
        primary='#2563EB',
        secondary='#475569',
        positive='#16A34A',
        negative='#DC2626',
        warning='#D97706',
    )

    # UI-only view state (per UC-02 NFR: layout orientation and zoom are not saved to JSON).
    selected_node_id: str | None = None
    orientation: str = ORIENTATION_LR
    zoom_percent: int = 100
    search_query: str = ''
    notes_tab: str = 'write'

    # Forward references populated as layout regions are constructed.
    search_input_ref: dict[str, ui.input] = {}

    def current_selected_node():
        if not selected_node_id:
            return None
        return workspace.activeProject.getNode(selected_node_id)

    def refresh_all(*, rebuild_inspector: bool = True) -> None:
        header_project_badge.refresh()
        search_status_view.refresh()
        project_list_view.refresh()
        canvas_view.refresh()
        if rebuild_inspector:
            inspector_view.refresh()

    # --- Action Handlers ---

    def handle_create_project(name: str, topic: str, preset: str) -> None:
        nonlocal selected_node_id, notes_tab
        proj = workspace.createProject(name, topic, preset)
        workspace.saveAllToJSON()
        selected_node_id = proj.nodes[0].id if proj.nodes else None
        notes_tab = 'write'
        if selected_node_id:
            right_drawer.show()
        else:
            right_drawer.hide()
        refresh_all(rebuild_inspector=True)
        ui.notify(f'Created project "{proj.name}".', type='positive')

    def handle_switch_project(project_id: str) -> None:
        nonlocal selected_node_id, notes_tab
        if project_id == workspace.activeProjectId:
            return
        workspace.switchProject(project_id)
        workspace.saveAllToJSON()
        selected_node_id = None
        notes_tab = 'write'
        right_drawer.hide()
        refresh_all(rebuild_inspector=True)

    def handle_request_delete_project(project_id: str) -> None:
        if len(workspace.projects) <= 1:
            ui.notify('Cannot delete the last remaining project.', type='warning')
            return
        proj = workspace.getProject(project_id)
        if proj is not None:
            delete_project_dialog.open_for(proj)

    def handle_confirm_delete_project(project_id: str) -> None:
        nonlocal selected_node_id
        if not workspace.deleteProject(project_id):
            ui.notify('Cannot delete the last remaining project.', type='warning')
            return
        workspace.saveAllToJSON()
        selected_node_id = None
        right_drawer.hide()
        refresh_all(rebuild_inspector=True)
        ui.notify('Project deleted.', type='info')

    def handle_export_project_json() -> None:
        proj = workspace.activeProject
        json_text = workspace.exportProjectJSON(proj.id)
        filename = f'{sanitize_filename(proj.name, fallback="project")}.json'
        ui.download.content(json_text, filename=filename, media_type='application/json')

    def handle_import_project_json_text(raw_text: str) -> bool:
        nonlocal selected_node_id, notes_tab
        try:
            imported = workspace.importProjectJSON(raw_text)
        except ValueError:
            ui.notify('Invalid JSON file format.', type='negative')
            return False
        workspace.saveAllToJSON()
        selected_node_id = None
        notes_tab = 'write'
        right_drawer.hide()
        refresh_all(rebuild_inspector=True)
        ui.notify(f'Imported project "{imported.name}".', type='positive')
        return True

    def handle_add_root_node() -> None:
        nonlocal selected_node_id, notes_tab
        node = workspace.activeProject.addRootNode()
        workspace.saveAllToJSON()
        selected_node_id = node.id
        notes_tab = 'write'
        right_drawer.show()
        refresh_all(rebuild_inspector=True)

    def handle_select_node(node_id: str) -> None:
        nonlocal selected_node_id
        if workspace.activeProject.getNode(node_id) is None:
            return
        selected_node_id = node_id
        right_drawer.show()
        canvas_view.refresh()
        inspector_view.refresh()

    def handle_close_inspector() -> None:
        nonlocal selected_node_id
        selected_node_id = None
        right_drawer.hide()
        canvas_view.refresh()
        inspector_view.refresh()

    def handle_toggle_node_state(node_id: str) -> None:
        node = workspace.activeProject.getNode(node_id)
        if node is None:
            return
        node.toggleState()
        workspace.saveAllToJSON()
        refresh_all(rebuild_inspector=True)

    def handle_branch_child(parent_id: str) -> None:
        nonlocal selected_node_id, notes_tab
        child = workspace.activeProject.branchNode(parent_id)
        workspace.saveAllToJSON()
        selected_node_id = child.id
        notes_tab = 'write'
        right_drawer.show()
        refresh_all(rebuild_inspector=True)

    def handle_request_delete_node(node_id: str) -> None:
        node = workspace.activeProject.getNode(node_id)
        if node is None or node.isLocked():
            return
        delete_node_dialog.open_for(node)

    def handle_confirm_delete_node(node_id: str) -> None:
        nonlocal selected_node_id
        if not workspace.activeProject.deleteNode(node_id):
            return
        workspace.saveAllToJSON()
        if selected_node_id == node_id:
            selected_node_id = None
            right_drawer.hide()
        refresh_all(rebuild_inspector=True)
        ui.notify(f'Deleted node {node_id}.', type='info')

    def handle_link_edge(source_id: str, target_id: str | None) -> None:
        result = workspace.activeProject.connectEdge(source_id, target_id)
        if result == LinkResult.NO_TARGET:
            ui.notify('Select a target node first.', type='warning')
            return
        if result == LinkResult.DUPLICATE:
            ui.notify('Edge already exists between these nodes.', type='negative')
            return
        if result == LinkResult.CYCLE:
            ui.notify('Cycle detected! DAG cannot contain loops.', type='negative')
            return
        workspace.saveAllToJSON()
        canvas_view.refresh()
        inspector_view.refresh()
        ui.notify(f'Linked {source_id} → {target_id}.', type='positive')

    def handle_unlink_edge(edge_id: str) -> None:
        if workspace.activeProject.removeEdge(edge_id):
            workspace.saveAllToJSON()
            canvas_view.refresh()
            inspector_view.refresh()

    def handle_inline_node_edit() -> None:
        """Persist and refresh canvas/badges without destroying focused inspector inputs."""
        workspace.saveAllToJSON()
        search_status_view.refresh()
        canvas_view.refresh()

    def handle_structural_node_edit() -> None:
        """Persist and rebuild inspector + canvas when parameter/result rows are added/removed."""
        workspace.saveAllToJSON()
        search_status_view.refresh()
        canvas_view.refresh()
        inspector_view.refresh()

    def handle_download_node_markdown(node_id: str) -> None:
        proj = workspace.activeProject
        node = proj.getNode(node_id)
        if node is None:
            return
        md_doc = node.toMarkdownDocument(proj.name)
        filename = f'{sanitize_filename(node.title or node.id, fallback=node.id)}.md'
        ui.download.content(md_doc, filename=filename, media_type='text/markdown')

    def handle_toggle_orientation() -> None:
        nonlocal orientation
        orientation = ORIENTATION_TB if orientation == ORIENTATION_LR else ORIENTATION_LR
        canvas_view.refresh()

    def handle_zoom_change(new_zoom: int) -> None:
        nonlocal zoom_percent
        zoom_percent = max(50, min(150, int(new_zoom)))
        canvas_view.refresh()

    def handle_search_change(e) -> None:
        nonlocal search_query
        search_query = e.value or ''
        search_status_view.refresh()
        canvas_view.refresh()

    def handle_clear_search() -> None:
        nonlocal search_query
        search_query = ''
        if 'input' in search_input_ref:
            search_input_ref['input'].value = ''
        search_status_view.refresh()
        canvas_view.refresh()

    def handle_notes_tab_change(new_tab: str) -> None:
        nonlocal notes_tab
        notes_tab = new_tab

    # --- Dialogs ---
    new_project_dialog = NewProjectDialog(on_create=handle_create_project)
    delete_project_dialog = DeleteProjectDialog(on_confirm=handle_confirm_delete_project)
    import_project_dialog = ImportProjectDialog(on_import_json_text=handle_import_project_json_text)
    delete_node_dialog = DeleteNodeDialog(on_confirm=handle_confirm_delete_node)

    # --- Refreshable UI Subtrees ---

    @ui.refreshable
    def header_project_badge() -> None:
        ui.badge(workspace.activeProject.name, color='blue-100').props(
            'text-color=blue-900'
        ).classes('text-xs font-semibold px-2.5 py-1 rounded-full').mark('active-project-badge')

    @ui.refreshable
    def search_status_view() -> None:
        cleaned = search_query.strip()
        if not cleaned:
            return
        proj = workspace.activeProject
        matched_count = len(proj.searchNodes(cleaned))
        total_count = len(proj.nodes)
        label = f'{matched_count} / {total_count} matches'
        with ui.row().classes('items-center gap-1 no-wrap'):
            ui.badge(label, color='amber-500').props('text-color=slate-950').classes(
                'text-[11px] font-bold px-2 py-0.5'
            ).mark('search-match-badge')
            ui.button(icon='close', on_click=handle_clear_search).props(
                'flat round dense size=xs color=slate-600'
            ).mark('search-clear-btn')

    @ui.refreshable
    def project_list_view() -> None:
        with ui.column().classes('w-full gap-2'):
            for proj in workspace.projects:
                is_active = proj.id == workspace.activeProjectId
                border_cls = (
                    'border-blue-500 bg-blue-50/70 ring-1 ring-blue-400'
                    if is_active
                    else 'border-slate-200 bg-white hover:border-slate-300'
                )
                with ui.card().classes(
                    f'w-full p-3 rounded-xl shadow-none border transition {border_cls}'
                ).mark(f'project-card-{proj.id}'):
                    with ui.row().classes('w-full items-start justify-between no-wrap gap-2'):
                        with ui.column().classes('flex-1 gap-1 cursor-pointer min-w-0').on(
                            'click', lambda _e, pid=proj.id: handle_switch_project(pid)
                        ).mark(f'project-select-{proj.id}'):
                            ui.label(proj.name).classes(
                                'text-sm font-bold text-slate-800 truncate w-full'
                            )
                            ui.badge(proj.topic, color='slate-200').props(
                                'text-color=slate-700'
                            ).classes('text-[11px] font-medium px-2 py-0.5 w-fit')
                            with ui.row().classes('items-center gap-3 mt-1 text-[11px] text-slate-500'):
                                ui.label(f'{len(proj.nodes)} nodes').mark(
                                    f'project-total-count-{proj.id}'
                                )
                                ui.label(f'{proj.lockedNodeCount()} locked 🔒').mark(
                                    f'project-locked-count-{proj.id}'
                                )

                        ui.button(
                            icon='delete_outline',
                            on_click=lambda pid=proj.id: handle_request_delete_project(pid),
                        ).props('flat round dense size=sm color=slate-500').mark(
                            f'delete-project-btn-{proj.id}'
                        )

    @ui.refreshable
    def canvas_view() -> None:
        render_dag_canvas(
            workspace.activeProject,
            selected_node_id=selected_node_id,
            orientation=orientation,
            zoom_percent=zoom_percent,
            search_query=search_query,
            on_select_node=handle_select_node,
            on_create_first_node=handle_add_root_node,
            on_toggle_orientation=handle_toggle_orientation,
            on_zoom_change=handle_zoom_change,
        )

    @ui.refreshable
    def inspector_view() -> None:
        render_node_inspector(
            workspace.activeProject,
            current_selected_node(),
            notes_tab=notes_tab,
            on_notes_tab_change=handle_notes_tab_change,
            on_close=handle_close_inspector,
            on_toggle_state=handle_toggle_node_state,
            on_branch_child=handle_branch_child,
            on_request_delete_node=handle_request_delete_node,
            on_link_edge=handle_link_edge,
            on_unlink_edge=handle_unlink_edge,
            on_inline_data_change=handle_inline_node_edit,
            on_structural_data_change=handle_structural_node_edit,
            on_download_markdown=handle_download_node_markdown,
        )

    # --- 1. Top Bar (ui.header) ---
    with ui.header(elevated=False).classes(
        'bg-white text-slate-800 border-b border-slate-200 px-4 py-2 items-center justify-between gap-3 no-wrap'
    ):
        with ui.row().classes('items-center gap-2.5 no-wrap shrink-0'):
            ui.button(icon='menu', on_click=lambda: left_drawer.toggle()).props(
                'flat round dense color=slate-700'
            ).mark('menu-toggle-btn')
            ui.icon('hub', size='24px', color='primary')
            ui.label('DAG Experiment Notebook').classes('text-base font-extrabold tracking-tight')
            header_project_badge()

        # Search & Metric Filter Box
        with ui.row().classes(
            'items-center gap-1.5 flex-1 max-w-xl bg-slate-100 rounded-lg px-2.5 py-0.5 border border-slate-200 no-wrap'
        ):
            ui.icon('search', size='18px').classes('text-slate-400')
            search_input_ref['input'] = (
                ui.input(
                    placeholder='Search text or filter metrics (e.g. accuracy > 0.9, loss < 0.2)...',
                    on_change=handle_search_change,
                )
                .props('borderless dense')
                .classes('flex-1 text-xs')
                .mark('search-input')
            )
            search_status_view()

        # Action Buttons
        with ui.row().classes('items-center gap-2 no-wrap shrink-0'):
            ui.button('+ Root Node', icon='add', on_click=handle_add_root_node, color='primary').props(
                'unelevated dense no-caps'
            ).classes('px-3 py-1.5 text-xs font-semibold').mark('add-root-btn')

            ui.button('Import JSON', icon='upload_file', on_click=import_project_dialog.open).props(
                'outline dense no-caps color=slate-700'
            ).classes('px-2.5 py-1.5 text-xs font-semibold').mark('import-json-btn')

            ui.button('Export JSON', icon='download', on_click=handle_export_project_json).props(
                'outline dense no-caps color=slate-700'
            ).classes('px-2.5 py-1.5 text-xs font-semibold').mark('export-json-btn')

    # --- 2. Left Drawer — Research Project Switcher ---
    with ui.left_drawer(value=True, bordered=True).props('width=290').classes(
        'bg-slate-50 p-4 flex flex-col justify-between'
    ) as left_drawer:
        with ui.column().classes('w-full gap-3'):
            with ui.row().classes('w-full items-center justify-between'):
                ui.label('Research Projects').classes(
                    'text-xs font-extrabold uppercase tracking-wider text-slate-500'
                )
                ui.button(
                    '+ New Project',
                    on_click=new_project_dialog.open,
                    color='primary',
                ).props('unelevated dense no-caps size=sm').classes(
                    'px-2.5 py-1 text-xs font-semibold'
                ).mark('new-project-btn')

            project_list_view()

    # --- 3. Right Drawer — Node Inspector ---
    with ui.right_drawer(value=False, bordered=True).props('width=390').classes(
        'bg-white p-0'
    ) as right_drawer:
        inspector_view()

    # --- 4. Center Canvas ---
    ui.query('.nicegui-content').classes('p-0 m-0 w-full overflow-hidden')
    canvas_view()

    return workspace


def register_pages() -> None:
    """Register the root route for the NiceGUI application."""

    @ui.page('/')
    def index_page() -> None:
        build_notebook_page()
