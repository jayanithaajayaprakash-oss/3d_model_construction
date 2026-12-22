# Procedural 3D Flyover and Bridge Construction Generator

A Python-based computational geometry engine that converts structured
2D engineering data into three-dimensional bridge and flyover models.

The application supports Excel, CSV and JSON inputs, coordinate
transformations, procedural structural modelling, geometry validation
and GLB export without requiring Blender for model generation.

## Project Overview

Creating 3D infrastructure models manually from engineering dimensions
and survey coordinates is time-consuming and can introduce inconsistencies.

This project automates the process by interpreting structured engineering
data, calculating spatial coordinates and generating structural components
programmatically.

## Features

- Excel, CSV and JSON input processing
- Interactive command-line interface
- 2D to 3D coordinate transformation
- Procedural multi-span bridge generation
- Left and right carriageway selection
- Loop and ramp route selection
- Automated geometry validation
- Mesh integrity verification
- GLB export
- Coordinate extraction and reporting
- Separate demonstration and engineering review workflows
- Model comparison and change tracking

## Structural Components

- Piles
- Pile caps
- Piers
- Pier caps
- Abutments
- Pedestals
- Bearings
- I-girders
- Deck slabs
- Pavement
- Crash barriers
- Road markings

## System Architecture

```mermaid
flowchart TD
    A[Excel / CSV / JSON Input] --> B[Data Extraction]
    B --> C[Data Normalization]
    C --> D[Input Validation]
    D --> E{Execution Mode}
    E -->|Demo| F[Coordinate Engine]
    E -->|Engineering| G[Engineering Review]
    F --> H[Structural Assembly]
    H --> I[Topology Generation]
    I --> J[Geometry Validation]
    J --> K{Validation Result}
    K -->|Pass| L[GLB Export]
    K -->|Fail| M[Error Report]
    L --> N[2D and 3D Coordinates]
    L --> O[Blender Visualization]
    G --> P[Review Report]
```

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Core application development |
| NumPy | Numerical calculations |
| OpenPyXL | Excel processing |
| Trimesh | Mesh processing and validation |
| Shapely | Geometric operations |
| NetworkX | Mesh connectivity |
| Mapbox Earcut | Polygon triangulation |
| GLB | 3D model exchange |
| Blender | Optional visualization |

## Project Structure

```text
3d_model_construction/
├── config/
│   └── demo.json
├── docs/
├── inputs/
│   ├── example.csv
│   └── example.json
├── outputs/
├── src/
│   ├── main.py
│   ├── reader.py
│   ├── paths.py
│   ├── assembly.py
│   ├── topology.py
│   ├── vertices.py
│   ├── validation.py
│   ├── exchange.py
│   ├── export.py
│   ├── history.py
│   ├── tables.py
│   ├── workflows.py
│   └── units.py
├── tests/
├── requirements.txt
├── pyproject.toml
├── run.sh
└── README.md
```

## Installation

### Prerequisites

- Python 3.12
- Git
- Bash
- Blender (optional)

### Clone the repository

```bash
git clone https://github.com/jayanithaajayaprakash-oss/3d_model_construction.git
cd 3d_model_construction
```

### Generate a sample model

```bash
bash run.sh inputs/example.json
```

The launcher creates a virtual environment and installs dependencies
during the first execution.

### Run using CSV

```bash
bash run.sh inputs/example.csv
```

### Interactive execution

```bash
bash run.sh
```

Enter the path to an Excel, CSV or JSON file when prompted.
For this public version, provide an explicit file path because
the original master workbook is excluded.

### Engineering review

```bash
bash run.sh inputs/example.json --mode engineering
```

### Run input path tests

```bash
.venv/bin/python -I tests/path_checks.py
```

## Example Input

```json
{
  "supports": [
    {
      "id": "AB-W",
      "role": "abutment",
      "x_m": 1000,
      "y_m": 2000,
      "cap_top_z_m": 42
    },
    {
      "id": "B-04",
      "role": "pier",
      "x_m": 1030,
      "y_m": 2000,
      "cap_top_z_m": 42.6
    },
    {
      "id": "AB-E",
      "role": "abutment",
      "x_m": 1060,
      "y_m": 2001,
      "cap_top_z_m": 43
    }
  ]
}
```

See inputs/example.json for the complete sample input.

## Generated Outputs

| Output | Description |
|---|---|
| Flyover.glb | Generated 3D model |
| Coordinates.xlsx | Coordinate workbook |
| coordinates.json | Structured coordinate data |
| plan_2D.csv | Two-dimensional coordinates |
| vertices_3D.csv | Three-dimensional vertices |
| triangles.csv | Mesh face connectivity |
| components.json | Component information |
| validation_report.json | Validation results |
| summary.json | Execution summary |
| assumptions.json | Demonstration parameters |
| normalized.json | Normalized input |
| spans.csv | Span measurements |
| support_centres.csv | Support locations |

## Geometry Validation

The application checks:

- Watertight mesh geometry
- Consistent face winding
- Positive solid volume
- Volume agreement
- Bounding dimensions
- Rotation round-trip accuracy
- GLB export and re-import consistency
- Duplicate component identifiers

## Visualization

1. Open Blender.
2. Select File > Import > glTF 2.0.
3. Select the generated Flyover.glb file.
4. Use View > Frame All.
5. Enable Material Preview.

## Project Scope

This public repository contains the procedural generation application
and illustrative sample inputs.

The original engineering datasets and project-specific regression
fixtures are excluded.

Demonstration mode uses configurable assumptions for missing data.
Engineering mode produces a review report and withholds engineering
release.

Generated demonstration models require independent engineering
verification before any construction-related use.

## Future Enhancements

- Continuous horizontal and vertical alignment reconstruction
- Additional girder and foundation profiles
- Automated clash detection
- Quantity estimation
- IFC and BIM interoperability
- Web-based 3D visualization
- Fully drawing-driven engineering geometry

## Author

**Jayanithaa J**

Computer Science and Engineering  
Kumaraguru College of Technology
