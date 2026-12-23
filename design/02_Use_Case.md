# 02 — Use Case Specification

The application is designed around a single actor (**Researcher**) and three core use cases centered on direct interaction with the graph canvas.

## Use Case Diagram (PlantUML)

```plantuml
@startuml
left to right direction
actor Researcher

rectangle "DAG Experiment Notebook" {
  usecase "Manage Graph Project\n(New, Load, Delete, Import/Export JSON)" as UC1
  usecase "View & Edit DAG Structure\n(View, Branch, Connect, Delete,\nSearch/Filter, Layout, Zoom)" as UC2
  usecase "Manage Node Data\n(Click Node: Add/Edit Dynamic Parameters & MD)" as UC3
}

Researcher --> UC1
Researcher --> UC2
UC3 .> UC2 : <<extend>>
@enduml
```

---

## UC-01: Manage Graph Project

| Section / Field | Specification |
| :--- | :--- |
| **1. Use Case ID & Name** | `UC-01: Manage Graph Project` |
| **2. Description** | Enables the researcher to create new research projects (blank canvas or AI starter template), switch between multiple projects (`1 Project = 1 DAG Notebook`), delete unused projects, and export or import full project graphs as `.json` files. |
| **3. Actor** | `Researcher` (single user). |
| **4. Preconditions** | • The **DAG Experiment Notebook** application is open.<br>• The left drawer (*Research Projects*) is open (or toggled open via the top-left menu button). |
| **5. Postconditions** | • The project list in the left drawer reflects the latest changes (created, switched, or deleted).<br>• The center canvas displays the DAG of the active project.<br>• All changes persist automatically to a local JSON file (e.g., `data/workspace.json`), or download as a `.json` file to the user's device. |
| **6. Main Flow (Basic Flow)** | 1. The researcher views available projects in the left drawer, including each project's topic badge, total node count, and locked node count.<br>2. The researcher clicks **+ New Project** to open the *Create New Research Project* dialog.<br>3. The researcher fills in **Project Name**, **Research Topic**, and selects a **Starter Preset** (**Blank Canvas** or **AI Model Template**).<br>4. The researcher clicks **Create Project**; the system adds the project to the top of the list, sets it as active, saves to the local JSON file (`data/workspace.json`), and displays a confirmation toast.<br>5. To switch projects, the researcher clicks any project card in the left drawer, immediately loading its graph onto the center canvas. |
| **7. Alternative Flow** | • **Export Project to JSON:** Click **Export JSON** in the top header to download `<project-name>.json` containing all project nodes and edges.<br>• **Import Project from JSON:** Click **Import JSON**, select a local `.json` file, and load it as a new active project at the top of the list.<br>• **Delete Project:** Click the trash icon on a project card and confirm in the *Delete Research Project* modal; the system removes the project and switches to the next available project. |
| **8. Exception Flow** | • **Deleting the Last Project:** If the researcher attempts to delete the project when only one project remains, the system blocks deletion and displays a warning toast: *"Cannot delete the last remaining project."*<br>• **Invalid JSON Format:** If an imported `.json` file is corrupted, lacks valid `nodes` and `edges` arrays, contains edges pointing to missing nodes, or forms a cycle, the system aborts the import and shows an error toast: *"Invalid JSON file format."*<br>• **Empty Required Fields:** Form validation prevents submitting the new project dialog if *Project Name* or *Research Topic* is left blank. |
| **9. Business Rules** | • Each project represents a separate, isolated DAG notebook (`1 Project = 1 DAG Notebook`).<br>• On first launch, the system creates one blank project automatically.<br>• At least one active project remains in the workspace.<br>• Selecting the **AI Model Template** preset initializes one root node (`Baseline Model v1`) pre-filled with `alpha=0.1`, `learning_rate=0.001`, and `batch_size=32`.<br>• An imported project receives a new unique project ID.<br>• Download filenames have unsafe characters replaced automatically. |
| **10. Non-Functional Requirements** | • Operates locally for a single user with no login, password, or external database server required.<br>• All workspace updates persist automatically to the local JSON file (e.g., `data/workspace.json`) in real time. |

