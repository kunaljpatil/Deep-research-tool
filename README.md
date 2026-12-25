# Deep Research Agent 🔍

An AI-powered research assistant that takes a topic, searches the web, gathers information from multiple sources, and turns it into a structured research report.

Instead of manually opening multiple websites, reading articles, and organizing information, this tool automates much of the research process using AI agents.

The goal is simple: make online research faster, more organized, and easier to understand.

## 🚀 Live Demo

**[Try Deep Research Agent](https://deep-research-tool.onrender.com/)**

---

## 📌 What Does This Project Do?

You enter a research topic, and the system takes care of the research workflow.

It uses AI agents and web search tools to:

- Understand the given research topic.
- Break the topic into relevant search queries.
- Search for information across multiple web sources.
- Extract useful information from relevant web pages.
- Organize findings into a structured research report.
- Include source references to support the findings.
- Review the generated report and suggest improvements.

The result is a readable report containing an introduction, key findings, conclusion, and relevant source URLs.

## ⚙️ How It Works

The application follows a multi-step AI research workflow.

1. **Topic Input:** The user enters a topic they want to research.
2. **Research Planning:** The AI breaks the topic into smaller research areas and generates targeted search queries.
3. **Web Search:** Tavily searches the web to discover relevant information and sources.
4. **Content Extraction:** Relevant web pages are scraped using aiohttp and BeautifulSoup.
5. **Information Processing:** The collected information is organized into useful research findings.
6. **Report Generation:** Google Gemini generates a structured report based on the gathered research.
7. **Report Evaluation:** A critic agent reviews the report, evaluates its quality, and identifies areas for improvement.

Finally, the user receives a structured research report with relevant references.

## 🏗️ System Architecture

The project uses a multi-agent architecture where different components handle different research responsibilities.

| Component | Responsibility |
|---|---|
| Planner Agent | Breaks down research topics |
| Search Agent | Finds relevant web sources |
| Scraping Service | Extracts webpage content |
| Evidence Extraction | Organizes collected information |
| Writer Agent | Generates research reports |
| Critic Agent | Reviews report quality |
| Evaluation Module | Measures research and retrieval quality |

The backend also supports asynchronous research execution, progress streaming, and report storage.

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Backend | FastAPI |
| AI / LLM | Google Gemini |
| Agent Framework | LangChain |
| Web Search | Tavily API |
| Web Scraping | aiohttp, BeautifulSoup |
| Database | PostgreSQL, SQLite |
| ORM | SQLAlchemy |
| Data Validation | Pydantic |
| Frontend | HTML, CSS, JavaScript |
| Deployment | Render |
| Containerization | Docker |

## ✨ Key Features

- **Multi-Agent Research:** Separate agents handle planning, searching, writing, and reviewing.
- **Multi-Source Search:** Collects information from multiple web sources.
- **Automated Web Scraping:** Extracts relevant content from discovered URLs.
- **Structured Reports:** Generates organized reports with key findings and conclusions.
- **Source References:** Includes relevant URLs and citation references in research reports.
- **AI-Based Review:** Evaluates generated reports and identifies areas for improvement.
- **Asynchronous Processing:** Runs research tasks in the background.
- **Progress Tracking:** Supports real-time progress updates through Server-Sent Events (SSE).
- **Research History:** Stores research jobs and their associated results.
- **API Support:** Provides endpoints for research, reports, sources, and evaluation.

## 📂 Project Structure

```text
Deep-research-tool/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── evaluation/
│   │   ├── schemas/
│   │   └── services/
│   │
│   └── tests/
│
├── agents.py
├── tools.py
├── pipeline.py
│
├── index.html
├── app.js
├── styles.css
│
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── pyproject.toml
├── .env.example
└── README.md
```

## 🔧 Installation and Setup

Follow these steps to run the project locally.

### 1. Clone the Repository

```bash
git clone https://github.com/kunaljpatil/Deep-research-tool.git

cd Deep-research-tool
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment:

**Windows:**
```bash
.venv\Scripts\activate
```

**Linux / macOS:**
```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root and add your API credentials.

```env
GEMINI_API_KEY=your_gemini_api_key
TAVILY_API_KEY=your_tavily_api_key
```

You can obtain the API credentials from:

- Google Gemini: https://aistudio.google.com/
- Tavily: https://tavily.com/

### 5. Run the Application

Start the FastAPI backend:

```bash
uvicorn backend.app.main:app --reload --port 8000
```

Open the application API documentation:

http://localhost:8000/docs

### 6. Run with Docker

If you prefer Docker, use:

```bash
docker compose up --build
```

## 🔗 API Endpoints

The backend exposes the following REST API endpoints:

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Check API and database health |
| POST | `/api/research` | Start a research task |
| GET | `/api/research` | Retrieve research history |
| GET | `/api/research/{research_id}` | Get research status |
| GET | `/api/research/{research_id}/stream` | Stream research progress |
| POST | `/api/research/{research_id}/cancel` | Cancel a research task |
| GET | `/api/research/{research_id}/report` | Retrieve the final report |
| GET | `/api/research/{research_id}/sources` | Retrieve research sources |
| GET | `/api/research/{research_id}/evaluation` | Retrieve evaluation results |

## 🧪 Testing

Run the backend test suite using:

```bash
pytest backend/tests -v
```

## 🎯 What I Learned

Building this project helped me understand how different AI components can work together to solve a practical problem.

Some of the important concepts I explored include:

- Building AI agents using LangChain.
- Integrating Google Gemini with Python applications.
- Working with web search APIs and web scraping.
- Designing multi-step AI workflows.
- Developing REST APIs using FastAPI.
- Managing asynchronous tasks and streaming progress.
- Working with SQLAlchemy and relational databases.
- Generating and evaluating AI-based research reports.
- Deploying an AI application using Render and Docker.

## 🔮 Future Improvements

Some areas that could make the project even better:

- Improve source credibility and evidence verification.
- Add support for exporting reports as PDF.
- Introduce more advanced research evaluation metrics.
- Improve handling of inaccessible or poorly structured web pages.
- Add more control over research depth and report customization.

## 👨‍💻 Author

**Kunal J. Patil**

- GitHub: https://github.com/kunaljpatil
- Project Repository: https://github.com/kunaljpatil/Deep-research-tool
- Live Application: https://deep-research-tool.onrender.com/

---

*Built to explore practical applications of AI agents, web research automation, and LLM-powered report generation.*
