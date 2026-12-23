"""Core domain models: enums, value objects, Edge, and ExperimentNode."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class NodeState(str, Enum):
    """Lifecycle state of an ExperimentNode."""

    IN_PROGRESS = 'IN_PROGRESS'
    COMPLETED = 'COMPLETED'


class LinkResult(str, Enum):
    """Outcome of attempting to connect a directed edge in a Project DAG."""

    OK = 'OK'
    NO_TARGET = 'NO_TARGET'
    DUPLICATE = 'DUPLICATE'
    CYCLE = 'CYCLE'


@dataclass(frozen=True)
class Point:
    """2D canvas coordinate computed by auto-layout."""

    x: float
    y: float


@dataclass
class KeyValueEntry:
    """Single dynamic key-value pair for experiment parameters or results."""

    key: str
    value: str

    def clone(self) -> KeyValueEntry:
        return KeyValueEntry(key=self.key, value=self.value)

    def to_dict(self) -> dict[str, str]:
        return {'key': self.key, 'value': self.value}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> KeyValueEntry:
        if not isinstance(data, dict) or 'key' not in data or 'value' not in data:
            raise ValueError('Invalid KeyValueEntry dictionary.')
        key = data['key']
        value = data['value']
        if not isinstance(key, str) or not isinstance(value, (str, int, float, bool)):
            raise ValueError('Invalid KeyValueEntry types.')
        return cls(key=key, value=str(value))


@dataclass
class Edge:
    """One-way directed connection from a parent node to a child node."""

    id: str
    sourceId: str
    targetId: str

    def to_dict(self) -> dict[str, str]:
        return {
            'id': self.id,
            'sourceId': self.sourceId,
            'targetId': self.targetId,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Edge:
        if not isinstance(data, dict):
            raise ValueError('Edge must be a JSON object.')
        source_id = data.get('sourceId')
        target_id = data.get('targetId')
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError('Edge missing valid sourceId.')
        if not isinstance(target_id, str) or not target_id.strip():
            raise ValueError('Edge missing valid targetId.')
        raw_id = data.get('id')
        edge_id = raw_id if isinstance(raw_id, str) and raw_id.strip() else f'edge-{source_id}->{target_id}'
        return cls(id=edge_id, sourceId=source_id, targetId=target_id)


@dataclass
class ExperimentNode:
    """Single experiment trial node inside a research project DAG."""

    id: str
    title: str
    state: NodeState = NodeState.IN_PROGRESS
    parameters: list[KeyValueEntry] = field(default_factory=list)
    results: list[KeyValueEntry] = field(default_factory=list)
    mdNote: str = ''

    def toggleState(self) -> None:
        """Toggle between IN_PROGRESS (editable) and COMPLETED (locked)."""
        if self.state == NodeState.IN_PROGRESS:
            self.state = NodeState.COMPLETED
        else:
            self.state = NodeState.IN_PROGRESS

    def isLocked(self) -> bool:
        """Return True when the experiment is locked (COMPLETED)."""
        return self.state == NodeState.COMPLETED

    def cloneParameters(self) -> list[KeyValueEntry]:
        """Return a deep copy of all parameter entries for a branched child node."""
        return [entry.clone() for entry in self.parameters]

    def updateData(
        self,
        title: str,
        params: list[KeyValueEntry],
        results: list[KeyValueEntry],
        mdNote: str,
    ) -> bool:
        """Update editable node fields if unlocked; return False when COMPLETED."""
        if self.isLocked():
            return False
        self.title = title
        self.parameters = [p.clone() for p in params]
        self.results = [r.clone() for r in results]
        self.mdNote = mdNote
        return True

    def toMarkdownDocument(self, projectName: str) -> str:
        """Format this node as a standalone Markdown (.md) summary document."""
        status_label = 'Completed (Locked)' if self.isLocked() else 'In Progress'
        heading = self.title.strip() or self.id
        lines: list[str] = [
            f'# {heading}',
            '',
            f'- **Project:** {projectName}',
            f'- **Node ID:** `{self.id}`',
            f'- **State:** {status_label}',
            '',
            '## Parameters',
        ]
        if self.parameters:
            for param in self.parameters:
                key_text = param.key.strip() or '(unnamed)'
                lines.append(f'- `{key_text}` = `{param.value}`')
        else:
            lines.append('_No parameters recorded._')

        lines.extend(['', '## Experiment Results / Metrics'])
        if self.results:
            for res in self.results:
                key_text = res.key.strip() or '(unnamed)'
                lines.append(f'- **{key_text}:** `{res.value}`')
        else:
            lines.append('_No results recorded._')

        lines.extend(['', '## Notes', ''])
        if self.mdNote.strip():
            lines.append(self.mdNote)
        else:
            lines.append('_No notes written._')
        lines.append('')
        return '\n'.join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            'id': self.id,
            'title': self.title,
            'state': self.state.value,
            'parameters': [p.to_dict() for p in self.parameters],
            'results': [r.to_dict() for r in self.results],
            'mdNote': self.mdNote,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExperimentNode:
        if not isinstance(data, dict):
            raise ValueError('Node must be a JSON object.')
        node_id = data.get('id')
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError('Node missing valid id.')
        title = data.get('title', node_id)
        if not isinstance(title, str):
            raise ValueError('Node title must be a string.')

        raw_state = data.get('state', NodeState.IN_PROGRESS.value)
        try:
            state = NodeState(raw_state)
        except ValueError as exc:
            raise ValueError(f'Invalid node state: {raw_state}') from exc

        raw_params = data.get('parameters', [])
        raw_results = data.get('results', [])
        if not isinstance(raw_params, list) or not isinstance(raw_results, list):
            raise ValueError('Node parameters and results must be lists.')

        parameters = [KeyValueEntry.from_dict(item) for item in raw_params]
        results = [KeyValueEntry.from_dict(item) for item in raw_results]

        md_note = data.get('mdNote', '')
        if not isinstance(md_note, str):
            raise ValueError('Node mdNote must be a string.')

        return cls(
            id=node_id,
            title=title,
            state=state,
            parameters=parameters,
            results=results,
            mdNote=md_note,
        )
