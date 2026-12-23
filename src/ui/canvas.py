"""Center Canvas — Auto-Layout DAG Viewer with SVG curved edges, cards, and zoom/layout bar."""

from __future__ import annotations

from collections.abc import Callable
import html

from nicegui import ui

from src.domain import (
    CARD_HEIGHT,
    CARD_WIDTH,
    ExperimentNode,
    ORIENTATION_LR,
    ORIENTATION_TB,
    Point,
    Project,
    normalize_orientation,
)


def build_svg_edges(
    project: Project,
    coords: dict[str, Point],
    orientation: str,
    stage_width: int,
    stage_height: int,
) -> str:
    """Generate an absolute-positioned SVG overlay containing curved directed DAG arrows."""
    mode = normalize_orientation(orientation)
    paths: list[str] = []
    for edge in project.edges:
        src = coords.get(edge.sourceId)
        dst = coords.get(edge.targetId)
        if src is None or dst is None:
            continue

        if mode == ORIENTATION_LR:
            sx = src.x + CARD_WIDTH
            sy = src.y + CARD_HEIGHT / 2.0
            tx = dst.x
            ty = dst.y + CARD_HEIGHT / 2.0
            dx = max(48.0, abs(tx - sx) * 0.5)
            d = f'M {sx:.1f} {sy:.1f} C {sx + dx:.1f} {sy:.1f}, {tx - dx:.1f} {ty:.1f}, {tx:.1f} {ty:.1f}'
        else:
            sx = src.x + CARD_WIDTH / 2.0
            sy = src.y + CARD_HEIGHT
            tx = dst.x + CARD_WIDTH / 2.0
            ty = dst.y
            dy = max(44.0, abs(ty - sy) * 0.5)
            d = f'M {sx:.1f} {sy:.1f} C {sx:.1f} {sy + dy:.1f}, {tx:.1f} {ty - dy:.1f}, {tx:.1f} {ty:.1f}'

        safe_edge_id = html.escape(edge.id, quote=True)
        paths.append(
            f'<path id="{safe_edge_id}" d="{d}" fill="none" stroke="#64748B" '
            f'stroke-width="2.2" marker-end="url(#dag-arrowhead)" />'
        )

    joined_paths = '\n'.join(paths)
    return (
        f'<svg width="{stage_width}" height="{stage_height}" '
        f'viewBox="0 0 {stage_width} {stage_height}" '
        f'style="position:absolute;left:0;top:0;pointer-events:none;overflow:visible;">'
        '<defs>'
        '<marker id="dag-arrowhead" markerWidth="10" markerHeight="8" refX="9" refY="4" '
        'orient="auto" markerUnits="strokeWidth">'
        '<path d="M 0 0 L 10 4 L 0 8 z" fill="#64748B" />'
        '</marker>'
        '</defs>'
        f'{joined_paths}'
        '</svg>'
    )


