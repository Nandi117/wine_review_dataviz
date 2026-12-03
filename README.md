# Wine Review DataViz

An interactive 3D WebGL data visualization dashboard mapping ~130,000 wine reviews into a sensory **Grape Bunch** and **Flavor Galaxy** using NLP, UMAP, and React Three Fiber.

## Dataset

This project uses the **Wine Reviews** dataset (`winemag-data-130k-v2.csv`, ~130k Wine Enthusiast reviews) from Kaggle:
- **Kaggle Dataset:** [Wine Reviews (`zynicide/wine-reviews`)](https://www.kaggle.com/datasets/zynicide/wine-reviews)

To run the data pipeline from raw data, download `winemag-data-130k-v2.csv` from Kaggle and place it at:
```text
data/raw/winemag-data-130k-v2.csv
```

## Features

- **Dual 3D Layouts:** Smooth GPU-morphed **Conical Grape Bunch** and **Flavor Galaxy** topologies across 129,971 wine nodes.
- **Sensory Aroma Clustering:** Clusters and individual aroma badges are colored according to their dominant scents and flavor profiles.
- **Crystal & Nebula Modes:** Switch between **Crystal (Depth)** (default) and **Nebula (Volumetric)** rendering with live opacity and score-glow controls.
- **Sensory Twins & Budget Dupes:** Inspect tasting notes, palate structure, and top-5 nearest sensory neighbors with price/score comparisons.
- **Zero-Parse Binary Pipeline:** Loads compact columnar binary buffers (`wine_data.bin`) and companion metadata (`wine_meta.json`) via a Web Worker.

## Project Structure

- `/data_pipeline`: Python data ingestion, sensory NLP extraction, dynamic clustering, UMAP reduction, and binary/JSON export.
- `/frontend`: React + TypeScript + Three.js (`@react-three/fiber`) + Vite frontend.
- `/docs`: Architectural and conceptual documentation.
- `/tests`: Pipeline and binary contract test suite.

## Setup

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Data Pipeline
```bash
python -m venv venv
.\venv\Scripts\activate  # Windows (or `source venv/bin/activate` on macOS/Linux)
pip install -r requirements.txt
```