from dotenv import load_dotenv
load_dotenv()

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from tools import web_search, scrape_url

import os 


llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    google_api_key=os.getenv("GEMINI_API_KEY"),
    temperature=0
)

def build_search_agent():
    return create_agent(
        model= llm,
        tools = [web_search]
    )
    
    
def build_reader_agent():
    return create_agent(
        model = llm,
        tools = [scrape_url]
    )
    
    
write_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert research writer. Write clear, structured and insightful reports."),
    ("human", """Write a detailed research report on the topic below.

Topic: {topic}

Research Gathered:
{research}

Structure the report as:
- Introduction
- Key Findings (minimum 3 well-explained points)
- Conclusion
- Select the most relevant URLs and scrape them 


Be detailed, factual and professional."""),
])


write_chain = write_prompt | llm | StrOutputParser()


critic_prompt = ChatPromptTemplate.from_messages([
    ('system', "You are a sharp and constructive research critic. Be honest and specific."),
    ("human", """Review the research report below and evaluate it strictly.

Report:
{report}

Respond in this exact format:

Score: X/10

Strengths:
- ...
- ...

Areas to Improve:
- ...
- ...

One line verdict:
..."""),
])


critic_chain = critic_prompt | llm | StrOutputParser()




