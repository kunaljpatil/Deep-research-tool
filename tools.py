from dotenv import load_dotenv
load_dotenv()

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.tools import tool 
from bs4 import BeautifulSoup
from tavily import TavilyClient
import os , requests

tavily = TavilyClient(os.getenv("TAVILY_API_KEY"))

@tool
def web_search(query : str):
    """Search the web for recent and reliable information on a topic . Returns Titles , URLs and snippets."""
    results = tavily.search(query=query,max_results=5)

    out = []

    for r in results['results']:
        out.append(
            f"Title: {r['title']}\nURL: {r['url']}\nSnippet: {r['content'][:300]}\n"
        )
    
    return "\n----\n".join(out)


@tool
def scrape_url(url : str) -> str:
    'This function is used to parse html content from website'
    
    try:
        res = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
        soup = BeautifulSoup(res.text, "html.parser")
        for tag in soup(['script', 'nav', 'footer', 'style']):
            tag.decompose()
        return soup.get_text(separator=' ', strip=True)[:3000]
    
    except Exception as e:
        return f'Could Not Scrape URL: {str(e)}'
    
    

