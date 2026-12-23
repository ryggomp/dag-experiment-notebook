"""Right Drawer — Node Inspector for editing experiment data, locking, branching, and notes."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from src.domain import ExperimentNode, KeyValueEntry, Project
from .markdown_renderer import render_markdown_with_math


def render_node_inspector(
    project: Project,
    node: ExperimentNode | None,
    *,
    notes_tab: str,
    on_notes_tab_change: Callable[[str], None],
    on_close: Callable[[], None],
    on_toggle_state: Callable[[str], None],
    on_branch_child: Callable[[str], None],
    on_request_delete_node: Callable[[str], None],
    on_link_edge: Callable[[str, str | None], None],
    on_unlink_edge: Callable[[str], None],
    on_inline_data_change: Callable[[], None],
    on_structural_data_change: Callable[[], None],
    on_download_markdown: Callable[[str], None],
) -> None:
    """Render the contents of the right inspector drawer for the currently selected node."""
    if node is None:
        with ui.column().classes('w-full h-full items-center justify-center p-6 text-center'):
            ui.icon('touch_app', size='40px', color='slate-400').classes('mb-2')
            ui.label('No Node Selected').classes('text-base font-semibold text-slate-700')
            ui.label(
                'Click any experiment card on the canvas to inspect or edit its parameters, '
                'results, DAG links, and Markdown formulas.'
            ).classes('text-xs text-slate-500 mt-1')
        return

    locked = node.isLocked()

    with ui.column().classes('w-full gap-3 p-4 pb-10'):
        # 1. Header bar: Node ID + State Toggle + Close button
        with ui.row().classes('w-full items-center justify-between no-wrap'):
            with ui.row().classes('items-center gap-2'):
                ui.badge(node.id, color='slate-700').classes('font-mono text-xs px-2 py-0.5').mark(
                    f'inspector-node-id-{node.id}'
                )
                ui.label('Node Inspector').classes('text-sm font-bold text-slate-700')

            with ui.row().classes('items-center gap-1 no-wrap'):
                toggle_label = 'Completed 🔒' if locked else 'In Progress'
                toggle_color = 'green-600' if locked else 'blue-600'
                ui.button(
                    toggle_label,
                    on_click=lambda nid=node.id: on_toggle_state(nid),
                    color=toggle_color,
                ).props('unelevated rounded dense no-caps').classes(
                    'text-xs font-semibold px-3 py-1'
                ).mark('inspector-state-toggle-btn')

                ui.button(icon='close', on_click=on_close).props(
                    'flat round dense size=sm color=slate-500'
                ).mark('close-inspector-btn')

        # 2. Yellow Locked Warning Banner
        if locked:
            with ui.row().classes(
                'w-full items-center gap-2 p-2.5 rounded-lg bg-amber-50 border border-amber-300 text-amber-900'
            ).mark('locked-warning-banner'):
                ui.icon('lock', size='18px', color='amber-700')
                ui.label('Node is locked. Switch to In Progress to edit or delete.').classes(
                    'text-xs font-medium leading-snug flex-1'
                )

        # 3. Primary Node Actions (+ Branch Child & Delete)
        with ui.row().classes('w-full items-center gap-2'):
            ui.button(
                '+ Branch Child',
                icon='call_split',
                on_click=lambda nid=node.id: on_branch_child(nid),
                color='primary',
            ).props('unelevated dense no-caps').classes('flex-1 py-1.5 font-semibold text-xs').mark(
                'branch-child-btn'
            )

            delete_btn = (
                ui.button(
                    'Delete',
                    icon='delete_outline',
                    on_click=lambda nid=node.id: on_request_delete_node(nid),
                    color='negative',
                )
                .props('outline dense no-caps')
                .classes('px-3 py-1.5 font-semibold text-xs')
                .mark('delete-node-btn')
            )
            if locked:
                delete_btn.disable()

        ui.separator()

        # 4. Experiment Title (Program Variation)
        def handle_title_change(e) -> None:
            if node.isLocked():
                return
            if node.updateData(e.value or '', node.parameters, node.results, node.mdNote):
                on_inline_data_change()

        title_input = (
            ui.input(
                'Experiment Title (Program Variation)',
                value=node.title,
                on_change=handle_title_change,
            )
            .props('outlined dense')
            .classes('w-full')
            .mark('inspector-title-input')
        )
        if locked:
            title_input.disable()

        # 5. Manual Edge Linker & Outgoing Edges (Link stays enabled even when Completed!)
        with ui.column().classes('w-full gap-1.5'):
            ui.label('DAG Edges (Outgoing)').classes('text-xs font-bold text-slate-700 uppercase tracking-wide')
            target_options = {
                other.id: f'{other.id} — {other.title or other.id}'
                for other in project.nodes
                if other.id != node.id
            }
            with ui.row().classes('w-full items-center gap-1.5 no-wrap'):
                target_select = (
                    ui.select(
                        options=target_options,
                        label='Connect edge to target node...',
                        value=None,
                        clearable=True,
                    )
                    .props('outlined dense')
                    .classes('flex-1')
                    .mark('edge-target-select')
                )
                ui.button(
                    'Link',
                    icon='add_link',
                    on_click=lambda nid=node.id, sel=target_select: on_link_edge(nid, sel.value),
                    color='secondary',
                ).props('unelevated dense no-caps').classes('px-3 py-2 text-xs font-semibold').mark(
                    'link-edge-btn'
                )

            outgoing = project.outgoingEdges(node.id)
            if outgoing:
                with ui.row().classes('w-full gap-1.5 flex-wrap mt-1'):
                    for edge in outgoing:
                        target_node = project.getNode(edge.targetId)
                        target_title = f' ({target_node.title})' if target_node and target_node.title else ''
                        with ui.row().classes(
                            'items-center gap-1 bg-slate-100 border border-slate-200 rounded-full pl-2.5 pr-1 py-0.5'
                        ).mark(f'outgoing-edge-chip-{edge.id}'):
                            ui.label(f'→ {edge.targetId}{target_title}').classes(
                                'text-xs font-mono text-slate-700 truncate max-w-[210px]'
                            )
                            unlink_btn = (
                                ui.button(
                                    '×',
                                    on_click=lambda eid=edge.id: on_unlink_edge(eid),
                                )
                                .props('flat round dense size=xs color=slate-600')
                                .classes('text-xs font-bold')
                                .mark(f'unlink-edge-btn-{edge.id}')
                            )
                            if locked:
                                unlink_btn.disable()
            else:
                ui.label('No outgoing edges yet.').classes('text-[11px] text-slate-400 italic')

        ui.separator()

        # 6. Dynamic Parameters List
        with ui.column().classes('w-full gap-1.5'):
            with ui.row().classes('w-full items-center justify-between'):
                ui.label('Parameters').classes('text-xs font-bold text-slate-700 uppercase tracking-wide')

                def add_parameter_row() -> None:
                    if node.isLocked():
                        return
                    new_params = [*node.cloneParameters(), KeyValueEntry(key='', value='')]
                    if node.updateData(node.title, new_params, node.results, node.mdNote):
                        on_structural_data_change()

                add_param_btn = (
                    ui.button('+ Add Parameter', on_click=add_parameter_row)
                    .props('flat dense no-caps color=primary')
                    .classes('text-xs font-semibold')
                    .mark('add-param-btn')
                )
                if locked:
                    add_param_btn.disable()

            if not node.parameters:
                ui.label('No parameters added.').classes('text-[11px] text-slate-400 italic')

            for idx, entry in enumerate(node.parameters):
                with ui.row().classes('w-full items-center gap-1.5 no-wrap'):
                    def on_param_key_change(e, row_idx: int = idx) -> None:
                        if node.isLocked() or row_idx >= len(node.parameters):
                            return
                        updated = node.cloneParameters()
                        updated[row_idx].key = e.value or ''
                        if node.updateData(node.title, updated, node.results, node.mdNote):
                            on_inline_data_change()

                    def on_param_val_change(e, row_idx: int = idx) -> None:
                        if node.isLocked() or row_idx >= len(node.parameters):
                            return
                        updated = node.cloneParameters()
                        updated[row_idx].value = e.value or ''
                        if node.updateData(node.title, updated, node.results, node.mdNote):
                            on_inline_data_change()

                    def remove_param_row(row_idx: int = idx) -> None:
                        if node.isLocked() or row_idx >= len(node.parameters):
                            return
                        updated = [p.clone() for i, p in enumerate(node.parameters) if i != row_idx]
                        if node.updateData(node.title, updated, node.results, node.mdNote):
                            on_structural_data_change()

                    p_key = (
                        ui.input(placeholder='key', value=entry.key, on_change=on_param_key_change)
                        .props('outlined dense')
                        .classes('flex-1 font-mono text-xs')
                        .mark(f'param-key-{idx}')
                    )
                    p_val = (
                        ui.input(placeholder='value', value=entry.value, on_change=on_param_val_change)
                        .props('outlined dense')
                        .classes('flex-1 font-mono text-xs')
                        .mark(f'param-val-{idx}')
                    )
                    p_del = (
                        ui.button('×', on_click=remove_param_row)
                        .props('flat round dense size=sm color=negative')
                        .mark(f'param-remove-{idx}')
                    )
                    if locked:
                        p_key.disable()
                        p_val.disable()
                        p_del.disable()

        ui.separator()

        # 7. Dynamic Experiment Results / Metrics List
        with ui.column().classes('w-full gap-1.5'):
            with ui.row().classes('w-full items-center justify-between'):
                ui.label('Experiment Results / Metrics').classes(
                    'text-xs font-bold text-slate-700 uppercase tracking-wide'
                )

                def add_result_row() -> None:
                    if node.isLocked():
                        return
                    new_results = [r.clone() for r in node.results] + [KeyValueEntry(key='', value='')]
                    if node.updateData(node.title, node.parameters, new_results, node.mdNote):
                        on_structural_data_change()

                add_res_btn = (
                    ui.button('+ Add Result', on_click=add_result_row)
                    .props('flat dense no-caps color=positive')
                    .classes('text-xs font-semibold')
                    .mark('add-result-btn')
                )
                if locked:
                    add_res_btn.disable()

            if not node.results:
                ui.label('No evaluation metrics recorded yet.').classes('text-[11px] text-slate-400 italic')

            for idx, entry in enumerate(node.results):
                with ui.row().classes('w-full items-center gap-1.5 no-wrap'):
                    def on_res_key_change(e, row_idx: int = idx) -> None:
                        if node.isLocked() or row_idx >= len(node.results):
                            return
                        updated = [r.clone() for r in node.results]
                        updated[row_idx].key = e.value or ''
                        if node.updateData(node.title, node.parameters, updated, node.mdNote):
                            on_inline_data_change()

                    def on_res_val_change(e, row_idx: int = idx) -> None:
                        if node.isLocked() or row_idx >= len(node.results):
                            return
                        updated = [r.clone() for r in node.results]
                        updated[row_idx].value = e.value or ''
                        if node.updateData(node.title, node.parameters, updated, node.mdNote):
                            on_inline_data_change()

                    def remove_res_row(row_idx: int = idx) -> None:
                        if node.isLocked() or row_idx >= len(node.results):
                            return
                        updated = [r.clone() for i, r in enumerate(node.results) if i != row_idx]
                        if node.updateData(node.title, node.parameters, updated, node.mdNote):
                            on_structural_data_change()

                    r_key = (
                        ui.input(placeholder='metric', value=entry.key, on_change=on_res_key_change)
                        .props('outlined dense')
                        .classes('flex-1 font-mono text-xs')
                        .mark(f'result-key-{idx}')
                    )
                    r_val = (
                        ui.input(placeholder='score', value=entry.value, on_change=on_res_val_change)
                        .props('outlined dense')
                        .classes('flex-1 font-mono text-xs')
                        .mark(f'result-val-{idx}')
                    )
                    r_del = (
                        ui.button('×', on_click=remove_res_row)
                        .props('flat round dense size=sm color=negative')
                        .mark(f'result-remove-{idx}')
                    )
                    if locked:
                        r_key.disable()
                        r_val.disable()
                        r_del.disable()

        ui.separator()

        # 8. Markdown & Formula Notes Editor + Preview + .md Download
        with ui.column().classes('w-full gap-1.5'):
            with ui.row().classes('w-full items-center justify-between'):
                ui.label('Markdown & Formula Notes').classes(
                    'text-xs font-bold text-slate-700 uppercase tracking-wide'
                )
                ui.button(
                    '.md',
                    icon='download',
                    on_click=lambda nid=node.id: on_download_markdown(nid),
                ).props('outline dense no-caps size=sm color=slate-700').classes(
                    'px-2.5 text-xs font-mono font-semibold'
                ).mark('download-md-btn')

            @ui.refreshable
            def preview_panel() -> None:
                ui.html(render_markdown_with_math(node.mdNote), sanitize=False).classes(
                    'w-full min-h-[150px] p-3 rounded-lg border border-slate-200 bg-white text-sm text-slate-800'
                ).mark('notes-preview-html')

            def handle_tab_change(e) -> None:
                tab_val = str(e.value or 'write')
                on_notes_tab_change(tab_val)
                if tab_val == 'preview':
                    preview_panel.refresh()

            with ui.tabs(value=notes_tab, on_change=handle_tab_change).props(
                'dense no-caps active-color=primary indicator-color=primary'
            ).classes('w-full border-b border-slate-200') as tabs:
                ui.tab('write', label='Write (.md)').mark('notes-write-tab')
                ui.tab('preview', label='Preview').mark('notes-preview-tab')

            with ui.tab_panels(tabs, value=notes_tab).classes('w-full bg-transparent p-0'):
                with ui.tab_panel('write').classes('p-0 pt-2'):
                    def handle_notes_change(e) -> None:
                        if node.isLocked():
                            return
                        if node.updateData(node.title, node.parameters, node.results, e.value or ''):
                            on_inline_data_change()
                            preview_panel.refresh()

                    notes_area = (
                        ui.textarea(
                            placeholder='Write observations, architecture notes, or LaTeX math ($...$ / $$...$$)...',
                            value=node.mdNote,
                            on_change=handle_notes_change,
                        )
                        .props('outlined rows=6')
                        .classes('w-full font-mono text-xs')
                        .mark('inspector-notes-input')
                    )
                    if locked:
                        notes_area.disable()

                with ui.tab_panel('preview').classes('p-0 pt-2'):
                    preview_panel()