---

## UC-02: View & Edit DAG Structure

| Section / Field | Specification |
| :--- | :--- |
| **1. Use Case ID & Name** | `UC-02: View & Edit DAG Structure` |
| **2. Description** | Enables the researcher to visually inspect experiment graphs with automatic layout, create root nodes, branch child nodes with inherited parent parameters, link or unlink directed edges without cycles, delete unlocked nodes, and filter nodes by text or metric queries. |
| **3. Actor** | `Researcher` (single user). |
| **4. Preconditions** | • At least one research project is active on the main canvas. |
| **5. Postconditions** | • The DAG structure (`nodes` and `edges`) updates according to user actions.<br>• All node coordinates and curved SVG arrows recalculate automatically without overlapping.<br>• Structural updates save automatically to the local JSON file (e.g., `data/workspace.json`). |
| **6. Main Flow (Basic Flow)** | 1. Upon opening a project, the center canvas renders a dot-grid workspace and positions nodes automatically via topological depth sorting.<br>2. Each node card displays the experiment title, status badge (`In Progress` or `Completed 🔒`), up to 3 parameters, up to 2 results, and the node ID.<br>3. To start an independent trial, the researcher clicks **+ Root Node** in the header; the system adds a new node with a unique ID (`exp-n`, generated from a per-project counter and never reused after a delete), default title (`Experiment n`), and `alpha=0.1`, then opens it in the right inspector.<br>4. To iterate on an existing trial, the researcher clicks a parent node and clicks **+ Branch Child** in the right inspector; the system creates a child node, copies all parent parameters, connects a directed edge, and re-runs auto-layout.<br>5. To merge branches into a multi-parent DAG node, the researcher selects a target node in the *Connect edge to target node...* dropdown and clicks **Link**. |
| **7. Alternative Flow** | • **Blank Canvas Empty State (0 Nodes):** When a project has zero nodes, the canvas displays a *Blank DAG Canvas* card with a **Create First Experiment Node** button.<br>• **Toggle Layout Orientation:** Click the floating **Left → Right** button in the bottom-left corner to switch the DAG layout to **Top → Bottom** (or vice versa).<br>• **Canvas Zoom:** Click **-**, **100%**, or **+** in the bottom-left floating bar to scale the canvas between `50%` and `150%`.<br>• **Search & Metric Filtering:** Type plain text (searches node title, ID, parameter/result keys and values, and notes) or a numeric comparison using `>`, `<`, `>=`, `<=`, `=`, `!=` (matches both parameters and results, ignoring non-numeric values, e.g., `accuracy > 0.9` or `loss < 0.2`) in the top search bar; matching nodes highlight with an amber ring while non-matching nodes dim (`opacity: 30%`), accompanied by a match-count badge.<br>• **Unlink Edge / Delete Node:** Click `×` on an outgoing edge chip to remove a link, or click **Delete** and confirm to remove an unlocked node and its connected edges. |
| **8. Exception Flow** | • **Cycle / Loop Detection:** If linking two nodes forms a closed loop (including self-loops or ancestor back-edges), Depth-First Search (DFS) validation blocks the edge and displays an error toast: *"Cycle detected! DAG cannot contain loops."*<br>• **Duplicate Edge:** If an identical directed edge already exists, the system rejects it and shows: *"Edge already exists between these nodes."*<br>• **No Target Selected:** Clicking **Link** without choosing a target node triggers a warning toast: *"Select a target node first."*<br>• **Locked Node Protection:** When a node's state is `Completed`, it can still add new outgoing edges with **Link** (like **+ Branch Child**) and receive incoming edges; only unlink (`×`) and **Delete** are disabled. |
| **9. Business Rules** | • The graph must remain a valid **Directed Acyclic Graph (DAG)**: edges are strictly one-way and closed cycles are disallowed.<br>• A child node can accept multiple incoming parent edges (such as an ensemble node combining two branches).<br>• Branching (`+ Branch Child`) clones all parent parameter key-value pairs into the child node, gives it the title `<parent title> (branch)`, sets its state to `In Progress`, and starts with empty results and notes.<br>• Deleting an unlocked node also removes its connected edges to locked neighbors. |
| **10. Non-Functional Requirements** | • No summary dashboard precedes the graph; the canvas opens directly upon launching a project.<br>• Auto-layout recalculates immediately whenever nodes, edges, or layout orientation change.<br>• Layout direction and zoom are UI-only settings and are not saved to the JSON file. |

