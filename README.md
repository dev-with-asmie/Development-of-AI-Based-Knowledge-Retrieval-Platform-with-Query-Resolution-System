
# Nexus AI – AI-Based Knowledge Retrieval Platform with Query Resolution System

Nexus AI is an intelligent, document-based knowledge retrieval platform designed to help users find accurate information from uploaded documents through natural-language queries.

The platform combines semantic search, hybrid retrieval, multi-agent query processing, conversation memory, and evidence-based response generation to provide relevant answers with greater transparency and context awareness.

## Project Overview

Information is often distributed across multiple documents, making it difficult and time-consuming to locate relevant details. Traditional keyword-based search may fail to understand the meaning behind a query, while generic chatbots may generate answers without sufficient supporting evidence.

Nexus AI addresses these challenges by allowing users to upload documents, ask questions in natural language, and receive context-aware answers grounded in retrieved document content.

## Key Features

### 1. User Authentication
- User registration and login.
- Protected access to the application.
- User-specific document and conversation workflows.

### 2. Document Management
- Upload PDF, DOCX, TXT, and CSV documents.
- Extract and process document content.
- Maintain document history and uploaded document information.
- Clear document history through the document management interface.

### 3. Intelligent Document Retrieval
- Semantic search using Sentence Transformers.
- Hybrid retrieval combining keyword and vector-based matching.
- Document chunking and embedding generation.
- Vector storage and similarity search using Qdrant.
- Relevance-based retrieval of supporting passages.

### 4. Multi-Agent Query Resolution
The system uses multiple specialized agents to process user queries:

- **Query Understanding Agent:** Identifies the intent and type of the user's query.
- **Clarification Agent:** Detects ambiguous queries and requests additional information when required.
- **Retrieval Agent:** Retrieves relevant document passages.
- **Response Generation Agent:** Generates answers using retrieved evidence.
- **Orchestration Agent:** Coordinates the query-processing workflow.

Supported query categories include:
- Factual
- Procedural
- Comparative
- Ambiguous

### 5. Conversation Memory
- Maintains conversational context.
- Supports context-aware follow-up questions.
- Stores conversation-related information using SQLite.

### 6. Voice Interaction
- Voice input through the Web Speech API.
- Speech-to-text support for spoken queries.
- Text-to-speech functionality for reading responses aloud.

### 7. Retrieval Transparency
- Displays retrieved document passages.
- Shows supporting sources for generated responses.
- Provides retrieval relevance information and response confidence estimates.
- Helps users understand the evidence behind an answer.

### 8. Analytics and Knowledge Gap Detection
- Tracks query activity and response outcomes.
- Records query types, domains, confidence, and resolution information.
- Provides analytics overview and query-event information.
- Identifies frequently unanswered or low-confidence query themes.

### 9. Retrieval Evaluation
- Evaluates document retrieval using prepared evaluation questions.
- Reports Hit@1, Hit@3, and Hit@5.
- Supports assessment of retrieval performance across knowledge domains.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React 19 |
| Build Tool | Vite |
| Styling | Tailwind CSS |
| Icons | Lucide React |
| Backend | Python, FastAPI |
| Embedding Model | all-MiniLM-L6-v2 |
| Vector Database | Qdrant |
| Relational Database | SQLite |
| AI Response Generation | Google Gemini |
| Speech Recognition | Web Speech API |
| Text-to-Speech | Web Speech API |
| Deployment | Render |

## System Architecture

The application follows a frontend-backend architecture with a multi-agent retrieval pipeline.

```text
                 USER
                   |
                   v
             REACT FRONTEND
                   |
                   v
              FASTAPI BACKEND
                   |
                   v
          QUERY UNDERSTANDING
                   |
                   v
             CLARIFICATION
                   |
                   v
           RETRIEVAL AGENT
                   |
          +--------+--------+
          |                 |
          v                 v
     KEYWORD SEARCH    VECTOR SEARCH
                            |
                            v
                         QDRANT
          |                 |
          +--------+--------+
                   |
                   v
        RESPONSE GENERATION
                   |
                   v
          EVIDENCE-BASED ANSWER
                   |
                   v
              USER RESPONSE
```

SQLite supports application-related data such as conversation memory, analytics, and user information.

## Repository Structure

```text
Nexus AI - INFOSYS SPRINGBOARD/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   ├── services/
│   │   ├── routes/
│   │   └── ...
│   ├── data/
│   ├── qdrant_storage/
│   ├── uploads/
│   └── ...
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── Shell.jsx
│   │   ├── ChatPage.jsx
│   │   ├── Documents.jsx
│   │   └── ...
│   ├── package.json
│   └── ...
│
├── Dockerfile
├── .gitignore
└── README.md
```

## Project Development Milestones

### Milestone 1 – Foundation and Document Retrieval
- Established the backend and frontend structure.
- Implemented document ingestion and text extraction.
- Integrated the Sentence Transformer embedding model.
- Configured Qdrant for vector storage.
- Implemented the initial document retrieval pipeline.
- Evaluated retrieval performance using prepared questions.

