"""Domain unit tests mapped directly to TC-01 through TC-19 in design/07_test_plan.md."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.domain import (
    CARD_HEIGHT,
    CARD_WIDTH,
    KeyValueEntry,
    LinkResult,
    NodeState,
    ORIENTATION_LR,
    ORIENTATION_TB,
    PRESET_AI_TEMPLATE,
    PRESET_BLANK,
    WorkspaceStore,
    sanitize_filename,
)


def _boxes_overlap(x1: float, y1: float, x2: float, y2: float) -> bool:
    return not (
        x1 + CARD_WIDTH <= x2
        or x2 + CARD_WIDTH <= x1
        or y1 + CARD_HEIGHT <= y2
        or y2 + CARD_HEIGHT <= y1
    )


def test_tc01_multi_project_and_ai_starter_template(tmp_path: Path) -> None:
    """TC-01: Creating a project with AI Model Template initializes Baseline Model v1 with 3 params."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.createProject('Transformer Study', 'NLP', PRESET_AI_TEMPLATE)
    store.saveAllToJSON()

    assert store.activeProjectId == proj.id
    assert store.projects[0].id == proj.id
    assert len(proj.nodes) == 1

    root = proj.nodes[0]
    assert root.id == 'exp-1'
    assert root.title == 'Baseline Model v1'
    assert root.state == NodeState.IN_PROGRESS
    assert [(p.key, p.value) for p in root.parameters] == [
        ('alpha', '0.1'),
        ('learning_rate', '0.001'),
        ('batch_size', '32'),
    ]


def test_tc02_blank_canvas_empty_state(tmp_path: Path) -> None:
    """TC-02: First launch and Blank Canvas preset both start with 0 nodes."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    assert len(store.activeProject.nodes) == 0

    blank = store.createProject('Fresh Study', 'Vision', PRESET_BLANK)
    assert len(blank.nodes) == 0
    assert blank.computeAutoLayout(ORIENTATION_LR) == {}


def test_tc03_branching_and_parameter_inheritance(tmp_path: Path) -> None:
    """TC-03: Branching creates a directed edge and deep-clones all parent parameters."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.createProject('CNN Ablation', 'Vision', PRESET_AI_TEMPLATE)
    parent = proj.nodes[0]
    parent.results.append(KeyValueEntry('accuracy', '0.88'))
    parent.mdNote = 'Parent baseline note'

    child = proj.branchNode(parent.id)
    assert child.id == 'exp-2'
    assert child.title == 'Baseline Model v1 (branch)'
    assert child.state == NodeState.IN_PROGRESS
    assert [(p.key, p.value) for p in child.parameters] == [
        ('alpha', '0.1'),
        ('learning_rate', '0.001'),
        ('batch_size', '32'),
    ]
    assert child.results == []
    assert child.mdNote == ''
    assert len(proj.edges) == 1
    assert proj.edges[0].sourceId == parent.id
    assert proj.edges[0].targetId == child.id

    # Mutating child parameters must not mutate parent parameters.
    child.parameters[0].value = '0.5'
    assert parent.parameters[0].value == '0.1'


def test_tc04_dynamic_parameter_editing(tmp_path: Path) -> None:
    """TC-04: Adding/updating dynamic parameters and results on an IN_PROGRESS node persists."""
    json_path = tmp_path / 'workspace.json'
    store = WorkspaceStore(json_path)
    proj = store.activeProject
    node = proj.addRootNode()

    updated_params = [*node.cloneParameters(), KeyValueEntry('dropout', '0.25')]
    updated_results = [KeyValueEntry('accuracy', '0.93')]
    ok = node.updateData('LSTM + Dropout', updated_params, updated_results, 'Added dropout layer')
    assert ok is True
    store.saveAllToJSON()

    reloaded = WorkspaceStore(json_path)
    loaded_node = reloaded.activeProject.getNode(node.id)
    assert loaded_node is not None
    assert ('dropout', '0.25') in [(p.key, p.value) for p in loaded_node.parameters]
    assert ('accuracy', '0.93') in [(r.key, r.value) for r in loaded_node.results]