---

## UC-03: Manage Node Data (`<<extend>>` UC-02)

| Section / Field | Specification |
| :--- | :--- |
| **1. Use Case ID & Name** | `UC-03: Manage Node Data (<<extend>> UC-02)` |
| **2. Description** | Extends `UC-02` by allowing the researcher to click any node on the canvas at any time to open the right inspector drawer, dynamically add/edit/remove custom parameters and result metrics, write Markdown and LaTeX math notes, preview/download `.md` summaries, and toggle the node lock state (`In Progress` / `Completed`). |
| **3. Actor** | `Researcher` (single user). |
| **4. Preconditions** | • At least one experiment node exists on the DAG canvas (`UC-02`).<br>• The researcher clicks a node card on the canvas to open the right inspector drawer. |
| **5. Postconditions** | • Updated titles, dynamic parameters, results, Markdown notes, and lock states persist automatically to the local JSON file (e.g., `data/workspace.json`).<br>• The corresponding node card on the center canvas updates immediately to reflect the latest values and status badge. |
| **6. Main Flow (Basic Flow)** | 1. The researcher clicks any node card on the canvas, opening the right inspector drawer displaying the node's ID and title.<br>2. The researcher edits **Experiment Title (Program Variation)** to match the code or algorithm variation.<br>3. Under **Parameters**, the researcher clicks **+ Add Parameter** to insert new custom key-value rows (e.g., `dropout` = `0.3`), modifies existing entries, or clicks `×` to remove rows.<br>4. Under **Experiment Results / Metrics**, the researcher clicks **+ Add Result** to record evaluation metrics (e.g., `accuracy` = `0.94`, `loss` = `0.08`) or update existing values.<br>5. Under **Markdown & Formula Notes**, the researcher writes observations and LaTeX equations (inline `...` or block `
...
`).<br>6. All edits save automatically on input and refresh the node card preview on the canvas. |
| **7. Alternative Flow** | • **Markdown & LaTeX Preview:** Click the **Preview** tab above the notes editor to render headings, lists, inline code, and math equations; click **Write (.md)** to return to raw editing.<br>• **Download Node Markdown (`.md`):** Click the **.md** button in the notes toolbar to download `<node-title>.md` containing the title, project name, node ID, state, parameters, results, and notes.<br>• **Toggle State Lock (`In Progress` ↔ `Completed`):** Click the status pill button in the top-right corner of the inspector to lock a finished experiment (`Completed`) or unlock it (`In Progress`) for revisions. |
| **8. Exception Flow** | • **Editing Attempt While Locked (`Completed`):** When a node is marked `Completed`, a yellow warning banner appears (*"Node is locked. Switch to In Progress to edit or delete."*) and all title, parameter, result, Markdown, unlink, and delete controls are disabled until toggled back to `In Progress`.<br>• **Incomplete LaTeX Syntax:** If the researcher enters malformed LaTeX math in Preview mode, the math renderer displays it safely without crashing the application. |
| **9. Business Rules** | • Parameter and result schemas are completely dynamic (`key-value` pairs); researchers can add or remove fields at any time while a node is `In Progress`.<br>• A `Completed` node is read-only (cannot be edited, unlinked, or deleted), but can still serve as a parent for **+ Branch Child**, add new outgoing edges with **Link**, receive incoming edges, and be downloaded as a `.md` file. |
| **10. Non-Functional Requirements** | • Synchronization between the right inspector form, canvas node card, and the local JSON file (e.g., `data/workspace.json`) occurs automatically on every input event without requiring a manual Save button. |
