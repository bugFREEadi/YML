import networkx as nx
import yaml
import os
from dotenv import load_dotenv
from openai import OpenAI
import streamlit as st

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

st.set_page_config(page_title="YAML Agent Orchestrator", layout="centered")
def build_dag(agents):
    G = nx.DiGraph()

    for agent in agents:
        G.add_node(agent["name"])
        if "depends_on" in agent:
            G.add_edge(agent["depends_on"], agent["name"])

    if not nx.is_directed_acyclic_graph(G):
        st.error("❌ Error: Cycle detected in YAML dependencies!")
        st.stop()

    return list(nx.topological_sort(G))


st.title("🧠 YAML Multi-Agent Orchestration System")

st.write("Upload a YAML file defining agents and dependencies.")

uploaded_file = st.file_uploader("Upload agents.yaml", type=["yaml"])

if uploaded_file:
    data = yaml.safe_load(uploaded_file)
    agents = data["agents"]
    agent_outputs = {}

if st.button("🚀 Run Workflow"):

    order = build_dag(agents)
    agent_outputs = {}

    for name in order:
        agent = next(a for a in agents if a["name"] == name)
        context = ""

        if "depends_on" in agent:
            context = agent_outputs[agent["depends_on"]]

        with st.spinner(f"Running {name}..."):
            prompt = f"""
You are {name}.
Task: {agent['task']}
Context: {context}
"""

            response = client.chat.completions.create(
                model="gpt-4.1-mini",
                messages=[{"role": "user", "content": prompt}]
            )

            output = response.choices[0].message.content
            agent_outputs[name] = output
            st.success(f"{name} completed!")
            st.text(output)
