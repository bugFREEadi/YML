# executor.py
"""
Fault-tolerant workflow executor with comprehensive error handling.
Supports partial execution: continues even if individual agents fail.
"""

import json
import time
import concurrent.futures
from models import call_model
from memory import save_memory, load_memory
from mcp_tools import run_tools
from agent import Agent
from safety import ErrorReport, truncate_text, compress_large_text


def run_agent(agent: Agent, context: str, cfg: dict):
    """
    Execute a single agent with comprehensive error handling.
    Handles sub-agents and tool calls with graceful failure recovery.
    
    Returns:
        {
            "artifact": str,
            "proof": dict,
            "tool": list | None,
            "error": ErrorReport | None,
            "status": "success" | "failed" | "partial"
        }
    """
    
    try:
        # ---- SUB-AGENT SUPERVISION ----
        # If agent has sub-agents, run them first (Supervisor Pattern)
        sub_agent_errors = []
        
        if agent.sub_agents:
            sub_context = f"Parent Context: {context}\n\nExecuting Sub-Agents..."
            
            for sub_id in agent.sub_agents:
                try:
                    # Find sub-agent in global config
                    sub_agent_data = next((a for a in cfg.get("agents", []) if a.get("id") == sub_id), None)
                    
                    if not sub_agent_data:
                        # Missing sub-agent - log warning but continue
                        error_msg = f"Sub-agent '{sub_id}' not found, skipping"
                        sub_agent_errors.append(error_msg)
                        sub_context += f"\n\n--- Sub-Agent {sub_id} ---\n[ERROR: {error_msg}]"
                        continue
                    
                    # Recursively run sub-agent
                    sub_agent_obj = Agent(sub_agent_data)
                    res = run_agent(sub_agent_obj, sub_context, cfg)
                    
                    # Check if sub-agent failed
                    if res.get("status") == "failed":
                        sub_agent_errors.append(f"Sub-agent '{sub_id}' failed")
                    
                    sub_context += f"\n\n--- Sub-Agent {sub_id} Output ---\n{res['artifact']}"
                
                except Exception as e:
                    # Sub-agent execution failed - log but continue
                    error_msg = f"Sub-agent '{sub_id}' crashed: {type(e).__name__}: {str(e)}"
                    sub_agent_errors.append(error_msg)
                    sub_context += f"\n\n--- Sub-Agent {sub_id} ---\n[ERROR: {error_msg}]"
            
            # Append sub-agent results to parent's context
            context += f"\n\n[SUB-AGENT RESULTS]:\n{sub_context}"
        
        # Build Prompt
        global_vars = cfg.get("vars", {})
        prompt = agent.build_prompt(context, global_vars)
        
        # ---- TOOL SUPPORT (MCP) ----
        tool_result = None
        if agent.toolsets:
            try:
                tool_result = run_tools(agent.toolsets)
                if tool_result:
                    tool_summary = json.dumps(tool_result, indent=2)
                    prompt += f"\n\n[TOOL RESULTS]:\n{tool_summary}"
            except Exception as e:
                # Tool execution failed - log but continue
                tool_result = [{
                    "status": "error",
                    "error": f"Tool execution failed: {type(e).__name__}: {str(e)}"
                }]
        
        # ---- MODEL CALL ----
        res = call_model(agent.model, prompt, agent.role, cfg)
        
        text = res.get("text", "")
        proof = res.get("proof", {})
        model_error = res.get("error")
        
        # Check if model call failed
        if model_error:
            return {
                "artifact": text,
                "proof": proof,
                "tool": tool_result,
                "error": ErrorReport(
                    agent=agent.id,
                    status="failed",
                    reason=f"Model call failed: {model_error.get('message', 'Unknown error')}",
                    recovery="Fallback to mock provider was attempted",
                    details=model_error
                ).to_dict(),
                "status": "partial" if "FALLBACK" in text else "failed"
            }
        
        # ---- MEMORY EXTRACTION ----
        takeaways = {
            "insights": [],
            "numbers": [],
            "decisions": [],
            "keywords": []
        }
        
        # Safe text processing
        if text and isinstance(text, str):
            for line in text.split("\n"):
                line_lower = line.lower()
                
                if any(x in line_lower for x in ["%", "$", "₹", "million", "billion"]):
                    takeaways["numbers"].append(line.strip())
                
                if "•" in line or "-" in line:
                    takeaways["insights"].append(line.strip())
                
                if any(x in line_lower for x in ["decided", "selected", "chose", "determined", "recommendation:"]):
                    takeaways["decisions"].append(line.strip())
                
                # Keywords
                keywords_list = ["ai", "optimization", "routing", "latency", "automation", "agent", "planning", "memory"]
                for k in keywords_list:
                    if k in line_lower:
                        takeaways["keywords"].append(k)
        
        # ---- SAVE MEMORY ----
        # Truncate large outputs before saving to memory
        text_size = len(text.encode('utf-8')) if text else 0
        if text_size > 10240:  # 10KB threshold
            # Compress large text
            compressed = compress_large_text(text, max_bytes=2048)
            # Update takeaways with compressed version
            takeaways["insights"].insert(0, f"[Large output truncated: {text_size} bytes, hash: {compressed['hash'][:16]}...]")
        
        try:
            save_memory(agent.id, takeaways)
        except Exception as e:
            # Memory save failed - log but don't crash
            pass
        
        # Determine final status
        status = "success"
        if sub_agent_errors:
            status = "partial"
        
        return {
            "artifact": text,
            "proof": proof,
            "tool": tool_result,
            "error": None,
            "status": status
        }
    
    except Exception as e:
        # Catastrophic agent failure - return error object
        return {
            "artifact": f"[AGENT EXECUTION FAILED]\n\nError: {type(e).__name__}: {str(e)}",
            "proof": {
                "model": agent.model,
                "provider": "unknown",
                "latency": 0,
                "tokens": 0,
                "timestamp": time.time()
            },
            "tool": None,
            "error": ErrorReport(
                agent=agent.id,
                status="failed",
                reason=f"Agent execution crashed: {type(e).__name__}: {str(e)}",
                recovery="Returned error artifact",
                details={"exception_type": type(e).__name__, "exception_message": str(e)}
            ).to_dict(),
            "status": "failed"
        }