def test_tc05_dag_cycle_prevention(tmp_path: Path) -> None:
    """TC-05: Direct back-edges, ancestor loops, and self-loops return LinkResult.CYCLE."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.activeProject
    n1 = proj.addRootNode()
    n2 = proj.branchNode(n1.id)
    n3 = proj.branchNode(n2.id)

    assert proj.connectEdge(n2.id, n1.id) == LinkResult.CYCLE
    assert proj.connectEdge(n3.id, n1.id) == LinkResult.CYCLE
    assert proj.connectEdge(n1.id, n1.id) == LinkResult.CYCLE
    assert len(proj.edges) == 2


def test_tc06_state_locking_completed(tmp_path: Path) -> None:
    """TC-06: Completed nodes block edits, unlink, and delete, while allowing branch, link, and .md."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.createProject('Lock Test', 'RL', PRESET_AI_TEMPLATE)
    n1 = proj.nodes[0]
    n2 = proj.branchNode(n1.id)
    n3 = proj.addRootNode()

    n1.toggleState()
    assert n1.isLocked() is True
    assert proj.lockedNodeCount() == 1

    # Editing, unlinking outgoing edges, and deleting are blocked.
    assert n1.updateData('Hacked Title', [], [], 'Hacked') is False
    assert n1.title == 'Baseline Model v1'
    edge_id = proj.outgoingEdges(n1.id)[0].id
    assert proj.removeEdge(edge_id) is False
    assert proj.deleteNode(n1.id) is False

    # Branching, linking new outgoing edges, and exporting Markdown remain active.
    branched = proj.branchNode(n1.id)
    assert branched.id == 'exp-4'
    assert proj.connectEdge(n1.id, n3.id) == LinkResult.OK
    md_text = n1.toMarkdownDocument(proj.name)
    assert '# Baseline Model v1' in md_text
    assert 'Completed (Locked)' in md_text


def test_tc07_search_and_metric_filtering(tmp_path: Path) -> None:
    """TC-07: Supports numeric comparisons (>, <, >=, <=, =, !=) and plain-text search."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.activeProject
    n1 = proj.addRootNode()
    n1.updateData(
        'LSTM Baseline',
        [KeyValueEntry('learning_rate', '0.01')],
        [KeyValueEntry('accuracy', '0.85'), KeyValueEntry('loss', '0.28')],
        'First trial',
    )
    n2 = proj.branchNode(n1.id)
    n2.updateData(
        'Transformer Tuned',
        [KeyValueEntry('learning_rate', '0.001')],
        [KeyValueEntry('accuracy', '0.94'), KeyValueEntry('loss', '0.11')],
        'Attention heads=8',
    )
    n3 = proj.addRootNode()
    n3.updateData(
        'Corrupt Metric Run',
        [KeyValueEntry('learning_rate', 'auto')],
        [KeyValueEntry('accuracy', 'N/A')],
        'Failed convergence',
    )

    assert proj.searchNodes('accuracy > 0.9') == {n2.id}
    assert proj.searchNodes('loss < 0.2') == {n2.id}
    assert proj.searchNodes('accuracy >= 0.85') == {n1.id, n2.id}
    assert proj.searchNodes('learning_rate <= 0.001') == {n2.id}
    assert proj.searchNodes('accuracy = 0.85') == {n1.id}
    assert proj.searchNodes('accuracy != 0.85') == {n2.id}
    assert proj.searchNodes('transformer') == {n2.id}
    assert proj.searchNodes('attention') == {n2.id}
    assert proj.searchNodes('') == {n1.id, n2.id, n3.id}


def test_tc08_layout_orientation_no_overlap(tmp_path: Path) -> None:
    """TC-08: Both Left->Right and Top->Bottom layouts position all cards without overlapping."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.activeProject
    r1 = proj.addRootNode()
    c1 = proj.branchNode(r1.id)
    c2 = proj.branchNode(r1.id)
    m = proj.branchNode(c1.id)
    assert proj.connectEdge(c2.id, m.id) == LinkResult.OK

    lr = proj.computeAutoLayout(ORIENTATION_LR)
    tb = proj.computeAutoLayout(ORIENTATION_TB)
    assert set(lr.keys()) == {r1.id, c1.id, c2.id, m.id}
    assert set(tb.keys()) == {r1.id, c1.id, c2.id, m.id}

    # Verify topological ordering along primary axis.
    assert lr[r1.id].x < lr[c1.id].x < lr[m.id].x
    assert tb[r1.id].y < tb[c1.id].y < tb[m.id].y

    # Verify zero bounding-box overlap for every pair of cards in both orientations.
    for coords in (lr, tb):
        pts = list(coords.values())
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                assert not _boxes_overlap(pts[i].x, pts[i].y, pts[j].x, pts[j].y)


