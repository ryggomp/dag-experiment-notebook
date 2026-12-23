# 03 — CRC Cards (Class-Responsibility-Collaborator)

To keep the code simple and easy to maintain, the application is structured into four focused classes:

---

### 1. Class: `WorkspaceStore`
- **Responsibilities:**
  - Holds the list of all research projects and tracks which project is currently active.
  - Creates a default blank project on first launch.
  - Creates new projects (blank or from the AI template), switches between projects, and deletes projects.
  - Persists all workspace data to a local JSON file, validates imported JSON, and handles `.json` file import and export.
- **Collaborators:**
  - `Project`

---

### 2. Class: `Project`
- **Responsibilities:**
  - Stores project metadata (`id`, `name`, `topic`) along with its `ExperimentNode` list and `Edge` list.
  - Generates unique node IDs (`exp-n`) that are never reused after deletion, adds new root nodes, and branches child nodes by copying parameters from the selected parent.
  - Enforces DAG rules by rejecting duplicate edges and checking that any new edge does not form a cycle (loop).
  - Counts locked (`COMPLETED`) nodes for display in the project drawer.
  - Calculates automatic `(x, y)` coordinates for all nodes in either **Left → Right** or **Top → Bottom** layout.
  - Filters matching nodes from text queries or metric comparisons (e.g., `accuracy > 0.9`).
- **Collaborators:**
  - `ExperimentNode`, `Edge`

---

### 3. Class: `ExperimentNode`
- **Responsibilities:**
  - Stores a single experiment's `id`, `title`, `state` (`IN_PROGRESS` or `COMPLETED`), `parameters`, `results`, and `mdNote`.
  - Allows editing or removing parameters, results, and notes **only when** `state` is `IN_PROGRESS`.
  - Clones its parameter list when a child branch is created from it.
  - Formats itself into a clean Markdown document for `.md` download.
- **Collaborators:**
  - `Project`

---

### 4. Class: `Edge`
- **Responsibilities:**
  - Represents a one-way directed arrow from a parent node (`sourceId`) to a child node (`targetId`).
- **Collaborators:**
  - `Project`, `ExperimentNode`

---

> **Architecture Note:** Following `AGENTS.md` §4.2, the NiceGUI UI calls `WorkspaceStore.saveAllToJSON()` after every change. Domain classes (`Project`, `ExperimentNode`, `Edge`) never touch storage directly.
