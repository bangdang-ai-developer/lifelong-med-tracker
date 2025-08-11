# Lifelong Medication & Antibiotic Stewardship Platform

A comprehensive platform for tracking medications, managing antibiotic stewardship, and generating doctor-ready reports.

## Features

- 📱 Medication tracking with AI-powered invoice/prescription scanning
- 🔬 Antibiotic stewardship monitoring and alerts
- 📊 Doctor-ready reports with QR codes
- 🤖 Safe drug Q&A with Vietnamese RAG system
- 🔒 Privacy-first with optional cloud sync

## Architecture

- **Backend**: FastAPI + PostgreSQL + pgvector
- **Frontend**: Next.js PWA + React Native (Expo)
- **AI**: Google Gemini Vision + Text
- **Deployment**: Railway

## Getting Started

### Backend Setup

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

## Testing

```bash
# Backend tests
cd backend && python -m pytest

# Frontend tests
cd frontend && npm test
```

## Deployment

Deploy to Railway using the provided configuration files.