def test_tc09_markdown_export_and_project_json_export(tmp_path: Path) -> None:
    """TC-09: Node .md export preserves LaTeX formulas and project .json export serializes DAG."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.createProject('Regression Experiments', 'Forecasting', PRESET_AI_TEMPLATE)
    node = proj.nodes[0]
    formula = r'$$\text{MSE} = \frac{1}{n} \sum_{i=1}^{n} (y_i - \hat{y}_i)^2$$'
    node.updateData(
        node.title,
        node.cloneParameters(),
        [KeyValueEntry('mse', '0.012')],
        formula,
    )

    md_doc = node.toMarkdownDocument(proj.name)
    assert formula in md_doc
    assert 'Regression Experiments' in md_doc
    assert '`mse`' in md_doc or '0.012' in md_doc

    exported_json = store.exportProjectJSON(proj.id)
    parsed = json.loads(exported_json)
    assert parsed['name'] == 'Regression Experiments'
    assert len(parsed['nodes']) == 1
    assert parsed['nodes'][0]['mdNote'] == formula
    assert sanitize_filename('Model: v1/alpha*2?') == 'Model_v1_alpha_2'


def test_tc10_block_deleting_last_project(tmp_path: Path) -> None:
    """TC-10: Deleting the only remaining project returns False and preserves it."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    assert len(store.projects) == 1
    only_id = store.projects[0].id
    assert store.deleteProject(only_id) is False
    assert len(store.projects) == 1

    second = store.createProject('Second', 'Audio', PRESET_BLANK)
    assert store.deleteProject(second.id) is True
    assert len(store.projects) == 1
    assert store.activeProjectId == only_id


def test_tc11_valid_and_invalid_json_import(tmp_path: Path) -> None:
    """TC-11: Valid JSON imports with a new ID; corrupted, missing-node, and cyclic JSON raise ValueError."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    source = store.createProject('Exported Study', 'CV', PRESET_AI_TEMPLATE)
    c = source.branchNode(source.nodes[0].id)
    assert c.id == 'exp-2'
    raw_json = store.exportProjectJSON(source.id)

    imported = store.importProjectJSON(raw_json)
    assert imported.id != source.id
    assert store.activeProjectId == imported.id
    assert store.projects[0].id == imported.id
    assert len(imported.nodes) == 2
    assert len(imported.edges) == 1

    # 1. Corrupted JSON text
    with pytest.raises(ValueError, match='Invalid JSON file format.'):
        store.importProjectJSON('{corrupted json')

    # 2. Missing nodes/edges arrays
    with pytest.raises(ValueError, match='Invalid JSON file format.'):
        store.importProjectJSON('{"name": "Bad"}')

    # 3. Edge pointing to missing node
    dangling = {
        'name': 'Dangling',
        'topic': 'Test',
        'nodes': [{'id': 'exp-1', 'title': 'A', 'parameters': [], 'results': [], 'mdNote': ''}],
        'edges': [{'id': 'e1', 'sourceId': 'exp-1', 'targetId': 'exp-999'}],
    }
    with pytest.raises(ValueError, match='Invalid JSON file format.'):
        store.importProjectJSON(json.dumps(dangling))

    # 4. Graph containing a cycle
    cyclic = {
        'name': 'Cyclic',
        'topic': 'Test',
        'nodes': [
            {'id': 'exp-1', 'title': 'A', 'parameters': [], 'results': [], 'mdNote': ''},
            {'id': 'exp-2', 'title': 'B', 'parameters': [], 'results': [], 'mdNote': ''},
        ],
        'edges': [
            {'id': 'e1', 'sourceId': 'exp-1', 'targetId': 'exp-2'},
            {'id': 'e2', 'sourceId': 'exp-2', 'targetId': 'exp-1'},
        ],
    }
    with pytest.raises(ValueError, match='Invalid JSON file format.'):
        store.importProjectJSON(json.dumps(cyclic))


def test_tc12_empty_project_name_or_topic(tmp_path: Path) -> None:
    """TC-12: Blank project name or topic raises ValueError."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    with pytest.raises(ValueError):
        store.createProject('', 'NLP', PRESET_BLANK)
    with pytest.raises(ValueError):
        store.createProject('   ', 'NLP', PRESET_BLANK)
    with pytest.raises(ValueError):
        store.createProject('Valid Name', '   ', PRESET_BLANK)


