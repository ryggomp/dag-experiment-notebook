"""WorkspaceStore: multi-project management and local JSON persistence."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

from .project import Project

PRESET_BLANK = 'blank'
PRESET_AI_TEMPLATE = 'ai_template'

_UNSAFE_FILENAME_RE = re.compile(r'[^A-Za-z0-9._-]+')


def sanitize_filename(name: str, fallback: str = 'export') -> str:
    """Replace unsafe filename characters so downloads work cleanly across OSes."""
    cleaned = _UNSAFE_FILENAME_RE.sub('_', (name or '').strip()).strip('._-')
    return cleaned or fallback


def _is_ai_template_preset(preset: str) -> bool:
    norm = (preset or '').strip().lower()
    return norm in {'ai_template', 'ai model template', 'ai', 'template'}


class WorkspaceStore:
    """Manages all research projects, active project state, and JSON persistence."""

    def __init__(
        self,
        storage_path: str | Path | None = None,
        *,
        auto_load: bool = True,
    ) -> None:
        resolved = storage_path or os.environ.get('DAG_WORKSPACE_PATH') or 'data/workspace.json'
        self.storage_path: Path = Path(resolved)
        self.activeProjectId: str = ''
        self.projects: list[Project] = []
        if auto_load:
            self.loadAllFromJSON()

    def _new_project_id(self) -> str:
        existing = {proj.id for proj in self.projects}
        while True:
            candidate = f'proj-{uuid4().hex[:8]}'
            if candidate not in existing:
                return candidate

    @property
    def activeProject(self) -> Project:
        """Return the currently active Project (ensuring at least one exists)."""
        for proj in self.projects:
            if proj.id == self.activeProjectId:
                return proj
        if not self.projects:
            self._create_default_blank_project()
        self.activeProjectId = self.projects[0].id
        return self.projects[0]

    def getProject(self, projectId: str) -> Project | None:
        for proj in self.projects:
            if proj.id == projectId:
                return proj
        return None

    def _create_default_blank_project(self) -> Project:
        proj = Project(
            id=self._new_project_id(),
            name='My Research Project',
            topic='AI Experiment',
            nextNodeNum=1,
            nodes=[],
            edges=[],
        )
        self.projects = [proj]
        self.activeProjectId = proj.id
        return proj

    def createProject(self, name: str, topic: str, preset: str = PRESET_BLANK) -> Project:
        """Create a new project (blank or AI Model Template), insert at top, and activate it."""
        clean_name = (name or '').strip()
        clean_topic = (topic or '').strip()
        if not clean_name or not clean_topic:
            raise ValueError('Project Name and Research Topic are required.')

        proj = Project(
            id=self._new_project_id(),
            name=clean_name,
            topic=clean_topic,
            nextNodeNum=1,
            nodes=[],
            edges=[],
        )
        if _is_ai_template_preset(preset):
            proj.addTemplateRootNode()

        self.projects.insert(0, proj)
        self.activeProjectId = proj.id
        return proj

    def switchProject(self, projectId: str) -> None:
        """Switch the active project to projectId."""
        target = self.getProject(projectId)
        if target is None:
            raise ValueError(f'Project not found: {projectId}')
        self.activeProjectId = target.id

    def deleteProject(self, projectId: str) -> bool:
        """Delete a project if more than one exists; return False when only one remains."""
        if len(self.projects) <= 1:
            return False
        idx_to_remove: int | None = None
        for idx, proj in enumerate(self.projects):
            if proj.id == projectId:
                idx_to_remove = idx
                break
        if idx_to_remove is None:
            return False

        self.projects.pop(idx_to_remove)
        if self.activeProjectId == projectId:
            next_idx = min(idx_to_remove, len(self.projects) - 1)
            self.activeProjectId = self.projects[next_idx].id
        return True

    def saveAllToJSON(self) -> None:
        """Persist all projects and activeProjectId to the local JSON file."""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            'activeProjectId': self.activeProjectId,
            'projects': [proj.to_dict() for proj in self.projects],
        }
        tmp_path = self.storage_path.with_suffix(f'{self.storage_path.suffix}.tmp')
        tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
        tmp_path.replace(self.storage_path)

    def loadAllFromJSON(self) -> None:
        """Load workspace state from JSON, or create one default blank project on first launch."""
        if not self.storage_path.is_file():
            self._create_default_blank_project()
            self.saveAllToJSON()
            return

        raw_text = self.storage_path.read_text(encoding='utf-8')
        data = json.loads(raw_text)
        if not isinstance(data, dict) or not isinstance(data.get('projects'), list):
            raise ValueError('Invalid workspace JSON structure.')

        loaded_projects: list[Project] = []
        seen_ids: set[str] = set()
        for raw_proj in data['projects']:
            proj = Project.from_dict(raw_proj)
            if proj.id in seen_ids:
                proj.id = f'proj-{uuid4().hex[:8]}'
            seen_ids.add(proj.id)
            loaded_projects.append(proj)

        if not loaded_projects:
            self._create_default_blank_project()
            self.saveAllToJSON()
            return

        self.projects = loaded_projects
        saved_active = data.get('activeProjectId')
        if isinstance(saved_active, str) and any(p.id == saved_active for p in self.projects):
            self.activeProjectId = saved_active
        else:
            self.activeProjectId = self.projects[0].id

    def exportProjectJSON(self, projectId: str) -> str:
        """Serialize a single project graph to a pretty-printed JSON string."""
        proj = self.getProject(projectId)
        if proj is None:
            raise ValueError(f'Project not found: {projectId}')
        return json.dumps(proj.to_dict(), indent=2, ensure_ascii=False)

    def importProjectJSON(self, fileData: str | bytes | dict[str, Any]) -> Project:
        """Validate and import a project JSON file as a new active project with a new unique ID."""
        try:
            if isinstance(fileData, bytes):
                parsed = json.loads(fileData.decode('utf-8'))
            elif isinstance(fileData, str):
                parsed = json.loads(fileData)
            elif isinstance(fileData, dict):
                parsed = fileData
            else:
                raise ValueError('Unsupported JSON input type.')

            new_id = self._new_project_id()
            project = Project.from_dict(parsed, override_id=new_id)
        except Exception as exc:
            raise ValueError('Invalid JSON file format.') from exc

        self.projects.insert(0, project)
        self.activeProjectId = project.id
        return project
