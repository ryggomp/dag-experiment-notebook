"""Safe Markdown + LaTeX math renderer and shared page head assets."""

from __future__ import annotations

import html
import re

import markdown2

# Fenced code blocks or inline code spans (matched first so '$' inside code is untouched).
_CODE_SPAN_RE = re.compile(r'(```[\s\S]*?```|`[^`\n]+`)')
# Display math $$...$$ (multiline) and inline math $...$ (single-line, non-empty).
_BLOCK_MATH_RE = re.compile(r'\$\$([\s\S]+?)\$\$')
_INLINE_MATH_RE = re.compile(r'(?<!\$)\$(?!\$)([^\$\n]+?)(?<!\$)\$(?!\$)')

APP_HEAD_HTML = """
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" crossorigin="anonymous">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js" crossorigin="anonymous"></script>
<script>
(function () {
  function renderDagMath() {
    if (!window.katex) return;
    document.querySelectorAll('[data-dag-latex]').forEach(function (el) {
      var raw = el.getAttribute('data-dag-latex') || '';
      var isDisplay = el.getAttribute('data-dag-display') === 'true';
      if (el.getAttribute('data-dag-rendered') === raw) return;
      try {
        window.katex.render(raw, el, {
          displayMode: isDisplay,
          throwOnError: false,
          strict: 'ignore'
        });
        el.setAttribute('data-dag-rendered', raw);
      } catch (err) {
        el.textContent = isDisplay ? ('$$' + raw + '$$') : ('$' + raw + '$');
      }
    });
  }
  document.addEventListener('DOMContentLoaded', renderDagMath);
  window.addEventListener('load', renderDagMath);
  var observer = new MutationObserver(function () { renderDagMath(); });
  window.addEventListener('DOMContentLoaded', function () {
    if (document.body) {
      observer.observe(document.body, { childList: true, subtree: true });
    }
  });
  setInterval(renderDagMath, 400);
})();
</script>
"""

APP_GLOBAL_CSS = """
.dag-canvas-bg {
    background-color: #F8FAFC;
    background-image: radial-gradient(#CBD5E1 1.25px, transparent 1.25px);
    background-size: 22px 22px;
}
.dag-node-card {
    transition: box-shadow 0.15s ease, transform 0.15s ease, opacity 0.15s ease;
}
.dag-node-card:hover {
    box-shadow: 0 10px 22px -6px rgba(15, 23, 42, 0.16);
}
.dag-md-preview h1 { font-size: 1.35rem; font-weight: 700; margin: 0.5rem 0; }
.dag-md-preview h2 { font-size: 1.15rem; font-weight: 600; margin: 0.45rem 0; }
.dag-md-preview h3 { font-size: 1.02rem; font-weight: 600; margin: 0.4rem 0; }
.dag-md-preview p { margin: 0.4rem 0; line-height: 1.55; }
.dag-md-preview ul, .dag-md-preview ol { padding-left: 1.3rem; margin: 0.4rem 0; list-style: disc; }
.dag-md-preview code {
    background: #F1F5F9;
    padding: 0.12rem 0.35rem;
    border-radius: 4px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 0.85em;
}
.dag-md-preview pre {
    background: #0F172A;
    color: #F8FAFC;
    padding: 0.75rem;
    border-radius: 6px;
    overflow-x: auto;
    margin: 0.5rem 0;
}
.dag-md-preview pre code {
    background: transparent;
    color: inherit;
    padding: 0;
}
.dag-math-block {
    margin: 0.65rem 0;
    padding: 0.6rem 0.75rem;
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    overflow-x: auto;
    text-align: center;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
.dag-math-inline {
    padding: 0.05rem 0.25rem;
    background: #F8FAFC;
    border-radius: 4px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
"""


def render_markdown_with_math(md_text: str | None) -> str:
    """Render Markdown + LaTeX math ($...$ and $$...$$) safely to HTML without ever throwing."""
    raw = md_text or ''
    if not raw.strip():
        return '<p class="text-slate-400 italic">No notes yet. Switch to Write (.md) to add notes or LaTeX formulas.</p>'

    try:
        code_tokens: list[str] = []
        math_tokens: list[tuple[bool, str]] = []

        def stash_code(match: re.Match[str]) -> str:
            idx = len(code_tokens)
            code_tokens.append(match.group(0))
            return f'@@DAGCODE{idx}@@'

        def stash_block_math(match: re.Match[str]) -> str:
            idx = len(math_tokens)
            math_tokens.append((True, match.group(1).strip()))
            return f'\n\n@@DAGMATH{idx}@@\n\n'

        def stash_inline_math(match: re.Match[str]) -> str:
            idx = len(math_tokens)
            math_tokens.append((False, match.group(1).strip()))
            return f'@@DAGMATH{idx}@@'

        working = _CODE_SPAN_RE.sub(stash_code, raw)
        working = _BLOCK_MATH_RE.sub(stash_block_math, working)
        working = _INLINE_MATH_RE.sub(stash_inline_math, working)

        for idx, code_snippet in enumerate(code_tokens):
            working = working.replace(f'@@DAGCODE{idx}@@', code_snippet)

        rendered = markdown2.markdown(
            working,
            extras=['fenced-code-blocks', 'tables', 'strike'],
            safe_mode='escape',
        )

        for idx, (is_display, expr) in enumerate(math_tokens):
            escaped_attr = html.escape(expr, quote=True)
            escaped_body = html.escape(expr, quote=False)
            if is_display:
                replacement = (
                    f'<div class="dag-math-block" data-dag-latex="{escaped_attr}" '
                    f'data-dag-display="true">$${escaped_body}$$</div>'
                )
            else:
                replacement = (
                    f'<span class="dag-math-inline" data-dag-latex="{escaped_attr}" '
                    f'data-dag-display="false">${escaped_body}$</span>'
                )
            rendered = rendered.replace(f'<p>@@DAGMATH{idx}@@</p>', replacement)
            rendered = rendered.replace(f'@@DAGMATH{idx}@@', replacement)

        return f'<div class="dag-md-preview">{rendered}</div>'
    except Exception:
        safe_fallback = html.escape(raw)
        return f'<pre class="dag-md-preview">{safe_fallback}</pre>'