def test_tc13_multi_parent_merge(tmp_path: Path) -> None:
    """TC-13: Linking a second parent into an existing child creates a valid multi-parent DAG node."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.activeProject
    n1 = proj.addRootNode()
    n2 = proj.addRootNode()
    n3 = proj.branchNode(n1.id)

    assert proj.connectEdge(n2.id, n3.id) == LinkResult.OK
    incoming_sources = {e.sourceId for e in proj.incomingEdges(n3.id)}
    assert incoming_sources == {n1.id, n2.id}
    assert proj.hasCycle() is False


def test_tc14_duplicate_edge_and_empty_target(tmp_path: Path) -> None:
    """TC-14: Empty target returns NO_TARGET and existing directed edge returns DUPLICATE."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.activeProject
    n1 = proj.addRootNode()
    n2 = proj.branchNode(n1.id)

    assert proj.connectEdge(n1.id, '') == LinkResult.NO_TARGET
    assert proj.connectEdge(n1.id, None) == LinkResult.NO_TARGET
    assert proj.connectEdge(n1.id, n2.id) == LinkResult.DUPLICATE


def test_tc15_unlink_edge_and_delete_node_with_locked_neighbor(tmp_path: Path) -> None:
    """TC-15: Unlink removes an edge; deleting an unlocked node removes edges to locked neighbors."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.activeProject
    n1 = proj.addRootNode()
    n2 = proj.branchNode(n1.id)
    n3 = proj.branchNode(n2.id)

    # Unlink n2 -> n3 while n2 is unlocked.
    e_23 = proj.outgoingEdges(n2.id)[0]
    assert proj.removeEdge(e_23.id) is True
    assert proj.outgoingEdges(n2.id) == []

    # Lock n1 (parent of n2), then delete unlocked n2 -> edge n1 -> n2 must also be removed.
    n1.toggleState()
    assert n1.isLocked() is True
    assert proj.deleteNode(n2.id) is True
    assert proj.getNode(n2.id) is None
    assert proj.edges == []


def test_tc16_unlocking_completed_node(tmp_path: Path) -> None:
    """TC-16: Toggling Completed back to In Progress restores editability and deletion."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.activeProject
    node = proj.addRootNode()
    node.toggleState()
    assert node.isLocked() is True

    node.toggleState()
    assert node.isLocked() is False
    assert node.state == NodeState.IN_PROGRESS
    assert node.updateData('Revised Title', [KeyValueEntry('lr', '0.005')], [], 'Unlocked!') is True
    assert proj.deleteNode(node.id) is True


def test_tc17_persistence_across_restart(tmp_path: Path) -> None:
    """TC-17: Full workspace state reloads cleanly in a fresh WorkspaceStore instance."""
    json_path = tmp_path / 'workspace.json'
    store1 = WorkspaceStore(json_path)
    proj = store1.createProject('Persistent Study', 'Time-Series', PRESET_AI_TEMPLATE)
    n1 = proj.nodes[0]
    n2 = proj.branchNode(n1.id)
    n2.updateData(
        'LSTM 128 Units',
        [*n2.cloneParameters(), KeyValueEntry('units', '128')],
        [KeyValueEntry('rmse', '0.042')],
        '$$L = \\sum e_t^2$$',
    )
    n1.toggleState()
    store1.saveAllToJSON()

    store2 = WorkspaceStore(json_path)
    assert store2.activeProjectId == proj.id
    loaded_proj = store2.activeProject
    assert loaded_proj.name == 'Persistent Study'
    assert loaded_proj.lockedNodeCount() == 1
    assert len(loaded_proj.nodes) == 2
    assert len(loaded_proj.edges) == 1
    loaded_n2 = loaded_proj.getNode('exp-2')
    assert loaded_n2 is not None
    assert loaded_n2.title == 'LSTM 128 Units'
    assert ('rmse', '0.042') in [(r.key, r.value) for r in loaded_n2.results]
    assert loaded_n2.mdNote == '$$L = \\sum e_t^2$$'


def test_tc19_non_reused_node_ids(tmp_path: Path) -> None:
    """TC-19: Deleting exp-2 and creating a new node assigns exp-3 rather than reusing exp-2."""
    store = WorkspaceStore(tmp_path / 'workspace.json')
    proj = store.activeProject
    n1 = proj.addRootNode()
    n2 = proj.addRootNode()
    assert n1.id == 'exp-1'
    assert n2.id == 'exp-2'

    assert proj.deleteNode(n2.id) is True
    n3 = proj.addRootNode()
    assert n3.id == 'exp-3'
