# Wine Review DataViz

An interactive 3D WebGL data visualization dashboard mapping 130,000 wine reviews into a sensory "grape bunch" using NLP, UMAP, and React Three Fiber.

## Project Structure

- `/data-pipeline`: Python-based data ingestion, NLP (spaCy/sentence-transformers), clustering (k-Means), and UMAP dimensional reduction. Exports compressed binary payloads.
- `/frontend`: React + Three.js + Vite frontend for high-performance 3D visualization and UI interaction.
- `/docs`: Architectural and conceptual documentation.

## Setup

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Backend / Data Pipeline
```bash
cd data-pipeline
python -m venv venv
.\venv\Scripts\activate  # Windows
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```