### Milestone 2 – Multi-Agent Query Processing
- Introduced specialized agents for query understanding, retrieval, clarification, and response generation.
- Implemented orchestration of the query-processing workflow.
- Added query classification for factual, procedural, comparative, and ambiguous questions.
- Improved retrieval and response handling.

### Milestone 3 – Context-Aware Interaction
- Implemented conversation memory.
- Added clarification handling for ambiguous queries.
- Integrated voice input and text-to-speech.
- Improved structured information retrieval.
- Added retrieval transparency and supporting evidence display.

### Milestone 4 – Analytics and System Improvements
- Implemented query analytics using SQLite.
- Added analytics overview and query-event tracking.
- Introduced knowledge gap detection for unanswered and low-confidence queries.
- Added domain and query-related analytics.
- Improved document management and user interaction.
- Added retrieval evaluation and performance monitoring.

## Retrieval Evaluation

The retrieval evaluation module measures how effectively the system retrieves relevant document passages for a prepared set of evaluation questions.

The latest recorded evaluation result was:

| Metric | Result |
|---|---:|
| Evaluation Questions | 11 |
| Hit@1 | 100% |
| Hit@3 | 100% |
| Hit@5 | 100% |

The evaluation covered Academic, Networking, and IT Support knowledge domains.

**Note:** Hit@K measures whether a relevant result appears within the top K retrieved results. It evaluates retrieval performance on the prepared evaluation dataset and does not independently establish the correctness of every generated answer.

## Installation and Local Setup

### Prerequisites

- Python 3.10 or later
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/dev-with-asmie/Development-of-AI-Based-Knowledge-Retrieval-Platform-with-Query-Resolution-System.git
```

Navigate to the project directory:

```bash
cd "Nexus AI - INFOSYS SPRINGBOARD"
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the appropriate backend configuration location and add the required configuration.

Example:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.8-flash
```

Use your own valid API key. Never commit API keys or other secrets to GitHub.

### 4. Start the Backend

From the backend directory, run:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Backend API:

```text
http://127.0.0.1:8001
```

Interactive API documentation:

```text
http://127.0.0.1:8001/docs
```

### 5. Frontend Setup

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install the frontend dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Open the local frontend URL displayed by Vite, usually:

```text
http://localhost:5173
```

## API Overview

The FastAPI backend provides endpoints for the application's main operations.

| API Route | Purpose |
|---|---|
| `/auth/signup` | User registration |
| `/auth/login` | User login |
| `/documents/...` | Document management and processing |
| `/documents/analytics/overview` | Analytics overview |
| `/documents/analytics/events` | Query analytics events |
| `/documents/analytics/knowledge-gaps` | Knowledge gap information |
| `/documents/evaluation/retrieval` | Retrieval evaluation |

For the complete available API routes and request details, refer to the interactive FastAPI documentation at `/docs`.

## Database and Storage

Nexus AI uses different storage mechanisms for different responsibilities.

| Storage | Purpose |
|---|---|
| Qdrant | Document embeddings and vector retrieval |
| SQLite – Conversation Memory | Conversation context |
| SQLite – Query Analytics | Query events and analytics |
| SQLite – User Database | User-related information |
| Upload Directory | Uploaded source documents |

The Qdrant collection used for document retrieval is:

```text
knowledge_documents
```

The embedding model generates 384-dimensional vectors.

**Important:** Local Qdrant and SQLite files are part of the application's data storage. Back them up before deleting or resetting application data.

## Testing

The project includes testing and evaluation for important retrieval and query-processing functionality.

The previously recorded automated test baseline was:

```text
35 tests passed
```

External Gemini API-dependent testing was excluded from that baseline.

Retrieval evaluation is also available through the backend evaluation functionality.

Test results should be revalidated after subsequent code or dependency changes.

## Deployment

The frontend and backend have been configured as separate Render services.

**Frontend:**

https://nexusai-rdpc.onrender.com/

**Backend:**

https://nexusai-app-i7yf.onrender.com/

The application requires a working backend connection for authentication, document processing, retrieval, and other backend-dependent functionality.

Deployment availability and resource limits depend on the hosting environment.

## Current Scope and Future Enhancements

Potential areas for further development include:

- Improved scalability for larger document collections.
- More extensive evaluation across different knowledge domains.
- Enhanced authentication and user-management workflows.
- Improved retrieval accuracy and response evaluation.
- Additional document formats.
- More detailed analytics and visualization.
- Persistent and scalable cloud storage.
- Optimization for resource-constrained deployment environments.

## Project Documentation

This project was developed as part of the **Infosys Springboard 7.0 Internship – Batch 5**.

**Project Title:** Development of AI-Based Knowledge Retrieval Platform with Query Resolution System

**Project Code:** M-5-5

**Mentor:** Devender Pratap

## Repository

GitHub:

https://github.com/dev-with-asmie/Development-of-AI-Based-Knowledge-Retrieval-Platform-with-Query-Resolution-System

---

**Nexus AI – Making Document Knowledge Accessible Through Intelligent Retrieval.**
