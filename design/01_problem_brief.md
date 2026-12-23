# 01 — Problem Brief: DAG Experiment Notebook

## 1. The Problem Researchers Face
When running AI experiments—such as training an LSTM for time-series forecasting, building a CNN image classifier, or fine-tuning a Transformer—an AI researcher often runs dozens of trials while tweaking hyperparameters like `learning_rate`, `batch_size`, `epochs`, or `dropout`.

Recording these experiments linearly in a standard text file or notepad quickly becomes messy:
- It is hard to remember which combination of parameters produced a specific accuracy or loss score.
- It is difficult to trace which experiment branched off from an earlier run.
- Small changes across iterations get lost without a clear visual map.

## 2. The Solution
**DAG Experiment Notebook** is a personal visual notebook for AI experiments built around a **Directed Acyclic Graph (DAG)**.

With this tool, an AI researcher can:
1. **Separate Multiple Research Projects:** Keep each research topic in its own dedicated DAG notebook.
2. **See Experiment History Visually:** View every trial as a connected card showing how parent experiments branch into child variations (or merge into ensemble experiments).
3. **Inherit Parameters Automatically:** Branching a node automatically copies all parameters from its parent so the researcher only needs to adjust what changed.
4. **Edit Flexibly & Lock Final Runs:** Add or update parameters anytime while the run is `In Progress` by clicking a node, write math formulas in Markdown, filter nodes by metric values (such as `accuracy > 0.9`), and lock completed runs so data is never lost by mistake.

## 3. Project Boundaries (Keeping It Simple)
- **Single-User Only:** Runs locally for one researcher—no login, passwords, or user permissions.
- **No Heavy Database:** Saves project data to local `.json` files and exports individual notes as `.md` files.
- **Manual Tracking:** Does not run training scripts or connect to ML frameworks; focuses strictly on manual recording, automatic graph layout, and clean exporting.