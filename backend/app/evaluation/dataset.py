from backend.app.schemas.evaluation import BenchmarkCase

BENCHMARK_DATASET: list[BenchmarkCase] = [
    BenchmarkCase(
        case_id="B01",
        topic="Impact of solid-state batteries on the electric vehicle market",
        expected_dimensions=["energy density", "safety", "manufacturing cost", "commercialization"],
        expected_keywords=["electrolyte", "range", "charging", "cost"],
    ),
    BenchmarkCase(
        case_id="B02",
        topic="How do GLP-1 receptor agonists affect long-term healthcare costs?",
        expected_dimensions=["clinical efficacy", "drug pricing", "insurance coverage", "outcomes"],
        expected_keywords=["semaglutide", "obesity", "cost", "cardiovascular"],
    ),
    BenchmarkCase(
        case_id="B03",
        topic="Open-source LLMs vs proprietary frontier models for enterprise deployment",
        expected_dimensions=["performance", "total cost", "privacy", "governance"],
        expected_keywords=["weights", "latency", "compliance", "fine-tuning"],
    ),
    BenchmarkCase(
        case_id="B04",
        topic="Commercial viability of nuclear fusion energy by 2035",
        expected_dimensions=["physics milestones", "engineering challenges", "funding", "timeline"],
        expected_keywords=["tokamak", "ignition", "tritium", "grid"],
    ),
    BenchmarkCase(
        case_id="B05",
        topic="Effects of EU AI Act on foundation model providers",
        expected_dimensions=["compliance obligations", "risk tiers", "penalties", "innovation"],
        expected_keywords=["transparency", "GPAI", "regulation", "enforcement"],
    ),
    BenchmarkCase(
        case_id="B06",
        topic="Grid-scale battery storage economics compared to natural gas peaker plants",
        expected_dimensions=["LCOE", "duration", "grid reliability", "supply chain"],
        expected_keywords=["LFP", "megawatt", "curtailment", "capacity"],
    ),
    BenchmarkCase(
        case_id="B07",
        topic="CRISPR base editing therapies in clinical trials",
        expected_dimensions=["mechanism", "trial results", "safety", "regulatory approval"],
        expected_keywords=["off-target", "sickle cell", "FDA", "delivery"],
    ),
    BenchmarkCase(
        case_id="B08",
        topic="Semiconductor supply chain resilience and CHIPS Act outcomes",
        expected_dimensions=["fab construction", "subsidies", "workforce", "geopolitics"],
        expected_keywords=["lithography", "wafer", "TSMC", "packaging"],
    ),
    BenchmarkCase(
        case_id="B09",
        topic="Post-quantum cryptography migration challenges for financial institutions",
        expected_dimensions=["NIST standards", "legacy systems", "performance", "timeline"],
        expected_keywords=["ML-KEM", "lattice", "TLS", "harvest now"],
    ),
    BenchmarkCase(
        case_id="B10",
        topic="Direct air carbon capture cost curves and scalability limits",
        expected_dimensions=["energy requirements", "cost per ton", "policy incentives", "storage"],
        expected_keywords=["sorbent", "45Q", "geological", "gigaton"],
    ),
    BenchmarkCase(
        case_id="B11",
        topic="Autonomous humanoid robots in warehouse and manufacturing logistics",
        expected_dimensions=["actuators", "foundation models", "ROI", "safety standards"],
        expected_keywords=["dexterity", "payload", "cycle time", "pilot"],
    ),
    BenchmarkCase(
        case_id="B12",
        topic="Small modular reactors (SMRs) for AI data center power",
        expected_dimensions=["licensing", "construction cost", "PPA contracts", "timeline"],
        expected_keywords=["NRC", "baseload", "gigawatt", "uranium"],
    ),
    BenchmarkCase(
        case_id="B13",
        topic="Central bank digital currencies (CBDCs) cross-border settlement pilots",
        expected_dimensions=["interoperability", "privacy", "monetary policy", "adoption"],
        expected_keywords=["mBridge", "BIS", "wholesale", "liquidity"],
    ),
    BenchmarkCase(
        case_id="B14",
        topic="Perovskite-silicon tandem solar cells commercialization progress",
        expected_dimensions=["efficiency", "degradation", "manufacturing", "cost"],
        expected_keywords=["stability", "encapsulation", "GW", "yield"],
    ),
    BenchmarkCase(
        case_id="B15",
        topic="Retrieval-augmented generation (RAG) vs long-context LLMs in production",
        expected_dimensions=["accuracy", "latency", "cost", "freshness"],
        expected_keywords=["hallucination", "chunking", "context window", "retrieval"],
    ),
    BenchmarkCase(
        case_id="B16",
        topic="Green hydrogen production costs via PEM vs alkaline electrolyzers",
        expected_dimensions=["capex", "electricity price", "efficiency", "offtake"],
        expected_keywords=["electrolyzer", "kg", "renewable", "ammonia"],
    ),
    BenchmarkCase(
        case_id="B17",
        topic="Microplastics detection methods and human health risk evidence",
        expected_dimensions=["analytical methods", "exposure pathways", "toxicology", "gaps"],
        expected_keywords=["spectroscopy", "nanoplastics", "inflammation", "cohort"],
    ),
    BenchmarkCase(
        case_id="B18",
        topic="Low-earth orbit satellite constellations impact on rural broadband",
        expected_dimensions=["latency", "economics", "spectrum", "competition"],
        expected_keywords=["Starlink", "throughput", "terminal", "backhaul"],
    ),
    BenchmarkCase(
        case_id="B19",
        topic="AI-assisted drug discovery clinical pipeline attrition rates",
        expected_dimensions=["target identification", "Phase I/II", "timelines", "validation"],
        expected_keywords=["molecule", "clinical", "biomarker", "assay"],
    ),
    BenchmarkCase(
        case_id="B20",
        topic="Global lithium refining capacity and battery recycling economics",
        expected_dimensions=["supply concentration", "hydrometallurgy", "regulation", "pricing"],
        expected_keywords=["black mass", "carbonate", "hydroxide", "recovery"],
    ),
]