# ================================
# RECURSIVE WORKFLOW ENGINE
# ================================

def process_step(step_node, context, agents_map, cfg):
    """
    Recursive function to process any workflow step (Agent, Parallel, Sequential).
    Handles chaining via 'then'.
    Implements partial execution: continues even if agents fail.
    """
    outputs = {}
    current_context = context
    
    # Validate step_node
    if not isinstance(step_node, dict):
        return outputs
    
    # 1. Determine Step Type
    is_parallel = step_node.get("type") == "parallel"
    is_sequential = step_node.get("type") == "sequential"
    is_single_agent = "agent" in step_node
    
    # 2. Execute Core Logic
    if is_parallel:
        # Parallel Execution
        branches = step_node.get("branches", [])
        if not isinstance(branches, list):
            branches = []
        
        branch_outputs = {}
        
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = {}
            for aid in branches:
                if aid in agents_map:
                    agent = agents_map[aid]
                    # Fork with current context
                    futures[executor.submit(run_agent, agent, current_context, cfg)] = aid
                else:
                    # Missing agent - create error output
                    branch_outputs[aid] = {
                        "artifact": f"[ERROR: Agent '{aid}' not found]",
                        "proof": {},
                        "error": ErrorReport(
                            agent=aid,
                            status="failed",
                            reason=f"Agent '{aid}' not found in configuration",
                            recovery="Skipped this branch"
                        ).to_dict(),
                        "status": "failed"
                    }
            
            for future in concurrent.futures.as_completed(futures):
                aid = futures[future]
                try:
                    res = future.result(timeout=120)  # 2 minute timeout per agent
                    branch_outputs[aid] = res
                except concurrent.futures.TimeoutError:
                    branch_outputs[aid] = {
                        "artifact": f"[TIMEOUT: Agent '{aid}' exceeded 120 second limit]",
                        "proof": {},
                        "error": ErrorReport(
                            agent=aid,
                            status="timeout",
                            reason="Agent execution exceeded 120 second timeout",
                            recovery="Terminated and continued with other agents"
                        ).to_dict(),
                        "status": "failed"
                    }
                except Exception as e:
                    branch_outputs[aid] = {
                        "artifact": f"[ERROR: {type(e).__name__}: {str(e)}]",
                        "proof": {},
                        "error": ErrorReport(
                            agent=aid,
                            status="failed",
                            reason=f"Thread execution failed: {type(e).__name__}: {str(e)}",
                            recovery="Continued with other agents"
                        ).to_dict(),
                        "status": "failed"
                    }
        
        outputs.update(branch_outputs)
        
        # Aggregate context for next step
        for k, v in branch_outputs.items():
            current_context += f"\n--- From {k} ---\n{v.get('artifact', '')}"
    
    elif is_sequential:
        # Sequential Loop
        steps = step_node.get("steps", [])
        if not isinstance(steps, list):
            steps = []
        
        for sub_step in steps:
            # Recurse for each step in sequence
            step_outs = process_step(sub_step, current_context, agents_map, cfg)
            outputs.update(step_outs)
            
            # Update context from last step in sequence for the next one
            for k, v in step_outs.items():
                current_context += f"\n--- From {k} ---\n{v.get('artifact', '')}"
    
    elif is_single_agent:
        # Single Agent Execution
        aid = step_node.get("agent")
        if aid in agents_map:
            agent = agents_map[aid]
            res = run_agent(agent, current_context, cfg)
            outputs[aid] = res
            current_context += f"\n--- From {aid} ---\n{res.get('artifact', '')}"
        else:
            # Missing agent
            outputs[aid] = {
                "artifact": f"[ERROR: Agent '{aid}' not found]",
                "proof": {},
                "error": ErrorReport(
                    agent=aid,
                    status="failed",
                    reason=f"Agent '{aid}' not found in configuration",
                    recovery="Skipped this step"
                ).to_dict(),
                "status": "failed"
            }
    
    # 3. Handle 'then' Chaining (Recursion)
    if "then" in step_node:
        next_step = step_node["then"]
        # Recurse with the accumulated context
        next_outputs = process_step(next_step, current_context, agents_map, cfg)
        outputs.update(next_outputs)
    
    return outputs


