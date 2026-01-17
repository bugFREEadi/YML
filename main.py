import yaml
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

with open("agents.yaml", "r") as file:
    data = yaml.safe_load(file)

agents = data["agents"]
agent_outputs = {}

def run_agent(agent):
    name = agent["name"]
    task = agent["task"]

    print(f"\nRunning {name}")
    print("Task:", task)

    context = ""
    if "depends_on" in agent:
        parent = agent["depends_on"]
        context = agent_outputs[parent]

    prompt = f"""
You are {name}.
Task: {task}
Context: {context}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}]
    )

    output = response.choices[0].message.content
    agent_outputs[name] = output

    print("Output:\n", output)

for agent in agents:
    if "depends_on" not in agent:
        run_agent(agent)

for agent in agents:
    if "depends_on" in agent:
        run_agent(agent)
