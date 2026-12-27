# API Integration Status

This document tracks the integration status between the React + Vite frontend (`frontend/`) and the FastAPI + Supabase backend (`app/`).

| Feature | Frontend | Backend | Integration |
|---|---|---|---|
| Authentication | Completed | Completed (`POST /auth/register`, `POST /auth/login`, Supabase Auth password reset) | Connected (Live) |
| Patient Profile | Completed | Completed (`POST /patient/profile`, `GET /patient/profile`, `PUT /patient/profile`) | Connected (Live) |
| Prescription Reader | Completed | Completed (`GET /prescription/health`, `POST /prescription/upload`, `GET /prescription`, `GET /prescription/{id}`) | Connected (Live via Qwen2.5-VL) |
| Medicine Safety | Completed | Completed (`POST /medicine/extract`, `POST /medicine/safety-check`, `GET /medicine/reports`, `GET /medicine/reports/{report_id}`) | Connected (Live) |
| Medicine Reminders | Completed (UI + adherence chart) | Not Implemented | Preview Mock Only (Pending backend) |
| Doctor Dashboard | Completed (UI + consent banner) | Not Implemented | Preview Mock Only (Pending backend) |
| Caregiver Dashboard | Completed (UI + schedule view) | Not Implemented (`app/routers/caregiver.py` empty) | Preview Mock Only (Pending backend) |
| Health Records | Completed (Live profile + safety reports + ABDM/doc placeholders) | Partial (`/patient/profile` & `/medicine/reports` live; document upload & ABDM pending) | Partial (Profile & reports live; docs/ABDM pending) |
| AI Health Assistant | Completed (Chat + voice UI) | Not Implemented | Preview UI Only (Pending backend) |
| BHASHINI Multilingual | Completed (EN/HI/GU UI dictionary + service placeholder) | Not Implemented | UI Labels Live; BHASHINI API Pending |
