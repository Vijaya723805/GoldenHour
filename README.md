
<div align="center">

# 🛡️ GoldenHour

### AI-Powered UPI Fraud Reporting & Emergency Assistance Platform

**ACT FAST. STAY INFORMED. RESPOND SMART.**

An intelligent fraud-response platform that helps UPI fraud victims organize evidence, extract transaction details using AI, receive multilingual emergency guidance, prepare complaint documents, and track their response journey.

<br/>

<a href="https://golden-hour-two-smoky.vercel.app/">
  <img src="https://img.shields.io/badge/🚀_LIVE_DEMO-EXPLORE_GOLDENHOUR-7455E8?style=for-the-badge&logo=vercel&logoColor=white" alt="Live Demo"/>
</a>
<a href="https://github.com/Vijaya723805/GoldenHour">
  <img src="https://img.shields.io/badge/GITHUB-VIEW_SOURCE_CODE-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"/>
</a>

<br/><br/>

![Next.js](https://img.shields.io/badge/Next.js-14-000000?style=flat-square&logo=next.js)
![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi)
![Claude AI](https://img.shields.io/badge/Claude_AI-7C3AED?style=flat-square)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=flat-square&logo=tailwind-css)
![Supabase](https://img.shields.io/badge/Supabase-3ECF8E?style=flat-square&logo=supabase)

<br/>

**🌐 English | తెలుగు | हिन्दी**

</div>

---

## 📑 Table of Contents

| Project Overview | Documentation |
|---|---|
| [🌟 About the Project](#-about-the-project) | [🏗️ System Architecture](#️-system-architecture) |
| [🚀 Key Features](#-key-features) | [🛠️ Technology Stack](#️-technology-stack) |
| [🖥️ Application Preview](#️-application-preview) | [📁 Project Structure](#-project-structure) |
| [⚙️ Installation and Setup](#️-installation-and-setup) | [🔐 Environment Configuration](#-environment-configuration) |
| [📖 API Documentation](#-api-documentation) | [🎬 Judge Demo Guide](#-judge-demo-guide) |
| [🧪 Testing and Evaluation](#-testing-and-evaluation) | [🎨 UI/UX and Accessibility](#-uiux-and-accessibility) |
| [🔒 Security and Responsible AI](#-security-and-responsible-ai) | [⚠️ Known Limitations](#️-known-limitations) |
| [🔮 Future Enhancements](#-future-enhancements) | [👩‍💻 Team and Contributors](#-team-and-contributors) |
| [🙏 Acknowledgements](#-acknowledgements) | [📄 License](#-license) |

---

## 🌟 About the Project

Digital payment fraud can happen within seconds. After an unauthorized transaction, victims often face confusion, scattered evidence, and uncertainty about the next steps.

**GoldenHour** is an AI-powered fintech cybersecurity platform designed to support victims during the critical first two hours following an unauthorized UPI debit.

It brings evidence collection, AI extraction, verification, multilingual assistance, complaint preparation, and emergency case tracking into one unified platform.

### 🎯 Our Mission

To make digital fraud response more organized, accessible, and understandable through AI-powered assistance and structured evidence management.

### 💡 The Problem We Address

- 📄 Fraud evidence is scattered across screenshots, SMS messages, bank statements, and chats.
- ⏳ Manually identifying transaction details takes valuable time.
- 🌐 Language barriers make emergency instructions difficult to understand.
- 📝 Preparing formal complaints can be confusing.
- 📊 Tracking complaint references and follow-up actions is challenging.

### ✨ Our Approach

GoldenHour provides a guided workflow that helps users:

1. Collect and organize fraud-related evidence.
2. Extract transaction information using AI and OCR.
3. Verify extracted details across documents.
4. Receive emergency guidance in their preferred language.
5. Generate structured complaint documents.
6. Track important actions and reference numbers.

---

## 🚀 Key Features

<details>
<summary><b>1. 👤 Authentication & Emergency Dashboard</b></summary>

- Citizen registration, login, and logout.
- One-click Demo Login for judges and testers.
- Local in-memory fallback for demonstration.
- English, Telugu, and Hindi interface.
- Dashboard metric cards.
- Golden Hour countdown indicator.
- Global Senior Citizen Mode.

</details>

<details>
<summary><b>2. 📂 Fraud Evidence Collection</b></summary>

- Drag-and-drop evidence upload.
- Screenshot and bank PDF support.
- Maximum file size of 15 MB.
- Evidence categories:
  - `UPI_RECEIPT`
  - `BANK_STATEMENT`
  - `SMS_ALERT`
  - `WHATSAPP_CHAT`
  - `OTHER`
- Multi-file preview.
- Private evidence storage isolation.

</details>

<details>
<summary><b>3. 🤖 AI-Powered Evidence Extraction</b></summary>

**Technologies:** Claude 3.5 Sonnet Vision + RapidOCR + ONNX Runtime.

Extracts:

- UTR / transaction reference.
- Transaction amount.
- Date and time.
- Sender account information.
- Beneficiary VPA.
- Bank details.
- Sender phone numbers.
- SMS headers and conversation timestamps.
- Suspicious payment instructions.

**Anti-Hallucination Safeguards**

- Missing fields are returned as `null`.
- Raw OCR transcripts are preserved.
- Field confidence: `HIGH`, `MEDIUM`, `LOW`, `NOT_FOUND`.
- Victim and beneficiary details are distinguished.
- Conflicting transaction information is flagged.

</details>

<details>
<summary><b>4. 🔍 Smart Evidence Verification</b></summary>

- Cross-document parameter reconciliation.
- Multi-factor consistency checks.
- Human-in-the-loop review.
- Inline corrections.
- Verification audit timestamp.
- Completeness and evidence-quality scoring.
- Sensitive credential sanitization.

</details>

<details>
<summary><b>5. 💬 Multilingual AI Emergency Assistant</b></summary>

**Supported Languages**

- English
- తెలుగు (Telugu)
- हिन्दी (Hindi)

**Capabilities**

- Context-aware AI conversations.
- Topic-aware quick action suggestions.
- Contextual follow-up questions.
- Step-by-step 1930 helpline guidance.
- Banking and RBI-related guidance.
- Simplified explanations through Senior Citizen Mode.
- OTP and UPI PIN interception and redaction safeguards.

</details>

<details>
<summary><b>6. 📝 AI Fraud Complaint Generation</b></summary>

Generates four structured documents:

| Document | Purpose |
|---|---|
| Bank Fraud Dispute Letter | Report unauthorized transactions |
| Freeze / Lien Requisition | Prepare a request for urgent bank action |
| 1930 Speaking Script | Help explain the incident to the helpline |
| Cybercrime Complaint Dossier | Organize details for the official portal |

**PDF Features**

- ReportLab-based PDF generation.
- Page numbering.
- Case metadata tables.
- Missing-information callouts.
- Statutory disclaimers.
- Logged-in victim profile details.
- Downloadable PDF documents.

</details>

<details>
<summary><b>7. 🚨 Emergency Response & Case Tracking</b></summary>

**Three Prioritized Action Stages**

| Priority | Suggested Actions |
|---|---|
| Within 10 Minutes | Contact 1930, alert the bank, preserve evidence |
| Within 1 Hour | Complete reporting and save acknowledgement details |
| Within 24 Hours | Follow up with the bank and monitor case status |

**Additional Features**

- Interactive emergency checklist.
- Case and transaction tracking.
- NCRP, bank dispute, and FIR reference fields.
- Follow-up status updates.
- Timestamped activity notes.
- Chronological action timeline.
- Complaint PDF downloads.
- Official reporting links.

</details>

---

## 🖥️ Application Preview

Explore the different modules and features of GoldenHour through the screenshots below.

<div align="center">

<table>
<tr>
<td align="center" width="50%">
<img src="docs/screenshots/01-goldenhour-dashboard.png" width="100%" alt="GoldenHour Dashboard"/>
<br/><b>1. GoldenHour Dashboard</b>
</td>
<td align="center" width="50%">
<img src="docs/screenshots/02-evidence-upload.png" width="100%" alt="Evidence Upload"/>
<br/><b>2. Evidence Upload</b>
</td>
</tr>

<tr>
<td align="center" width="50%">
<img src="docs/screenshots/03-ai-assistant.png" width="100%" alt="AI Assistant"/>
<br/><b>3. AI Emergency Assistant</b>
</td>
<td align="center" width="50%">
<img src="docs/screenshots/04-ai-assistant-telugu.png" width="100%" alt="Telugu AI Assistant"/>
<br/><b>4. Telugu AI Assistant</b>
</td>
</tr>

<tr>
<td align="center" width="50%">
<img src="docs/screenshots/05-complaint-generation.png" width="100%" alt="Complaint Generation"/>
<br/><b>5. Complaint Generation</b>
</td>
<td align="center" width="50%">
<img src="docs/screenshots/06-ai-evidence-extraction.png" width="100%" alt="AI Evidence Extraction"/>
<br/><b>6. AI Evidence Extraction</b>
</td>
</tr>

<tr>
<td colspan="2" align="center">
<img src="docs/screenshots/07-goldenhour-interface.png" width="75%" alt="GoldenHour Application Interface"/>
<br/><b>7. GoldenHour Application Interface</b>
</td>
</tr>
</table>

</div>

---

## 🏗️ System Architecture

GoldenHour follows a frontend-backend architecture connecting AI services, evidence processing, and database persistence.

```mermaid
flowchart TD
    U["👤 User"] --> FE["Next.js + React Frontend"]
    FE --> API["FastAPI Backend"]

    API --> AUTH["Authentication & Case Management"]
    API --> EV["Evidence Collection"]

    EV --> OCR["RapidOCR + ONNX Runtime"]
    OCR --> AI["Claude Vision"]
    AI --> EX["Structured Extraction"]

    EX --> VER["Evidence Verification"]

    VER --> ASSIST["Multilingual AI Assistant"]
    VER --> PDF["Complaint PDF Generation"]

    ASSIST --> TRACK["Emergency Tracking"]
    PDF --> TRACK

    AUTH --> DB["Supabase PostgreSQL"]
    EV --> STORE["Private Evidence Storage"]
    TRACK --> DB
```

### 🔄 End-to-End Workflow

```mermaid
flowchart TD
    A["Login / Demo Login"] --> B["Create Fraud Case"]
    B --> C["Upload Evidence"]
    C --> D["AI Extraction"]
    D --> E["Review Extracted Details"]
    E --> F["Cross-Evidence Verification"]
    F --> G["AI Emergency Guidance"]
    G --> H["Generate Complaint Documents"]
    H --> I["Download PDFs"]
    I --> J["Emergency Checklist & Tracking"]
```

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 14, React 18 |
| Programming Language | TypeScript, Python |
| Styling | Tailwind CSS |
| Backend Framework | FastAPI |
| API Validation | Pydantic |
| AI / Vision | Anthropic Claude 3.5 Sonnet |
| OCR | RapidOCR, ONNX Runtime |
| PDF Generation | ReportLab |
| Database | Supabase PostgreSQL |
| Local Persistence | JSON fallback |
| State Management | React Context API |
| Development Tools | Git, GitHub, VS Code |

---

## 📁 Project Structure

```text
GoldenHour/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       └── endpoints/
│   │   ├── services/
│   │   ├── schemas/
│   │   └── core/
│   ├── main.py
│   ├── requirements.txt
│   └── uploads/
│
├── frontend/
│   └── src/
│       ├── app/
│       │   └── dashboard/
│       ├── components/
│       │   └── dashboard/
│       ├── context/
│       └── lib/
│
├── demo_evidence/
│
├── docs/
│   └── screenshots/
│       ├── 01-goldenhour-dashboard.png
│       ├── 02-evidence-upload.png
│       ├── 03-ai-assistant.png
│       ├── 04-ai-assistant-telugu.png
│       ├── 05-complaint-generation.png
│       ├── 06-ai-evidence-extraction.png
│       └── 07-goldenhour-interface.png
│
├── supabase/
│   └── migrations/
│
├── start.ps1
├── start.sh
├── docker-compose.yml
└── README.md
```

---

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.10+ (tested with Python 3.12).
- Node.js 18+.
- npm.
- Git.
- Optional: Docker Desktop.

### Step 1 — Clone the Repository

```bash
git clone https://github.com/Vijaya723805/GoldenHour.git
cd GoldenHour
```

### Step 2 — Start the Application

**Windows PowerShell**

```powershell
.\start.ps1
```

**Linux / macOS**

```bash
chmod +x start.sh
./start.sh
```

**Docker Compose**

```bash
docker compose up --build
```

### Step 3 — Manual Backend Setup

```powershell
cd backend

python -m venv venv

.\venv\Scripts\Activate.ps1

pip install -r requirements.txt

uvicorn main:app --host 0.0.0.0 --port 8001 --reload --reload-dir app
```

For Linux / macOS:

```bash
source venv/bin/activate
```

### Step 4 — Manual Frontend Setup

Open another terminal:

```powershell
cd frontend

npm install

npm run dev -- -H 127.0.0.1
```

### Local Application URLs

| Service | URL |
|---|---|
| Frontend | http://127.0.0.1:3000 |
| Backend | http://localhost:8001 |
| API Base | http://localhost:8001/api/v1 |
| Swagger UI | http://localhost:8001/api/v1/docs |
| ReDoc | http://localhost:8001/api/v1/redoc |

---

## 🔐 Environment Configuration

### Backend — `backend/.env`

| Variable | Default / Requirement | Description |
|---|---|---|
| `ENVIRONMENT` | `development` | Application mode |
| `DEBUG` | `True` | Debug mode |
| `ANTHROPIC_API_KEY` | Optional | Claude API key |
| `ANTHROPIC_MODEL` | `claude-3-5-sonnet-20241022` | AI model |
| `SUPABASE_URL` | Optional | Supabase project URL |
| `SUPABASE_KEY` | Optional | Supabase anon key |
| `SUPABASE_SERVICE_ROLE_KEY` | Required for cloud case writes | Server-side database key |
| `SUPABASE_BUCKET_EVIDENCE` | `evidence-vault` | Evidence storage bucket |
| `MAX_UPLOAD_SIZE_MB` | `15` | Upload size limit |
| `UPLOAD_DIR` | `uploads` | Local evidence directory |
| `SUPABASE_ACCESS_TOKEN` | Optional | Migration access token |
| `SUPABASE_DB_URL` | Optional | PostgreSQL connection |
| `AUTO_APPLY_MIGRATIONS` | `False` | Migration setting |
| `RATE_LIMIT_ENABLED` | `True` | Rate limiting |
| `RATE_LIMIT_LOGIN_MAX` | `10` | Login limit per 60-second window |

Additional rate limits:

- `RATE_LIMIT_UPLOAD_MAX=20`
- `RATE_LIMIT_EXTRACTION_MAX=20`
- `RATE_LIMIT_COMPLAINT_MAX=15`

### Frontend — `frontend/.env.local`

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8001/api/v1` | Backend URL |
| `NEXT_PUBLIC_APP_NAME` | `GoldenHour` | App name |
| `NEXT_PUBLIC_SUPABASE_URL` | Optional | Supabase URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Optional | Supabase anon key |
| `NEXT_PUBLIC_CYBER_HELPLINE` | `1930` | Cybercrime helpline |

**Security:** Never expose private API keys, database credentials, or the Supabase service-role key in frontend environment variables or public repositories.

### Database Migrations

SQL migrations are maintained in:

```text
supabase/migrations/
```

Check migration status:

```powershell
cd backend

.\venv\Scripts\python.exe scripts\migrate_supabase.py status
```

Preview pending migrations:

```powershell
.\venv\Scripts\python.exe scripts\migrate_supabase.py apply --dry-run
```

Apply migrations:

```powershell
.\venv\Scripts\python.exe scripts\migrate_supabase.py apply
```

Migration commands require the appropriate server-side Supabase credentials.

---

## 📖 API Documentation

**Base URL**

```text
http://localhost:8001/api/v1
```

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register citizen |
| POST | `/auth/login` | Authenticate user |
| GET | `/auth/me` | Get user profile |
| PUT | `/auth/profile` | Update profile |

### Cases & Evidence

| Method | Endpoint | Description |
|---|---|---|
| GET | `/dashboard/stats` | Dashboard statistics |
| GET | `/cases` | List fraud cases |
| POST | `/cases` | Create fraud case |
| GET | `/cases/{case_id}` | Retrieve case |
| POST | `/cases/{case_id}/evidence` | Upload evidence |
| GET | `/cases/{case_id}/evidence` | List evidence |
| DELETE | `/cases/{case_id}/evidence/{evidence_id}` | Delete evidence |

### AI Extraction

| Method | Endpoint | Description |
|---|---|---|
| POST | `/extraction/cases/{case_id}/evidence/{evidence_id}/extract` | Extract information |
| GET | `/extraction/cases/{case_id}/evidence/{evidence_id}/extraction` | Get extraction |
| GET | `/extraction/cases/{case_id}/extractions` | List extractions |
| POST | `/extraction/cases/{case_id}/evidence/{evidence_id}/verify` | Verify extraction |

### Smart Verification

| Method | Endpoint | Description |
|---|---|---|
| GET | `/verification/cases/{case_id}` | Get verification report |
| POST | `/verification/cases/{case_id}/verify` | Run verification |
| POST | `/verification/cases/{case_id}/confirm` | Confirm parameters |

### AI Assistant

| Method | Endpoint | Description |
|---|---|---|
| POST | `/assistant/chat` | Multilingual chatbot |
| GET | `/assistant/topics` | Guidance topics |
| GET | `/assistant/context-preview/{case_id}` | Case context preview |

### Complaint Generation

| Method | Endpoint | Description |
|---|---|---|
| POST | `/complaints/cases/{case_id}/generate` | Generate complaints |
| GET | `/complaints/cases/{case_id}` | Retrieve complaint bundle |
| PUT | `/complaints/cases/{case_id}/{doc_type}` | Edit complaint |
| GET | `/complaints/cases/{case_id}/{doc_type}/pdf` | Download PDF |

### Emergency Tracking

| Method | Endpoint | Description |
|---|---|---|
| GET | `/tracking/cases/{case_id}` | Retrieve tracking |
| GET | `/tracking/cases/{case_id}/dashboard` | Emergency dashboard |
| PUT | `/tracking/cases/{case_id}/reference-numbers` | Update references |
| PUT | `/tracking/cases/{case_id}/status` | Update status |
| POST | `/tracking/cases/{case_id}/notes` | Add activity note |
| POST | `/tracking/cases/{case_id}/checklist/{item_id}/toggle` | Update checklist |
| GET | `/tracking/official-links` | Official reporting links |

For the full interactive API specification, start the backend and open:

**[Open Local Swagger API Documentation](http://localhost:8001/api/v1/docs)**

---

## 🎬 Judge Demo Guide

Use this workflow to demonstrate the complete project during evaluation.

| Step | Module | What to Demonstrate |
|---|---|---|
| 1 | Dashboard | Demo login, languages, Senior Citizen Mode |
| 2 | Evidence Collection | Upload receipt, SMS, and WhatsApp evidence |
| 3 | AI Extraction | Show extracted UTR, amount, and beneficiary details |
| 4 | Verification | Show cross-evidence checks and corrections |
| 5 | AI Assistant | Ask a UPI fraud question in different languages |
| 6 | Complaint Studio | Generate and download the four PDF documents |
| 7 | Emergency Tracking | Show checklist, references, and activity timeline |

### Demo Evidence

Sample files are available in:

```text
demo_evidence/
```

| File | Category |
|---|---|
| `1_upi_transaction_receipt.png` | `UPI_RECEIPT` |
| `2_sms_phishing_threat.png` | `SMS_ALERT` |
| `3_whatsapp_conversation_qr_scam.png` | `WHATSAPP_CHAT` |

Example demonstration transaction:

- Amount: ₹24,500
- Bank: State Bank of India

The sample transaction is fictional and intended for testing.

### Suggested AI Assistant Demo Questions

**English**

`What should I do after an unauthorized UPI transaction?`

**Telugu**

`నా UPI ఖాతా నుండి అనధికారికంగా డబ్బులు డెబిట్ అయితే నేను ఏమి చేయాలి?`

**Hindi**

`अगर मेरे UPI खाते से बिना अनुमति पैसे कट गए हैं, तो मुझे क्या करना चाहिए?`

---

## 🧪 Testing and Evaluation

### Backend Security Tests

```powershell
cd backend

.\venv\Scripts\python.exe -m unittest test_r4_security.py -v
```

### Backend NFR and Integration Tests

```powershell
.\venv\Scripts\python.exe -m unittest test_r5_nfr.py -v
```

### Run Both Suites

```powershell
.\venv\Scripts\python.exe -m unittest test_r4_security.py test_r5_nfr.py -v
```

### OCR Evaluation

```powershell
.\venv\Scripts\python.exe evaluation\evaluate_realistic.py
```

The evaluation script is designed for an 80-screenshot OCR and extracted-field accuracy benchmark.

**Important:** Add measured accuracy, precision, recall, F1-score, and other results only after running the evaluation and verifying the output.

### Frontend TypeScript Check

Run from the frontend directory:

```powershell
.\node_modules\.bin\tsc.cmd --noEmit
```

---

## 🎨 UI/UX and Accessibility

### Colour Palette

| Colour | Hex Code | Usage |
|---|---|---|
| Deep Navy | `#101629` | Primary background |
| Purple | `#7455E8` | Main brand colour |
| Gold | `#E5B85C` | Emergency highlights |
| White | `#FFFFFF` | Typography |
| Light Background | `#F5F6FA` | Content surfaces |

### Accessibility Features

- English, Telugu, and Hindi interface.
- Senior Citizen Mode.
- Larger fonts and interactive touch targets.
- Improved contrast.
- Voice output using the Web Speech API.
- Five-step first-time onboarding.
- Keyboard focus indicators.
- Responsive layouts for mobile, tablet, and desktop.
- 360px mobile layout support.
- WCAG AA contrast targets.

---

## 🔒 Security and Responsible AI

GoldenHour follows a user-safety-first approach.

1. **Zero-Credential Policy:** The platform does not ask users to share UPI PINs, passwords, or OTPs.
2. **Credential Redaction:** Detected sensitive values are redacted in supported stored representations.
3. **Private Evidence Storage:** Evidence is maintained in private storage locations.
4. **Victim Data Isolation:** Case access is scoped to the authenticated user.
5. **Server-Side Secrets:** Sensitive credentials remain on the backend.
6. **Audit Trail:** Important case and verification actions can be reviewed.
7. **Rate Limiting:** Request limits help reduce repeated requests.
8. **Responsible AI:** Missing information is not intentionally fabricated; uncertain information is marked for review.
9. **No False Claims:** The application does not claim a complaint was submitted, funds were recovered, or an account was frozen unless the appropriate action is confirmed.

### Official Emergency Resources

- [National Cybercrime Portal](https://cybercrime.gov.in/)
- Cybercrime Helpline: **1930**

**Disclaimer:** GoldenHour provides guidance and complaint-preparation assistance. Official reporting, bank action, account freezing, and fund recovery must be handled through authorized institutions.

---

## ⚠️ Known Limitations

- Authentication tokens use an in-memory demo store and are cleared after a backend restart.
- RapidOCR currently uses CPU-based ONNX inference.
- The platform cannot automatically freeze third-party bank accounts.
- Local JSON storage is available as a fallback when Supabase is not configured.
- Live Claude Vision functionality requires a valid Anthropic API key.

---

## 🔮 Future Enhancements

- Advanced fraud-pattern detection.
- Support for additional Indian languages.
- Improved OCR for low-quality documents.
- Expanded bank integration workflows.
- Enhanced fraud analytics and reporting.
- Production-scale authentication and session management.
- More accessibility improvements.
- Additional case-status notifications.

---

## 👩‍💻 Team and Contributors

GoldenHour was developed as a collaborative hackathon project.

### Project Repository

**Repository:** [Vijaya723805/GoldenHour](https://github.com/Vijaya723805/GoldenHour)

### Meet the Team

| S.No. | Team Member | Role | GitHub Profile |
|---|---|---|---|
| 1 | E. Pragnya Sree | Project Lead / Backend Development | [GitHub](https://github.com/pragnyasree21-iij) |
| 2 | D. Gayathri | Frontend Development | [GitHub](https://github.com/gayathrid06?shem=aimgspe,)|
| 3 | G. Vijaya | AI / ML Integration | [GitHub](https://github.com/Vijaya723805) |
| 4 | P. Tapasya Valli | Testing / Documentation | [GitHub](https://github.com/TapasyaValli) |
| 5 | Y. Poornitha | Testing / Documentation | [GitHub](https://github.com/Poornitha2023) |
| 6 | P. Venkati | Testing / Documentation | [GitHub](https://github.com/Venkatipaila7306) |

*Update the roles to reflect each member's actual contributions.*

---

## 🙏 Acknowledgements

We acknowledge the tools, frameworks, and services that helped us build GoldenHour:

- [Anthropic](https://www.anthropic.com/) — Claude AI.
- [Next.js](https://nextjs.org/) — Frontend framework.
- [React](https://react.dev/) — User interface.
- [FastAPI](https://fastapi.tiangolo.com/) — Backend framework.
- [RapidOCR](https://github.com/RapidAI/RapidOCR) — OCR processing.
- [Supabase](https://supabase.com/) — Database and storage.
- [Tailwind CSS](https://tailwindcss.com/) — Styling.
- [ReportLab](https://www.reportlab.com/) — PDF generation.

---

## 📄 License

**License status: Not specified in this README.**

Before publishing an open-source license, the project contributors should agree on the terms.

If the team chooses MIT, add the complete MIT license text in a root-level file named `LICENSE`, and then update this section to:

`This project is licensed under the MIT License. See the LICENSE file for details.`

Do not use that statement until the actual license file has been added and approved by the relevant copyright holders.

---

<div align="center">

# 🛡️ GoldenHour

### Every Second Matters. Every Action Counts.

**Making digital fraud response more organized through AI-powered assistance.**

<br/>

<a href="https://golden-hour-two-smoky.vercel.app/">
  <img src="https://img.shields.io/badge/🚀_TRY_GOLDENHOUR-7455E8?style=for-the-badge" alt="Try GoldenHour"/>
</a>

<br/><br/>

**[Live Application](https://golden-hour-two-smoky.vercel.app/) · [GitHub Repository](https://github.com/Vijaya723805/GoldenHour)**

*Built with ❤️ for safer digital payments.*

</div>