def render_node_card(
    node: ExperimentNode,
    point: Point,
    *,
    is_selected: bool,
    filter_active: bool,
    is_matched: bool,
    on_select: Callable[[str], None],
) -> None:
    """Render a single positioned experiment card on the DAG canvas."""
    card_classes = [
        'dag-node-card',
        'cursor-pointer',
        'bg-white',
        'rounded-xl',
        'p-3',
        'border',
        'flex',
        'flex-col',
        'justify-between',
    ]
    inline_opacity = ''
    if filter_active:
        if is_matched:
            card_classes.extend(['ring-4', 'ring-amber-400', 'border-amber-500', 'shadow-lg'])
        else:
            card_classes.extend(['opacity-30', 'border-slate-200'])
            inline_opacity = 'opacity: 0.3;'
    elif is_selected:
        card_classes.extend(['ring-2', 'ring-blue-500', 'border-blue-500', 'shadow-md'])
    else:
        card_classes.extend(['border-slate-200', 'shadow-sm'])

    pos_style = (
        f'position:absolute; left:{point.x:.1f}px; top:{point.y:.1f}px; '
        f'width:{CARD_WIDTH}px; min-height:{CARD_HEIGHT}px; {inline_opacity}'
    )

    card = ui.card().classes(' '.join(card_classes)).style(pos_style)
    card.mark(f'node-card-{node.id}')
    if filter_active:
        card.mark(f'node-match-{node.id}' if is_matched else f'node-dim-{node.id}')
    card.on('click', lambda _e, nid=node.id: on_select(nid))

    with card:
        # Top row: Experiment Title + Status Badge
        with ui.column().classes('w-full gap-1'):
            with ui.row().classes('w-full items-start justify-between no-wrap gap-1'):
                title_text = node.title.strip() or node.id
                ui.label(title_text).classes(
                    'text-sm font-bold text-slate-800 leading-snug truncate max-w-[135px]'
                )
                if node.isLocked():
                    ui.badge('Completed 🔒', color='green-600').classes(
                        'text-[11px] px-2 py-0.5 font-medium shrink-0'
                    )
                else:
                    ui.badge('In Progress', color='blue-600').classes(
                        'text-[11px] px-2 py-0.5 font-medium shrink-0'
                    )

            # Up to 3 parameter chips (key=value)
            with ui.row().classes('w-full gap-1 flex-wrap mt-1'):
                if node.parameters:
                    for param in node.parameters[:3]:
                        ui.label(f'{param.key}={param.value}').classes(
                            'text-[11px] bg-slate-100 text-slate-700 px-1.5 py-0.5 '
                            'rounded font-mono truncate max-w-[220px]'
                        )
                    if len(node.parameters) > 3:
                        ui.label(f'+{len(node.parameters) - 3} more').classes(
                            'text-[10px] text-slate-400 px-1 py-0.5'
                        )
                else:
                    ui.label('No parameters').classes('text-[11px] text-slate-400 italic')

            # Up to 2 result chips (key: value)
            if node.results:
                with ui.row().classes('w-full gap-1 flex-wrap mt-0.5'):
                    for res in node.results[:2]:
                        ui.label(f'{res.key}: {res.value}').classes(
                            'text-[11px] bg-emerald-50 text-emerald-700 border border-emerald-200 '
                            'px-1.5 py-0.5 rounded font-mono truncate max-w-[220px]'
                        )
                    if len(node.results) > 2:
                        ui.label(f'+{len(node.results) - 2} more').classes(
                            'text-[10px] text-emerald-500 px-1 py-0.5'
                        )

        # Footer: Node ID
        with ui.row().classes('w-full items-center justify-between pt-1 border-t border-slate-100 mt-1'):
            ui.label(node.id).classes('text-[11px] font-mono text-slate-400')
            if node.mdNote.strip():
                ui.icon('description', size='14px').classes('text-slate-400')


