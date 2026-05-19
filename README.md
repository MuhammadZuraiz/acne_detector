# AcneScope

AI-assisted acne analysis using a FastAPI backend, a React/Vite frontend, and a YOLOv8 segmentation model.

AcneScope accepts a face photo, detects visible acne lesions, estimates severity, generates zone and skin-profile insights, checks skincare ingredient labels, and can export a PDF report.

> Educational/research preview only. This is not a medical diagnostic tool.

## Current Stack

- Backend: FastAPI, Pillow, OpenCV, NumPy, Ultralytics YOLO
- Frontend: React 18, Vite, Tailwind CSS
- Model: YOLOv8 segmentation weights loaded from `MODEL_PATH`
- Optional ingredient OCR: Groq vision API via `GROQ_API_KEY`

## Features

- Lesion detection with bounding boxes, segmentation masks, and confidence scores
- Severity grading from lesion count
- Face-zone distribution and targeted zone guidance
- Skin tone estimation using ITA from Lab color space
- Inflammation, texture, and progression indicators
- Grad/activation-style attention visualization
- Ingredient label OCR and ingredient conflict analysis
- Downloadable PDF report

## Project Layout

```text
.
|-- backend/
|   |-- main.py
|   |-- requirements.txt
|   |-- .env.example
|   `-- services/
|       `-- analysis_service.py
|-- frontend/
|   |-- package.json
|   |-- vite.config.js
|   |-- .env.example
|   `-- src/
|-- utils/
|   |-- inference.py
|   |-- severity.py
|   |-- report.py
|   `-- ...
|-- images/
|-- best.pt
|-- .env.example
`-- README.md
```

## Model Artifact

The backend expects model weights at `MODEL_PATH`. In this workspace, `best.pt` is in the project root.

For Git-based collaboration, treat `best.pt` as a large model artifact rather than normal source code. Use Git LFS, a release asset, cloud storage, or a documented download step. The `.gitignore` now ignores `*.pt` for future commits.

## Environment Variables

Use the root `.env.example` as a reference for all variables.

Backend example when running from the `backend/` directory:

```text
MODEL_PATH=../best.pt
GROQ_API_KEY=
```

Frontend example on PowerShell:

```powershell
cd frontend
Copy-Item .env.example .env
```

Frontend example on macOS/Linux:

```bash
cd frontend
cp .env.example .env
```

Important variables:

```text
MODEL_PATH      # path to YOLO weights from the backend working directory
GROQ_API_KEY    # optional, enables ingredient OCR
INFERENCE_CONCURRENCY # max concurrent model inferences, defaults to 1
VITE_API_URL    # frontend API base URL, defaults to http://localhost:8000
```

The backend reads environment variables from the process environment. If you use a `.env` file, load it through your shell, process manager, or a dotenv-aware launcher.

## Backend Setup

Windows PowerShell, from the project root:

```powershell
cd backend
python -m venv ..\venv
..\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS/Linux, from the project root:

```bash
cd backend
python -m venv ../venv
source ../venv/bin/activate
pip install -r requirements.txt
```

PowerShell run command:

```powershell
$env:MODEL_PATH="../best.pt"
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

macOS/Linux run command:

```bash
MODEL_PATH=../best.pt uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Health check:

```text
http://localhost:8000/health
```

## Frontend Setup

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open:

```text
http://localhost:5173
```

The frontend defaults to `http://localhost:8000` for the API. Override with `frontend/.env`:

```text
VITE_API_URL=http://localhost:8000
```

## API Overview

- `GET /health`: backend/model status
- `POST /analyze`: image analysis JSON
- `POST /report`: PDF report
- `POST /ingredients/extract`: OCR product label ingredients
- `POST /ingredients/analyse`: analyze a confirmed ingredient list

## Upload Safety

The backend validates uploaded images before analysis:

- JPG/PNG only
- 20 MB maximum upload size
- 12 megapixel maximum image size
- Pillow decompression protection enabled
- Generic public errors with server-side logging for details
- Model inference runs behind a bounded threadpool gate so heavy work does not block FastAPI's event loop. Raise `INFERENCE_CONCURRENCY` only if the model runtime can safely handle parallel inference.

The frontend mirrors the same image checks before upload and routes analysis, PDF, and ingredient requests through `frontend/src/api.js`.

## Development Notes

- Keep generated folders out of source control: `venv/`, `frontend/node_modules/`, `frontend/dist/`, and `__pycache__/`.
- Run backend tests from the project root with:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s backend\tests -v
```

- Current tests cover upload validation, report threshold propagation, ingredient-list input validation, and inference offloading/concurrency limits.
- `utils/multiangle.py` and `utils/tracker.py` exist but are not fully wired into the current FastAPI/React flow.

## Disclaimer

AcneScope is for educational and research purposes only. It does not diagnose disease, replace clinical judgment, or prescribe treatment. Users should consult a qualified dermatologist for painful, cystic, scarring, worsening, or persistent acne.
