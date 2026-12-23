"""Project aggregate root: DAG management, cycle detection, auto-layout, and search."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import math
import re
from typing import Any

from .models import Edge, ExperimentNode, KeyValueEntry, LinkResult, NodeState, Point

# Shared layout geometry (in CSS pixels) so UI cards and SVG arrows never overlap.
CARD_WIDTH: int = 250
CARD_HEIGHT: int = 172
PADDING_X: int = 48
PADDING_Y: int = 48
LR_COL_STEP: int = 340
LR_ROW_STEP: int = 216
TB_COL_STEP: int = 296
TB_ROW_STEP: int = 246

ORIENTATION_LR = 'LR'
ORIENTATION_TB = 'TB'

_METRIC_QUERY_RE = re.compile(
    r'^\s*([A-Za-z0-9_.\-/]+)\s*(>=|<=|!=|==|>|<|=)\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*$'
)
_EXP_ID_NUM_RE = re.compile(r'^exp-(\d+)$')


def normalize_orientation(orientation: str) -> str:
    """Normalize UI or enum orientation strings to 'LR' or 'TB'."""
    norm = (orientation or '').strip().upper()
    if norm in {'TB', 'TOP_BOTTOM', 'TOP -> BOTTOM', 'TOP → BOTTOM'}:
        return ORIENTATION_TB
    return ORIENTATION_LR


def _compare_metric(actual: float, operator: str, target: float) -> bool:
    if operator == '>':
        return actual > target
    if operator == '<':
        return actual < target
    if operator == '>=':
        return actual >= target or math.isclose(actual, target, rel_tol=1e-9, abs_tol=1e-12)
    if operator == '<=':
        return actual <= target or math.isclose(actual, target, rel_tol=1e-9, abs_tol=1e-12)
    if operator in {'=', '=='}:
        return math.isclose(actual, target, rel_tol=1e-9, abs_tol=1e-12)
    if operator == '!=':
        return not math.isclose(actual, target, rel_tol=1e-9, abs_tol=1e-12)
    return False


@dataclass
class Project:
    """Isolated DAG experiment notebook (1 Project = 1 DAG Notebook)."""

    id: str
    name: str
    topic: str
    nextNodeNum: int = 1
    nodes: list[ExperimentNode] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)

    def getNode(self, nodeId: str) -> ExperimentNode | None:
        """Find a node by ID, or return None if absent."""
        for node in self.nodes:
            if node.id == nodeId:
                return node
        return None

    def outgoingEdges(self, nodeId: str) -> list[Edge]:
        """Return all directed edges originating from nodeId."""
        return [edge for edge in self.edges if edge.sourceId == nodeId]

    def incomingEdges(self, nodeId: str) -> list[Edge]:
        """Return all directed edges pointing into nodeId."""
        return [edge for edge in self.edges if edge.targetId == nodeId]

    def _allocate_node_number(self) -> int:
        """Allocate a monotonically increasing node number that never collides."""
        existing_ids = {node.id for node in self.nodes}
        while f'exp-{self.nextNodeNum}' in existing_ids:
            self.nextNodeNum += 1
        num = self.nextNodeNum
        self.nextNodeNum += 1
        return num

    def addRootNode(self) -> ExperimentNode:
        """Create an independent root node pre-filled with alpha=0.1."""
        num = self._allocate_node_number()
        node = ExperimentNode(
            id=f'exp-{num}',
            title=f'Experiment {num}',
            state=NodeState.IN_PROGRESS,
            parameters=[KeyValueEntry(key='alpha', value='0.1')],
            results=[],
            mdNote='',
        )
        self.nodes.append(node)
        return node

    def addTemplateRootNode(self) -> ExperimentNode:
        """Initialize the AI Model Template starter root node."""
        num = self._allocate_node_number()
        node = ExperimentNode(
            id=f'exp-{num}',
            title='Baseline Model v1',
            state=NodeState.IN_PROGRESS,
            parameters=[
                KeyValueEntry(key='alpha', value='0.1'),
                KeyValueEntry(key='learning_rate', value='0.001'),
                KeyValueEntry(key='batch_size', value='32'),
            ],
            results=[],
            mdNote='',
        )
        self.nodes.append(node)
        return node

    def branchNode(self, parentId: str) -> ExperimentNode:
        """Branch a new child node inheriting all parent parameters (allowed on locked parents)."""
        parent = self.getNode(parentId)
        if parent is None:
            raise ValueError(f'Parent node not found: {parentId}')

        num = self._allocate_node_number()
        parent_title = parent.title.strip() or parent.id
        child = ExperimentNode(
            id=f'exp-{num}',
            title=f'{parent_title} (branch)',
            state=NodeState.IN_PROGRESS,
            parameters=parent.cloneParameters(),
            results=[],
            mdNote='',
        )
        self.nodes.append(child)
        self._addEdge(parent.id, child.id)
        return child

    def _addEdge(self, sourceId: str, targetId: str) -> Edge:
        """Internal helper to append a validated directed edge."""
        base_id = f'edge-{sourceId}->{targetId}'
        existing_ids = {edge.id for edge in self.edges}
        edge_id = base_id
        suffix = 2
        while edge_id in existing_ids:
            edge_id = f'{base_id}-{suffix}'
            suffix += 1
        edge = Edge(id=edge_id, sourceId=sourceId, targetId=targetId)
        self.edges.append(edge)
        return edge

    # Keep addEdge accessible for sequence-diagram alignment while keeping _addEdge private convention.
    addEdge = _addEdge

    def connectEdge(self, sourceId: str, targetId: str | None) -> LinkResult:
        """Connect sourceId -> targetId with empty-target, duplicate, and cycle validation."""
        if not sourceId or not targetId or not str(targetId).strip():
            return LinkResult.NO_TARGET
        if self.getNode(sourceId) is None or self.getNode(targetId) is None:
            return LinkResult.NO_TARGET
        for edge in self.edges:
            if edge.sourceId == sourceId and edge.targetId == targetId:
                return LinkResult.DUPLICATE
        if self.wouldCreateCycle(sourceId, targetId):
            return LinkResult.CYCLE
        self._addEdge(sourceId, targetId)
        return LinkResult.OK

    def removeEdge(self, edgeId: str) -> bool:
        """Remove an outgoing edge by ID unless its source node is COMPLETED (locked)."""
        target_edge: Edge | None = None
        for edge in self.edges:
            if edge.id == edgeId:
                target_edge = edge
                break
        if target_edge is None:
            return False

        source_node = self.getNode(target_edge.sourceId)
        if source_node is not None and source_node.isLocked():
            return False

        self.edges = [edge for edge in self.edges if edge.id != edgeId]
        return True

    def deleteNode(self, nodeId: str) -> bool:
        """Delete an unlocked node and all incident edges (including edges to locked neighbors)."""
        node = self.getNode(nodeId)
        if node is None or node.isLocked():
            return False
        self.nodes = [n for n in self.nodes if n.id != nodeId]
        self.edges = [
            e for e in self.edges if e.sourceId != nodeId and e.targetId != nodeId
        ]
        return True

    def wouldCreateCycle(self, sourceId: str, targetId: str) -> bool:
        """Return True if adding sourceId -> targetId would form a self-loop or cycle via DFS."""
        if sourceId == targetId:
            return True

        adjacency: dict[str, list[str]] = {}
        for edge in self.edges:
            adjacency.setdefault(edge.sourceId, []).append(edge.targetId)

        visited: set[str] = set()
        stack: list[str] = [targetId]
        while stack:
            current = stack.pop()
            if current == sourceId:
                return True
            if current in visited:
                continue
            visited.add(current)
            stack.extend(adjacency.get(current, ()))
        return False

    def hasCycle(self) -> bool:
        """Return True if the current graph contains any directed cycle (used on import)."""
        node_ids = {node.id for node in self.nodes}
        adjacency: dict[str, list[str]] = {nid: [] for nid in node_ids}
        for edge in self.edges:
            if edge.sourceId not in node_ids or edge.targetId not in node_ids:
                return True
            adjacency[edge.sourceId].append(edge.targetId)

        # 0 = unvisited, 1 = visiting (on recursion stack), 2 = visited
        color: dict[str, int] = {nid: 0 for nid in node_ids}

        def dfs(nid: str) -> bool:
            color[nid] = 1
            for nxt in adjacency[nid]:
                if color[nxt] == 1:
                    return True
                if color[nxt] == 0 and dfs(nxt):
                    return True
            color[nid] = 2
            return False

        for nid in node_ids:
            if color[nid] == 0 and dfs(nid):
                return True
        return False

    def lockedNodeCount(self) -> int:
        """Count how many nodes in this project are COMPLETED (locked)."""
        return sum(1 for node in self.nodes if node.isLocked())

    def computeAutoLayout(self, orientation: str = ORIENTATION_LR) -> dict[str, Point]:
        """Compute non-overlapping (x, y) coordinates via topological longest-path layering."""
        if not self.nodes:
            return {}

        mode = normalize_orientation(orientation)
        node_order = {node.id: idx for idx, node in enumerate(self.nodes)}
        in_degree: dict[str, int] = {node.id: 0 for node in self.nodes}
        children: dict[str, list[str]] = {node.id: [] for node in self.nodes}
        parents: dict[str, list[str]] = {node.id: [] for node in self.nodes}

        for edge in self.edges:
            if edge.sourceId in in_degree and edge.targetId in in_degree:
                children[edge.sourceId].append(edge.targetId)
                parents[edge.targetId].append(edge.sourceId)
                in_degree[edge.targetId] += 1

        depth: dict[str, int] = {node.id: 0 for node in self.nodes}
        queue: deque[str] = deque(
            sorted(
                (nid for nid, deg in in_degree.items() if deg == 0),
                key=lambda nid: node_order[nid],
            )
        )
        processed: set[str] = set()

        while queue:
            u = queue.popleft()
            processed.add(u)
            for v in children[u]:
                if depth[u] + 1 > depth[v]:
                    depth[v] = depth[u] + 1
                in_degree[v] -= 1
                if in_degree[v] == 0:
                    queue.append(v)

        # Defensive fallback so coordinates are always produced for every node.
        if len(processed) < len(self.nodes):
            fallback_depth = max(depth.values(), default=0) + 1
            for node in self.nodes:
                if node.id not in processed:
                    depth[node.id] = fallback_depth

        layers: dict[int, list[str]] = {}
        for node in self.nodes:
            layers.setdefault(depth[node.id], []).append(node.id)

        # Barycenter ordering within each layer to reduce edge crossings.
        rank_in_layer: dict[str, int] = {}
        for layer_idx in sorted(layers.keys()):
            layer_nodes = layers[layer_idx]
            if layer_idx > 0:
                def barycenter(nid: str) -> tuple[float, int]:
                    p_ranks = [
                        rank_in_layer[p] for p in parents[nid] if p in rank_in_layer
                    ]
                    avg = sum(p_ranks) / len(p_ranks) if p_ranks else float(node_order[nid])
                    return (avg, node_order[nid])

                layer_nodes.sort(key=barycenter)
            else:
                layer_nodes.sort(key=lambda nid: node_order[nid])

            for idx, nid in enumerate(layer_nodes):
                rank_in_layer[nid] = idx

        max_layer_size = max(len(nids) for nids in layers.values())
        coords: dict[str, Point] = {}

        for layer_idx, layer_nodes in layers.items():
            count = len(layer_nodes)
            if mode == ORIENTATION_LR:
                offset_y = (max_layer_size - count) * LR_ROW_STEP / 2.0
                for idx, nid in enumerate(layer_nodes):
                    x = float(PADDING_X + layer_idx * LR_COL_STEP)
                    y = float(PADDING_Y + offset_y + idx * LR_ROW_STEP)
                    coords[nid] = Point(x=x, y=y)
            else:
                offset_x = (max_layer_size - count) * TB_COL_STEP / 2.0
                for idx, nid in enumerate(layer_nodes):
                    x = float(PADDING_X + offset_x + idx * TB_COL_STEP)
                    y = float(PADDING_Y + layer_idx * TB_ROW_STEP)
                    coords[nid] = Point(x=x, y=y)

        return coords

    def searchNodes(self, query: str) -> set[str]:
        """Filter matching node IDs by metric comparison (>, <, >=, <=, =, !=) or text search."""
        cleaned = (query or '').strip()
        if not cleaned:
            return {node.id for node in self.nodes}

        metric_match = _METRIC_QUERY_RE.match(cleaned)
        if metric_match:
            target_key = metric_match.group(1).strip().lower()
            operator = metric_match.group(2)
            target_val = float(metric_match.group(3))
            matched_ids: set[str] = set()
            for node in self.nodes:
                for entry in (*node.parameters, *node.results):
                    if entry.key.strip().lower() != target_key:
                        continue
                    try:
                        numeric_val = float(entry.value.strip())
                    except ValueError:
                        continue
                    if not math.isfinite(numeric_val):
                        continue
                    if _compare_metric(numeric_val, operator, target_val):
                        matched_ids.add(node.id)
                        break
            return matched_ids

        needle = cleaned.lower()
        matched_ids = set()
        for node in self.nodes:
            if needle in node.id.lower() or needle in node.title.lower() or needle in node.mdNote.lower():
                matched_ids.add(node.id)
                continue
            found_entry = False
            for entry in (*node.parameters, *node.results):
                if (
                    needle in entry.key.lower()
                    or needle in entry.value.lower()
                    or needle in f'{entry.key}={entry.value}'.lower()
                    or needle in f'{entry.key}: {entry.value}'.lower()
                ):
                    found_entry = True
                    break
            if found_entry:
                matched_ids.add(node.id)
        return matched_ids

    def to_dict(self) -> dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'topic': self.topic,
            'nextNodeNum': self.nextNodeNum,
            'nodes': [node.to_dict() for node in self.nodes],
            'edges': [edge.to_dict() for edge in self.edges],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, override_id: str | None = None) -> Project:
        """Validate and deserialize a Project dictionary (raises ValueError on invalid structure/DAG)."""
        if not isinstance(data, dict):
            raise ValueError('Project must be a JSON object.')
        if 'nodes' not in data or 'edges' not in data:
            raise ValueError('Project JSON must include nodes and edges arrays.')
        raw_nodes = data['nodes']
        raw_edges = data['edges']
        if not isinstance(raw_nodes, list) or not isinstance(raw_edges, list):
            raise ValueError('Project nodes and edges must be arrays.')

        proj_id = override_id or data.get('id')
        if not isinstance(proj_id, str) or not proj_id.strip():
            raise ValueError('Project missing valid id.')

        name = data.get('name', 'Imported Project')
        topic = data.get('topic', 'AI Experiment')
        if not isinstance(name, str) or not name.strip():
            name = 'Imported Project'
        if not isinstance(topic, str) or not topic.strip():
            topic = 'AI Experiment'

        nodes: list[ExperimentNode] = []
        seen_node_ids: set[str] = set()
        max_exp_num = 0
        for item in raw_nodes:
            node = ExperimentNode.from_dict(item)
            if node.id in seen_node_ids:
                raise ValueError(f'Duplicate node id: {node.id}')
            seen_node_ids.add(node.id)
            nodes.append(node)
            exp_match = _EXP_ID_NUM_RE.match(node.id)
            if exp_match:
                max_exp_num = max(max_exp_num, int(exp_match.group(1)))

        edges: list[Edge] = []
        seen_pairs: set[tuple[str, str]] = set()
        for item in raw_edges:
            edge = Edge.from_dict(item)
            if edge.sourceId not in seen_node_ids or edge.targetId not in seen_node_ids:
                raise ValueError('Edge points to missing node.')
            pair = (edge.sourceId, edge.targetId)
            if pair in seen_pairs:
                raise ValueError('Duplicate directed edge in JSON.')
            seen_pairs.add(pair)
            edges.append(edge)

        raw_next_num = data.get('nextNodeNum', 1)
        if isinstance(raw_next_num, bool) or not isinstance(raw_next_num, int) or raw_next_num < 1:
            raw_next_num = 1
        next_node_num = max(raw_next_num, max_exp_num + 1, 1)

        project = cls(
            id=proj_id.strip(),
            name=name.strip(),
            topic=topic.strip(),
            nextNodeNum=next_node_num,
            nodes=nodes,
            edges=edges,
        )
        if project.hasCycle():
            raise ValueError('Project graph contains a cycle.')
        return project
