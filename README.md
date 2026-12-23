# 🔍 Deep Research Tool

An AI-powered research assistant that automates web research, extracts relevant information, generates structured research reports, and evaluates them using an AI critic.

Built using **Python, LangChain, Gemini, Tavily, and Flask**, this project demonstrates a multi-agent research workflow with a web-based interface and real-time pipeline updates.

## 🚀 Overview

Researching a topic manually often requires searching multiple websites, reading lengthy articles, extracting relevant information, and organizing findings into a structured report.

The Deep Research Tool simplifies this process through an automated AI pipeline.

Users enter a research topic, and the system:

1. Searches the web for recent and relevant information.
2. Identifies and scrapes a relevant source.
3. Combines the collected information.
4. Generates a structured research report.
5. Evaluates the report using an AI critic.

The application also provides a web interface where users can monitor each research stage and inspect the generated results.

## ✨ Key Features

- **Automated Web Research:** Uses Tavily Search to discover relevant web sources.
- **AI Search Agent:** Finds recent information and returns source titles, URLs, and summaries.
- **Reader Agent:** Extracts readable content from selected web pages using BeautifulSoup.
- **AI Report Generation:** Generates structured reports with introductions, key findings, and conclusions.
- **Critic Evaluation:** Reviews generated reports, provides a score out of 10, identifies strengths, and suggests improvements.
- **Real-Time Pipeline Updates:** Streams research progress and results to the frontend.
- **Research History:** Stores recent research sessions in browser local storage.
- **Demo Mode:** Allows users to explore the interface with simulated research data.
- **Report Export:** Download generated reports in Markdown format.
- **Interactive Interface:** Includes dark/light themes, research tabs, and activity tracking.

## 🏗️ System Architecture

The application follows a sequential multi-agent research pipeline.

### Research Workflow

User Input → Search Agent → Reader Agent → Writer Chain → Critic Chain → Final Research Report

### Pipeline Components

**1. Search Agent**

- Uses Tavily Search API.
- Searches for recent and relevant information.
- Retrieves source titles, URLs, and content snippets.
- Returns search results for further processing.

**2. Reader Agent**

- Receives the search results.
- Selects a relevant URL.
- Uses the scraping tool to extract webpage content.
- Cleans HTML by removing scripts, navigation, footers, and styles.

**3. Writer Chain**

- Combines search results and scraped content.
- Uses Gemini to synthesize the collected research.
- Produces a structured report containing:
  - Introduction
  - Key Findings
  - Conclusion
  - Relevant URLs

**4. Critic Chain**

- Reviews the generated report.
- Evaluates the quality of the content.
- Provides a score out of 10.
- Identifies strengths and areas for improvement.
- Generates a final verdict.

## 🖥️ Application Interface

The frontend provides an interactive research workspace with:

- Research topic input.
- Pipeline progress tracking.
- Search results viewer.
- Scraped content viewer.
- Generated research report.
- Critic evaluation.
- Research activity log.

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| LLM | Google Gemini |
| AI Framework | LangChain |
| Web Search | Tavily API |
| Web Scraping | BeautifulSoup, Requests |
| Backend | Flask |
| Frontend | HTML, CSS, JavaScript |
| Streaming | Newline-delimited JSON |
| Environment Management | Python dotenv |

## 📂 Project Structure

```text
Deep-research-tool/
│
├── agents.py           # AI agents and LLM chains
├── tools.py            # Web search and scraping tools
├── pipeline.py         # Research pipeline orchestration
├── server.py           # Flask backend and streaming API
│
├── index.html          # Frontend interface
├── styles.css          # Frontend styling
├── app.js              # Frontend logic and API integration
│
├── requirements.txt    # Python dependencies
├── .gitignore
└── README.md
```

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/kunaljpatil/Deep-research-tool.git
```

```bash
cd Deep-research-tool
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment:

**Windows**

```bash
.venv\Scripts\activate
```

**Linux / macOS**

```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Install the additional backend and Gemini integration packages if they are not already included:

```bash
pip install langchain-google-genai flask flask-cors
```

### 4. Configure Environment Variables

Create a `.env` file in the project root directory.

```env
GEMINI_API_KEY=your_gemini_api_key
TAVILY_API_KEY=your_tavily_api_key
```

**API Requirements:**

- Google Gemini API key for LLM operations.
- Tavily API key for web search.

Keep your API keys private. Never commit your `.env` file to GitHub.

### 5. Run the Application

Start the Flask backend:

```bash
python server.py
```

Open the application in your browser:

```text
http://localhost:5000
```

Enter a research topic and start researching.

## 🔌 API Endpoint

The backend exposes the following endpoint:

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/research` | Starts the research pipeline and streams progress and results |

**Request Body**

```json
{
  "topic": "Impact of Artificial Intelligence on Healthcare"
}
```

The endpoint streams newline-delimited JSON events representing:

- Pipeline stage updates.
- Search results.
- Scraped webpage content.
- Generated research report.
- Critic feedback.
- Completion or error status.

## 🔄 Pipeline Execution

The research pipeline follows four main stages:

| Stage | Component | Output |
|---|---|---|
| 1 | Search Agent | Web search results |
| 2 | Reader Agent | Extracted webpage content |
| 3 | Writer Chain | Structured research report |
| 4 | Critic Chain | Report evaluation and feedback |

Each stage runs sequentially, with its output passed to the next stage.

## 🎯 Project Objectives

This project explores practical applications of:

- Multi-agent AI workflows.
- LLM-powered research automation.
- Web search and information extraction.
- Prompt engineering and structured report generation.
- AI-based content evaluation.
- Backend and frontend integration.
- Real-time communication between AI pipelines and web applications.

## 🚧 Future Improvements

Potential improvements to make the research system more reliable and production-ready:

- Multi-source research instead of relying on a single scraped webpage.
- Source verification and credibility scoring.
- Evidence-based synthesis with claim-level citations.
- Writer–critic revision loop to improve report quality.
- Parallel research agents for different perspectives.
- Better error handling, retries, and logging.
- Structured report generation with references.
- Research quality evaluation using dedicated metrics.

## 👨‍💻 Author

**Kunal J. Patil**

GitHub: https://github.com/kunaljpatil

---

⭐ If you find this project interesting, consider giving the repository a star!
