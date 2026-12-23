# AGENTS.md — Build Guide for DAG Experiment Notebook

## 1. App Overview
Build a local desktop/web application called **DAG Experiment Notebook** using **Python NiceGUI**.
This app is a visual notebook for AI experiments shaped like a branching graph with no loops (**Directed Acyclic Graph / DAG**). A researcher can manage multiple research projects, record custom experiment parameters and results flexibly, write math formulas in Markdown, and lock finished experiments so they cannot be accidentally edited or deleted.

## 2. Tech Stack & Strict Boundaries
- **UI Framework:** Python **NiceGUI** (using its built-in Quasar / Material Design components).
- **Local Storage:** Use plain local **JSON** files (e.g., `data/workspace.json` to save the project list and graph structure) and **Markdown (`.md`)** files (for exporting individual node notes).
- **Out-of-Scope (Do NOT Build These):**
  - No login, password, or multi-user accounts (this is strictly a personal single-user tool).
  - No summary dashboard page (opening a project goes straight to the graph canvas).
  - No automatic code execution (the researcher types in parameters and results manually; automation applies only to the graph's **auto-layout**).

## 3. Screen Layout & NiceGUI Components
The interface is organized into three main areas on a single screen:

1. **Top Bar (`ui.header`):**
   - App title `DAG Experiment Notebook` along with a badge showing the active project name.
   - A menu button to toggle the left project drawer open or closed.
   - A search and metric filter box (supports plain text search as well as numeric comparisons like `accuracy > 0.9` or `loss < 0.2` using `>`, `<`, `>=`, `<=`, `=`, `!=`) with a match-count badge and clear button.
   - Action buttons: `+ Root Node`, `Import JSON`, and `Export JSON`.

2. **Left Drawer (`ui.left_drawer`) — Research Project Switcher:**
   - Lists all research projects (`1 Project = 1 DAG Notebook`), showing each project's name, topic badge, total node count, and locked node count.
   - Clicking a project switches the active canvas; each project also has a delete button (prevent deleting the last remaining project).
   - A `+ New Project` button that opens a pop-up (`ui.dialog`) asking for Project Name, Research Topic, and a Starter Preset (**Blank Canvas** with 0 nodes, or **AI Model Template** with 1 root node pre-filled with `alpha`, `learning_rate`, and `batch_size`).

3. **Center Canvas — Auto-Layout DAG Viewer:**
   - Subtle dot-grid background (`#F8FAFC`). When a project has 0 nodes, display a friendly empty-state card with a **Create First Experiment Node** button.
   - Each experiment card displays: **Experiment Title**, **Status Badge** (`In Progress` in blue or `Completed 🔒` in green), up to 3 parameter chips (`key=value`), up to 2 result chips (`key: value`), and the node ID (e.g., `exp-1`).
   - Curved directional arrows connect parent nodes to child nodes (a child node may have multiple parents to form a true DAG, but loops are never allowed).
   - Floating controls in the bottom-left corner to switch layout direction (**Left → Right** or **Top → Bottom**) and adjust **Zoom** (`50%` to `150%`).

4. **Right Drawer (`ui.right_drawer`) — Node Inspector:**
   - Slides open automatically when any node card is clicked on the canvas.
   - Status toggle button (`In Progress` ↔ `Completed`). When set to `Completed`, show a yellow warning banner and lock all inputs, unlink buttons, and the delete button (while keeping `+ Branch Child`, `Link`, and `.md` download enabled).
   - `+ Branch Child` button: creates a new child node and **automatically copies all parameters from the parent node**.
   - Manual edge linker (`Connect edge to target node...` dropdown + `Link` button) protected by cycle detection, plus removable chips for existing outgoing edges.
   - Dynamic **Parameters** and **Results / Metrics** lists where the researcher can add, edit, or remove key-value rows anytime (while unlocked).
   - **Markdown & Formula Notes** editor with `Write (.md)` and `Preview` tabs (supporting LaTeX math formulas) and a `.md` download button.

## 4. Agent Workflow
1. Read all specification files inside `design/` (`01_problem_brief.md` through `07_test_plan.md`) before writing code.
2. Keep the Python codebase clean and modular by separating graph/data logic from NiceGUI UI rendering.
3. Verify that every scenario in `design/07_test_plan.md` works smoothly without errors.