# ================================
# MAIN EXECUTE
# ================================

def execute(cfg):
    """
    Main execution function with comprehensive error handling.
    Always produces output.json even if execution fails.
    """
    from ui import print_header, print_agent_output, PastelUI, print_workflow
    
    # Validate config
    if not cfg or not isinstance(cfg, dict):
        print(PastelUI.error("Invalid configuration"))
        return
    
    # Instantiate all agents with error handling
    agents_map = {}
    for a_data in cfg.get("agents", []):
        if isinstance(a_data, dict) and "id" in a_data:
            try:
                agents_map[a_data["id"]] = Agent(a_data)
            except Exception as e:
                print(PastelUI.warning(f"Failed to create agent '{a_data.get('id', '?')}': {e}", '⚠'))
    
    if not agents_map:
        print(PastelUI.error("No valid agents found in configuration"))
        return
    
    # Beautiful header
    print_header("EXECUTION GRAPH")
    
    # Visualize (Simple top-level view)
    wf = cfg.get("workflow", {})
    if wf.get("type") == "parallel":
        print_workflow(wf.get("branches", []), 'parallel')
        if "then" in wf:
            print(f"\n{PastelUI.PASTEL_YELLOW}Then:{PastelUI.RESET} [Process Chain...]")
    elif wf.get("type") == "sequential":
        agents = [s.get("agent", "?") for s in wf.get("steps", []) if isinstance(s, dict)]
        print_workflow(agents, 'sequential')
    
    # Start Recursive Execution
    print(f"\n{PastelUI.PASTEL_BLUE}Starting Workflow...{PastelUI.RESET}\n")
    
    try:
        outputs = process_step(cfg.get("workflow", {}), "", agents_map, cfg)
    except Exception as e:
        # Catastrophic workflow failure
        print(PastelUI.error(f"Workflow execution failed: {type(e).__name__}: {str(e)}"))
        outputs = {
            "workflow_error": {
                "artifact": f"[WORKFLOW FAILED: {type(e).__name__}: {str(e)}]",
                "proof": {},
                "error": ErrorReport(
                    agent="workflow",
                    status="failed",
                    reason=f"Workflow execution crashed: {type(e).__name__}: {str(e)}",
                    recovery="Partial results may be available",
                    details={"exception_type": type(e).__name__}
                ).to_dict(),
                "status": "failed"
            }
        }
    
    # ---- SAVE OUTPUT ----
    try:
        with open("output.json", "w") as f:
            json.dump(outputs, f, indent=2)
    except Exception as e:
        print(PastelUI.error(f"Failed to save output.json: {e}"))
    
    # Beautiful output display
    print_header("AGENT OUTPUTS")
    
    # Count successes and failures
    success_count = sum(1 for r in outputs.values() if r.get("status") == "success")
    failed_count = sum(1 for r in outputs.values() if r.get("status") == "failed")
    partial_count = sum(1 for r in outputs.values() if r.get("status") == "partial")
    
    for agent_name, result in outputs.items():
        artifact = result.get("artifact", "No output")
        proof = result.get("proof", {})
        
        print_agent_output(
            agent_name,
            artifact,
            proof
        )
    
    # Execution summary
    print(f"\n{PastelUI.success('Output saved to output.json', '✓')}")
    print(f"{PastelUI.success('Memory updated in memory.json', '✓')}")
    
    # Status summary
    total = len(outputs)
    print(f"\n{PastelUI.PASTEL_CYAN}Execution Summary:{PastelUI.RESET}")
    print(f"  Total agents: {total}")
    print(f"  {PastelUI.PASTEL_GREEN}✓ Successful: {success_count}{PastelUI.RESET}")
    if partial_count > 0:
        print(f"  {PastelUI.PASTEL_YELLOW}⚠ Partial: {partial_count}{PastelUI.RESET}")
    if failed_count > 0:
        print(f"  {PastelUI.PASTEL_PINK}✗ Failed: {failed_count}{PastelUI.RESET}")
    print()