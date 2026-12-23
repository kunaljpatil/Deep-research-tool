"""Streams your research pipeline to the UI, one stage at a time.

Run:   pip install flask flask-cors
       python server.py
Open:  http://localhost:5000
"""
import json
import warnings

from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS

from agents import build_reader_agent, build_search_agent, write_chain, critic_chain

warnings.filterwarnings("ignore", message="Model .* uses fixed sampling defaults.*", category=UserWarning)

app = Flask(__name__, static_folder=".", static_url_path="")
CORS(app)


def ev(**payload):
    return json.dumps(payload) + "\n"


@app.get("/")
def index():
    return send_from_directory(".", "index.html")


@app.post("/api/research")
def research():
    topic = (request.get_json(silent=True) or {}).get("topic", "").strip()
    if not topic:
        return jsonify(error="topic is required"), 400

    def generate():
        stage = "search"
        try:
            # 1. Search agent
            yield ev(type="stage", stage="search", status="running")
            search_agent = build_search_agent()
            res = search_agent.invoke({"messages": [
                {"role": "user", "content": f"Find recent, reliable and detailed information about: {topic}"}
            ]})
            search_result = res["messages"][-1].content
            yield ev(type="data", key="search_result", content=search_result)
            yield ev(type="stage", stage="search", status="done")

            # 2. Reader agent
            stage = "reader"
            yield ev(type="stage", stage="reader", status="running")
            reader_agent = build_reader_agent()
            res = reader_agent.invoke({"messages": [{
                "role": "user",
                "content": (
                    f"Based on the following search results about '{topic}', "
                    f"pick the most relevant URL and scrape it for deeper content.\n\n"
                    f"Search Results:\n{search_result[:800]}"
                ),
            }]})
            scraped = res["messages"][-1].content
            yield ev(type="data", key="scraped_content", content=scraped)
            yield ev(type="stage", stage="reader", status="done")

            # 3. Writer chain
            stage = "writer"
            yield ev(type="stage", stage="writer", status="running")
            research_combined = f"SEARCH RESULTS : \n {search_result}\n\nSCRAP CONTENT : \n {scraped}"
            report = write_chain.invoke({"topic": topic, "research": research_combined})
            yield ev(type="data", key="report", content=str(report))
            yield ev(type="stage", stage="writer", status="done")

            # 4. Critic chain
            stage = "critic"
            yield ev(type="stage", stage="critic", status="running")
            feedback = critic_chain.invoke({"report": report})
            yield ev(type="data", key="feedback", content=str(feedback))
            yield ev(type="stage", stage="critic", status="done")

            yield ev(type="done")
        except Exception as e:  # surface the failing stage to the UI
            yield ev(type="stage", stage=stage, status="error")
            yield ev(type="error", message=f"{stage} failed: {e}")

    return Response(generate(), mimetype="application/x-ndjson", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


if __name__ == "__main__":
    app.run(debug=True, port=5000, threaded=True)
