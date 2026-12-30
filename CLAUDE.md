# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Meepearl is a web application for controlling resin (MSLA) 3D printers remotely: those based on ChiTu controllers over a serial cable, and others over the network. It consists of a Python Flask backend and a React TypeScript frontend that communicate via REST APIs.

It is a tool of its own, built on Mariner 2 (`mariner3d/mariner`) and gone in another direction: never call it the new name of Mariner 2, nor its continuation. What is of use in the work done there is still taken in by merges. Say so early in what presents Meepearl, and never claim the work of Mariner nor of its community: what comes from there is said apart from what is added here, and the list of printers is theirs.

## Rules of this fork

- All that a user sees, types or finds on their computer is named Meepearl: the package, the command `meepearl`, the services, the folders, the settings. The Python module alone stays `mariner/`: every merge from Mariner 2 names its files and its imports by it. What Mariner does not have, such as the profiles of printers, goes under `meepearl/`. `mariner/tests/test_name.py` holds to it; `docs/contributing.rst` says how the work of the original is taken in.
- These change the most there: `mariner/printer.py`, `mariner/config.py`, `mariner/server/api.py`, `mariner/server/providers/`, `mariner/file_formats/` and `frontend/src/lib/api.ts`. Keep them close to the original: small additions, nothing moved, renamed or put in another layout.
- New routes, screens and tests go in new files. In a merge, keep the pages as they are here, and leave out what was removed here.
- The printer is spoken to through `mariner/server/printer_access.py` alone. What speaks to a printer over the network is in `mariner/server/links/`, one module for each protocol.
- Decide who may ask a new address, and write it in the table of `mariner/server/tests/test_routes.py`, which fails without it. Under `/api/` it is shut to who is not signed in, unless `auth._OPEN_PATHS` names it; elsewhere nothing asks for a password (`/uvtools/` is limited to the local network).
- Every text of the page is in `frontend/src/lib/i18n/en.ts` and `fr.ts`, and every page of the documentation in `docs/` and `docs/fr/`: tests compare them. What a user sees change is written in `CHANGELOG.md`, by hand.
- Nothing prints, moves or heats without a person having asked for it.

## Architecture

- **Backend (`mariner/`)**: Flask application with file format parsers for various 3D printer formats (CTB, CBDDLP, FDG, Photon)
  - `mariner/server/app.py`: Main Flask application with WhiteNoise for static file serving
  - `mariner/server/api.py`: REST API endpoints for printer control and file management
  - `mariner/file_formats/`: Parsers for different printer file formats, including encrypted CTB files
  - `mariner/printer.py`: Printer communication interface
- **Frontend (`frontend/`)**: React/TypeScript SPA built with Vite
  - `frontend/src/lib/api.ts`: API client with TypeScript interfaces for backend communication
  - `frontend/src/pages/`: Page components (Index dashboard, Files manager)
  - `frontend/src/components/`: React components for print status, controls, file details, and UI
  - Tailwind CSS + shadcn/ui for styling, React Router for navigation, React Query for data fetching

## Development Commands

### Python Backend
```bash
# Install dependencies
poetry install

# Run the server
poetry run meepearl

# Run tests
poetry run green

# Code formatting
poetry run black .

# Linting
poetry run flake8

# Type checking
poetry run pyre check
```

### Frontend
```bash
cd frontend/

# Install dependencies
npm install

# Development server (runs on :3000, proxies /api to Flask on :5050)
npm run dev

# Build for production
npm run build

# Run tests
npm test

# Linting
npm run lint
```

## Key Technical Details

- Python backend uses Poetry for dependency management (Python ^3.11)
- Frontend uses npm with Vite, Vitest for testing
- File format encryption/decryption handled in `mariner/file_formats/cipher.py` and `ctb_encrypted.py`
- Flask app serves frontend static files via WhiteNoise middleware
- CSRF protection enabled via Flask-WTF
- Printer communication via pyserial for ChiTu-based controllers

## Supported File Formats

The application can parse and preview multiple 3D printer file formats:
- `.ctb` (including encrypted variants)
- `.cbddlp`
- `.fdg`
- `.photon`

Each format has dedicated parser modules in `mariner/file_formats/` with corresponding test files.
