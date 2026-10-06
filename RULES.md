# Project Rules

- **Frontend**: React 18, TypeScript, Vite, React Three Fiber (r3f), Drei.
- **Styling**: Tailwind CSS. No plain CSS files unless necessary for WebGL overlays.
- **Python Backend**: Use `pandas`, `spacy`, `sentence-transformers`, `scikit-learn`, `umap-learn`.
- **Formatting**:
  - Python: Use `black` and `ruff`.
  - Frontend: Use `prettier` and `eslint`.
- **Data Export**: Export processed datasets in Apache Arrow or compressed JSON/binary formats. Do not commit large datasets to Git.