def render_dag_canvas(
    project: Project,
    *,
    selected_node_id: str | None,
    orientation: str,
    zoom_percent: int,
    search_query: str,
    on_select_node: Callable[[str], None],
    on_create_first_node: Callable[[], None],
    on_toggle_orientation: Callable[[], None],
    on_zoom_change: Callable[[int], None],
) -> None:
    """Render the full center DAG canvas (empty state or auto-layout graph + floating controls)."""
    mode = normalize_orientation(orientation)

    with ui.element('div').classes(
        'dag-canvas-bg relative w-full h-[calc(100vh-64px)] overflow-auto'
    ).mark('dag-canvas-container'):
        if not project.nodes:
            with ui.column().classes('w-full h-full items-center justify-center p-6'):
                with ui.card().classes(
                    'max-w-md w-full p-8 items-center text-center rounded-2xl shadow-sm border border-slate-200 bg-white'
                ).mark('blank-canvas-card'):
                    ui.icon('account_tree', size='48px', color='blue-500').classes('mb-2')
                    ui.label('Blank DAG Canvas').classes('text-xl font-bold text-slate-800')
                    ui.label(
                        'Start recording your AI experiments visually. Branch trials to inherit '
                        'hyperparameters automatically and track metric improvements.'
                    ).classes('text-sm text-slate-500 mt-1 mb-5')
                    ui.button(
                        'Create First Experiment Node',
                        icon='add_circle',
                        on_click=on_create_first_node,
                        color='primary',
                    ).props('unelevated no-caps').classes('px-5 py-2 font-semibold').mark(
                        'empty-create-first-btn'
                    )
        else:
            coords = project.computeAutoLayout(mode)
            max_x = max((pt.x for pt in coords.values()), default=0.0)
            max_y = max((pt.y for pt in coords.values()), default=0.0)
            stage_width = int(max(960, max_x + CARD_WIDTH + 120))
            stage_height = int(max(620, max_y + CARD_HEIGHT + 120))

            filter_active = bool((search_query or '').strip())
            matched_ids = project.searchNodes(search_query) if filter_active else set()
            scale = max(0.5, min(1.5, zoom_percent / 100.0))

            # Wrapper sized to scaled dimensions so scrollbars track zoomed content accurately.
            scaled_w = int(stage_width * scale)
            scaled_h = int(stage_height * scale)
            with ui.element('div').style(
                f'position:relative; width:{scaled_w}px; height:{scaled_h}px;'
            ):
                with ui.element('div').style(
                    f'position:absolute; left:0; top:0; width:{stage_width}px; height:{stage_height}px; '
                    f'transform:scale({scale:.2f}); transform-origin:top left;'
                ).mark('dag-zoom-stage'):
                    svg_markup = build_svg_edges(project, coords, mode, stage_width, stage_height)
                    ui.html(svg_markup, sanitize=False)

                    for node in project.nodes:
                        pt = coords.get(node.id, Point(48.0, 48.0))
                        render_node_card(
                            node,
                            pt,
                            is_selected=(node.id == selected_node_id),
                            filter_active=filter_active,
                            is_matched=(node.id in matched_ids),
                            on_select=on_select_node,
                        )

    # Floating bottom-left orientation & zoom controls
    with ui.page_sticky(position='bottom-left', x_offset=20, y_offset=20).classes('z-20'):
        with ui.card().classes(
            'px-2.5 py-1.5 rounded-xl shadow-md border border-slate-200 bg-white/95 backdrop-blur'
        ):
            with ui.row().classes('items-center gap-1.5 no-wrap'):
                orient_label = 'Left → Right' if mode == ORIENTATION_LR else 'Top → Bottom'
                orient_icon = 'east' if mode == ORIENTATION_LR else 'south'
                ui.button(
                    orient_label,
                    icon=orient_icon,
                    on_click=on_toggle_orientation,
                ).props('flat dense no-caps color=slate-800').classes(
                    'text-xs font-semibold px-2'
                ).mark('layout-toggle-btn')

                ui.separator().props('vertical')

                zoom_out_btn = ui.button(
                    '-',
                    on_click=lambda: on_zoom_change(max(50, zoom_percent - 10)),
                ).props('flat dense').classes('text-sm font-bold min-w-[28px]').mark('zoom-out-btn')
                if zoom_percent <= 50:
                    zoom_out_btn.disable()

                ui.button(
                    f'{zoom_percent}%',
                    on_click=lambda: on_zoom_change(100),
                ).props('flat dense no-caps').classes(
                    'text-xs font-mono font-semibold min-w-[48px]'
                ).mark('zoom-reset-btn')

                zoom_in_btn = ui.button(
                    '+',
                    on_click=lambda: on_zoom_change(min(150, zoom_percent + 10)),
                ).props('flat dense').classes('text-sm font-bold min-w-[28px]').mark('zoom-in-btn')
                if zoom_percent >= 150:
                    zoom_in_btn.disable()
