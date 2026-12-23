"""End-to-end NiceGUI UI tests covering TC-01 through TC-19 from design/07_test_plan.md."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from nicegui import ui
from nicegui.elements.upload_files import SmallFileUpload
from nicegui.testing.user_simulation import user_simulation

from src.domain import WorkspaceStore
from src.ui import build_notebook_page, render_markdown_with_math


def _make_root(workspace_path: Path):
    def root() -> None:
        build_notebook_page(WorkspaceStore(workspace_path))

    return root


def test_ui_tc01_and_tc02_projects_and_empty_state(tmp_path: Path) -> None:
    """TC-01 & TC-02: Blank Canvas empty state and AI Model Template project creation."""
    async def scenario() -> None:
        ws_file = tmp_path / 'workspace.json'
        async with user_simulation(_make_root(ws_file)) as user:
            await user.open('/')
            # TC-02: First launch shows Blank DAG Canvas with Create First Experiment Node button.
            await user.should_see('Blank DAG Canvas')
            await user.should_see(marker='empty-create-first-btn')

            # TC-01: Create a new project with AI Model Template.
            user.find(marker='new-project-btn').click()
            user.find(marker='new-project-name-input').type('Vision Transformer')
            user.find(marker='new-project-topic-input').type('Image Classification')
            user.find('AI Model Template').click()
            user.find(marker='create-project-submit-btn').click()

            await user.should_see('Vision Transformer')
            await user.should_see('Baseline Model v1')
            await user.should_see('alpha=0.1')
            await user.should_see('learning_rate=0.001')
            await user.should_see('batch_size=32')

            # Create a Blank Canvas project via dialog and verify empty state card returns.
            user.find(marker='new-project-btn').click()
            user.find(marker='new-project-name-input').type('Blank Study')
            user.find(marker='new-project-topic-input').type('Ablation')
            user.find('Blank Canvas').click()
            user.find(marker='create-project-submit-btn').click()
            await user.should_see('Blank DAG Canvas')

    asyncio.run(scenario())


def test_ui_tc03_and_tc04_branching_and_dynamic_parameters(tmp_path: Path) -> None:
    """TC-03 & TC-04: Branching inherits all 3 parameters; dynamic parameter editing updates card."""
    async def scenario() -> None:
        ws_file = tmp_path / 'workspace.json'
        async with user_simulation(_make_root(ws_file)) as user:
            await user.open('/')
            user.find(marker='new-project-btn').click()
            user.find(marker='new-project-name-input').type('Branching Lab')
            user.find(marker='new-project-topic-input').type('NLP')
            user.find('AI Model Template').click()
            user.find(marker='create-project-submit-btn').click()

            # Wait for async refreshable rebuild, then click + Branch Child (TC-03).
            await user.should_see(marker='branch-child-btn')
            user.find(marker='branch-child-btn').click()
            await user.should_see('Baseline Model v1 (branch)')
            await user.should_see(marker='node-card-exp-2')

            store = WorkspaceStore(ws_file)
            exp2 = store.activeProject.getNode('exp-2')
            assert exp2 is not None
            assert [(p.key, p.value) for p in exp2.parameters] == [
                ('alpha', '0.1'),
                ('learning_rate', '0.001'),
                ('batch_size', '32'),
            ]

            # TC-04: Remove 1 inherited row so our newly added dropout=0.25 shows directly on card chip too.
            await user.should_see(marker='param-remove-2')
            user.find(marker='param-remove-2').click()
            await user.should_not_see(marker='param-key-2')

            user.find(marker='add-param-btn').click()
            await user.should_see(marker='param-key-2')
            user.find(marker='param-key-2').type('dropout')
            user.find(marker='param-val-2').type('0.25')
            await user.should_see('dropout=0.25')

            reloaded = WorkspaceStore(ws_file)
            exp2_after = reloaded.activeProject.getNode('exp-2')
            assert exp2_after is not None
            assert ('dropout', '0.25') in [(p.key, p.value) for p in exp2_after.parameters]

    asyncio.run(scenario())


def test_ui_tc05_tc13_tc14_edges_cycles_duplicates_and_merge(tmp_path: Path) -> None:
    """TC-05, TC-13, TC-14: Empty target, duplicate edge, cycle prevention, and multi-parent merge."""
    async def scenario() -> None:
        ws_file = tmp_path / 'workspace.json'
        async with user_simulation(_make_root(ws_file)) as user:
            await user.open('/')
            # Create exp-1 and branch exp-2 (edge exp-1 -> exp-2).
            user.find(marker='empty-create-first-btn').click()
            await user.should_see(marker='branch-child-btn')
            user.find(marker='branch-child-btn').click()
            await user.should_see(marker='node-card-exp-2')

            # Also create independent root exp-3.
            user.find(marker='add-root-btn').click()
            await user.should_see(marker='node-card-exp-3')

            # Select exp-2 and attempt to link without choosing target (TC-14).
            user.find(marker='node-card-exp-2').click()
            await user.should_see(marker='inspector-node-id-exp-2')
            user.find(marker='link-edge-btn').click()
            await user.should_see('Select a target node first.')

            # TC-05: From exp-2, select exp-1 and click Link -> must reject cycle!
            user.find(marker='edge-target-select').click()
            user.find('exp-1 — Experiment 1').click()
            user.find(marker='link-edge-btn').click()
            await user.should_see('Cycle detected! DAG cannot contain loops.')

            # TC-14: From exp-1, try linking to exp-2 again -> duplicate edge error.
            user.find(marker='node-card-exp-1').click()
            await user.should_see(marker='outgoing-edge-chip-edge-exp-1->exp-2')
            user.find(marker='edge-target-select').click()
            user.find('exp-2 — Experiment 1 (branch)').click()
            user.find(marker='link-edge-btn').click()
            await user.should_see('Edge already exists between these nodes.')

            # TC-13: Select independent root exp-3 and link to exp-2 -> valid multi-parent merge!
            user.find(marker='node-card-exp-3').click()
            await user.should_not_see(marker='outgoing-edge-chip-edge-exp-1->exp-2')
            user.find(marker='edge-target-select').click()
            user.find('exp-2 — Experiment 1 (branch)').click()
            user.find(marker='link-edge-btn').click()
            await user.should_see(marker='outgoing-edge-chip-edge-exp-3->exp-2')

            reloaded = WorkspaceStore(ws_file)
            incoming = {e.sourceId for e in reloaded.activeProject.incomingEdges('exp-2')}
            assert incoming == {'exp-1', 'exp-3'}

    asyncio.run(scenario())


def test_ui_tc06_and_tc16_locking_and_unlocking(tmp_path: Path) -> None:
    """TC-06 & TC-16: Completed state disables edit/unlink/delete, keeps branch/link/.md; unlock restores."""
    async def scenario() -> None:
        ws_file = tmp_path / 'workspace.json'
        async with user_simulation(_make_root(ws_file)) as user:
            await user.open('/')
            user.find(marker='empty-create-first-btn').click()
            await user.should_see(marker='branch-child-btn')
            user.find(marker='branch-child-btn').click()
            await user.should_see(marker='node-card-exp-2')
            user.find(marker='add-root-btn').click()  # exp-3
            await user.should_see(marker='node-card-exp-3')

            # Select exp-1 (has outgoing edge to exp-2) and toggle to Completed.
            user.find(marker='node-card-exp-1').click()
            await user.should_see(marker='unlink-edge-btn-edge-exp-1->exp-2')
            user.find(marker='inspector-state-toggle-btn').click()

            await user.should_see(marker='locked-warning-banner')
            await user.should_see('Node is locked. Switch to In Progress to edit or delete.')

            title_input = next(iter(user.find(kind=ui.input, marker='inspector-title-input').elements))
            delete_btn = next(iter(user.find(kind=ui.button, marker='delete-node-btn').elements))
            add_param_btn = next(iter(user.find(kind=ui.button, marker='add-param-btn').elements))
            unlink_btn = next(
                iter(user.find(kind=ui.button, marker='unlink-edge-btn-edge-exp-1->exp-2').elements)
            )
            branch_btn = next(iter(user.find(kind=ui.button, marker='branch-child-btn').elements))
            link_btn = next(iter(user.find(kind=ui.button, marker='link-edge-btn').elements))
            md_btn = next(iter(user.find(kind=ui.button, marker='download-md-btn').elements))

            assert not title_input.enabled
            assert not delete_btn.enabled
            assert not add_param_btn.enabled
            assert not unlink_btn.enabled
            assert branch_btn.enabled
            assert link_btn.enabled
            assert md_btn.enabled

            # Verify Link still works on locked node (exp-1 -> exp-3).
            user.find(marker='edge-target-select').click()
            user.find('exp-3 — Experiment 3').click()
            user.find(marker='link-edge-btn').click()
            await user.should_see(marker='outgoing-edge-chip-edge-exp-1->exp-3')
            assert len(WorkspaceStore(ws_file).activeProject.outgoingEdges('exp-1')) == 2

            # Verify + Branch Child also works while locked (creates exp-4).
            user.find(marker='branch-child-btn').click()
            await user.should_see(marker='node-card-exp-4')

            # Re-select locked exp-1 and verify .md download works while locked.
            user.find(marker='node-card-exp-1').click()
            await user.should_see(marker='locked-warning-banner')
            user.find(marker='download-md-btn').click()
            dl = await user.download.next()
            assert 'Experiment 1' in dl.text

            # TC-16: Unlock back to In Progress -> banner disappears and controls re-enable.
            user.find(marker='inspector-state-toggle-btn').click()
            await user.should_not_see(marker='locked-warning-banner')
            title_input_unlocked = next(
                iter(user.find(kind=ui.input, marker='inspector-title-input').elements)
            )
            delete_btn_unlocked = next(
                iter(user.find(kind=ui.button, marker='delete-node-btn').elements)
            )
            assert title_input_unlocked.enabled
            assert delete_btn_unlocked.enabled

    asyncio.run(scenario())


def test_ui_tc07_and_tc08_search_filter_layout_and_zoom(tmp_path: Path) -> None:
    """TC-07 & TC-08: Metric filter highlights matches & dims others; layout & zoom controls update."""
    async def scenario() -> None:
        ws_file = tmp_path / 'workspace.json'
        async with user_simulation(_make_root(ws_file)) as user:
            await user.open('/')
            # Create exp-1 (accuracy=0.82) and exp-2 (accuracy=0.95).
            user.find(marker='empty-create-first-btn').click()
            await user.should_see(marker='add-result-btn')
            user.find(marker='add-result-btn').click()
            await user.should_see(marker='result-key-0')
            user.find(marker='result-key-0').type('accuracy')
            user.find(marker='result-val-0').type('0.82')
            await user.should_see('accuracy: 0.82')

            user.find(marker='branch-child-btn').click()
            await user.should_see(marker='node-card-exp-2')
            await user.should_see(marker='add-result-btn')
            user.find(marker='add-result-btn').click()
            await user.should_see(marker='result-key-0')
            user.find(marker='result-key-0').type('accuracy')
            user.find(marker='result-val-0').type('0.95')
            await user.should_see('accuracy: 0.95')

            # TC-07: Filter accuracy > 0.9
            user.find(marker='search-input').type('accuracy > 0.9')
            await user.should_see('1 / 2 matches')
            await user.should_see(marker='node-match-exp-2')
            await user.should_see(marker='node-dim-exp-1')

            # Clear search -> badge disappears and all nodes restore.
            user.find(marker='search-clear-btn').click()
            await user.should_not_see(marker='search-match-badge')
            await user.should_not_see(marker='node-dim-exp-1')

            # TC-08: Toggle Left -> Right to Top -> Bottom and adjust zoom + / -.
            await user.should_see('Left → Right')
            user.find(marker='layout-toggle-btn').click()
            await user.should_see('Top → Bottom')

            user.find(marker='zoom-in-btn').click()
            await user.should_see('110%')
            user.find(marker='zoom-out-btn').click()
            await user.should_see('100%')
            user.find(marker='zoom-out-btn').click()
            await user.should_see('90%')
            user.find(marker='zoom-reset-btn').click()
            await user.should_see('100%')

    asyncio.run(scenario())


def test_ui_tc09_and_tc18_markdown_latex_preview_and_exports(tmp_path: Path) -> None:
    """TC-09 & TC-18: MSE LaTeX formula preview, malformed LaTeX safety, .md download, and Export JSON."""
    formula = r'$$\text{MSE} = \frac{1}{n} \sum_{i=1}^{n} (y_i - \hat{y}_i)^2$$'
    malformed = r'$\frac{1}{$'

    # Verify renderer directly for both clean and malformed LaTeX.
    html_clean = render_markdown_with_math(formula)
    assert 'dag-math-block' in html_clean
    assert r'\text{MSE}' in html_clean

    html_malformed = render_markdown_with_math(malformed)
    assert 'dag-math-inline' in html_malformed

    async def scenario() -> None:
        ws_file = tmp_path / 'workspace.json'
        async with user_simulation(_make_root(ws_file)) as user:
            await user.open('/')
            user.find(marker='empty-create-first-btn').click()
            await user.should_see(marker='inspector-notes-input')
            user.find(marker='inspector-notes-input').type(formula)

            # Switch to Preview tab (TC-09).
            user.find(marker='notes-preview-tab').click()
            await user.should_see(marker='notes-preview-html')

            # Download .md and Export JSON (TC-09).
            user.find(marker='download-md-btn').click()
            md_dl = await user.download.next()
            assert formula in md_dl.text

            user.find(marker='export-json-btn').click()
            json_dl = await user.download.next()
            exported_data = json.loads(json_dl.text)
            assert exported_data['nodes'][0]['mdNote'] == formula

            # TC-18: Enter malformed LaTeX and switch back to Preview without crashing.
            user.find(marker='notes-write-tab').click()
            await user.should_see(marker='inspector-notes-input')
            user.find(marker='inspector-notes-input').clear().type(malformed)
            user.find(marker='notes-preview-tab').click()
            await user.should_see(marker='notes-preview-html')

    asyncio.run(scenario())


def test_ui_tc10_tc11_tc12_project_guards_and_json_import(tmp_path: Path) -> None:
    """TC-10, TC-11, TC-12: Block deleting last project, validate form fields, and import JSON."""
    async def scenario() -> None:
        ws_file = tmp_path / 'workspace.json'
        async with user_simulation(_make_root(ws_file)) as user:
            await user.open('/')
            store_initial = WorkspaceStore(ws_file)
            only_proj_id = store_initial.projects[0].id

            # TC-10: Attempt to delete the last remaining project.
            user.find(marker=f'delete-project-btn-{only_proj_id}').click()
            await user.should_see('Cannot delete the last remaining project.')

            # TC-12: Leave Project Name or Research Topic blank -> submission blocked.
            user.find(marker='new-project-btn').click()
            user.find(marker='create-project-submit-btn').click()
            await user.should_see('Project Name and Research Topic are required.')
            assert len(WorkspaceStore(ws_file).projects) == 1

            # TC-11: Test valid and invalid JSON imports via Import JSON dialog uploader.
            valid_payload = json.dumps({
                'id': only_proj_id,
                'name': 'Imported LSTM',
                'topic': 'Forecasting',
                'nextNodeNum': 2,
                'nodes': [
                    {
                        'id': 'exp-1',
                        'title': 'LSTM Run 1',
                        'state': 'IN_PROGRESS',
                        'parameters': [{'key': 'units', 'value': '64'}],
                        'results': [{'key': 'mae', 'value': '0.03'}],
                        'mdNote': 'Imported note',
                    }
                ],
                'edges': [],
            }).encode('utf-8')

            user.find(marker='import-json-btn').click()
            uploader = next(iter(user.find(kind=ui.upload, marker='import-json-upload').elements))
            with user:
                await uploader.handle_uploads(
                    [SmallFileUpload('valid.json', 'application/json', valid_payload)]
                )
            await user.should_see('Imported LSTM')
            await user.should_see('LSTM Run 1')

            after_import = WorkspaceStore(ws_file)
            assert len(after_import.projects) == 2
            assert after_import.activeProject.id != only_proj_id

            # Invalid imports: corrupted JSON & cyclic JSON -> error toast "Invalid JSON file format."
            cyclic_payload = json.dumps({
                'name': 'Bad Cycle',
                'topic': 'Test',
                'nodes': [
                    {'id': 'exp-1', 'title': 'A', 'parameters': [], 'results': [], 'mdNote': ''},
                    {'id': 'exp-2', 'title': 'B', 'parameters': [], 'results': [], 'mdNote': ''},
                ],
                'edges': [
                    {'id': 'e1', 'sourceId': 'exp-1', 'targetId': 'exp-2'},
                    {'id': 'e2', 'sourceId': 'exp-2', 'targetId': 'exp-1'},
                ],
            }).encode('utf-8')

            user.find(marker='import-json-btn').click()
            uploader = next(iter(user.find(kind=ui.upload, marker='import-json-upload').elements))
            with user:
                await uploader.handle_uploads(
                    [SmallFileUpload('bad.json', 'application/json', b'{bad')]
                )
            await user.should_see('Invalid JSON file format.')

            with user:
                await uploader.handle_uploads(
                    [SmallFileUpload('cycle.json', 'application/json', cyclic_payload)]
                )
            assert len(WorkspaceStore(ws_file).projects) == 2

    asyncio.run(scenario())


def test_ui_tc15_tc17_tc19_unlink_delete_non_reused_ids_and_restart(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """TC-15, TC-17, TC-19: Unlink edge, delete node with locked neighbor, non-reused IDs, and restart."""
    ws_file = tmp_path / 'workspace.json'
    monkeypatch.setenv('DAG_WORKSPACE_PATH', str(ws_file))
    main_path = Path(__file__).resolve().parents[1] / 'main.py'

    async def first_session() -> None:
        async with user_simulation(main_file=main_path) as user:
            await user.open('/')
            # Create exp-1, branch exp-2, branch exp-3 (exp-1 -> exp-2 -> exp-3).
            user.find(marker='empty-create-first-btn').click()
            await user.should_see(marker='branch-child-btn')
            user.find(marker='branch-child-btn').click()
            await user.should_see(marker='node-card-exp-2')
            user.find(marker='branch-child-btn').click()
            await user.should_see(marker='node-card-exp-3')

            # TC-15 part 1: Select exp-2 and unlink outgoing edge exp-2 -> exp-3.
            user.find(marker='node-card-exp-2').click()
            await user.should_see(marker='unlink-edge-btn-edge-exp-2->exp-3')
            user.find(marker='unlink-edge-btn-edge-exp-2->exp-3').click()
            await user.should_not_see(marker='unlink-edge-btn-edge-exp-2->exp-3')
            assert WorkspaceStore(ws_file).activeProject.outgoingEdges('exp-2') == []

            # Lock exp-1, then delete unlocked exp-2 (connected to locked exp-1).
            user.find(marker='node-card-exp-1').click()
            await user.should_see(marker='outgoing-edge-chip-edge-exp-1->exp-2')
            user.find(marker='inspector-state-toggle-btn').click()
            await user.should_see(marker='locked-warning-banner')

            user.find(marker='node-card-exp-2').click()
            await user.should_not_see(marker='locked-warning-banner')
            user.find(marker='delete-node-btn').click()
            user.find(marker='confirm-delete-node-btn').click()

            await user.should_not_see(marker='node-card-exp-2')
            assert WorkspaceStore(ws_file).activeProject.edges == []

            # TC-19: Add a new root node -> must get exp-4 (since exp-1..3 were allocated), never exp-2!
            user.find(marker='add-root-btn').click()
            await user.should_see(marker='node-card-exp-4')

    async def second_session_after_restart() -> None:
        # TC-17: Simulate full application restart loading from the same workspace.json.
        async with user_simulation(main_file=main_path) as user:
            await user.open('/')
            await user.should_see(marker='node-card-exp-1')
            await user.should_see(marker='node-card-exp-3')
            await user.should_see(marker='node-card-exp-4')
            await user.should_not_see(marker='node-card-exp-2')
            await user.should_see('1 locked 🔒')

    asyncio.run(first_session())
    asyncio.run(second_session_after_restart())
