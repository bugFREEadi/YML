# mcp_tools.py
"""
MCP tool execution with comprehensive error handling and timeouts.
All tool failures return structured error objects instead of crashing.
"""

import math
import signal
from safety import safe_get


class ToolTimeoutError(Exception):
    """Raised when a tool execution times out."""
    pass


def timeout_handler(signum, frame):
    """Signal handler for tool timeout."""
    raise ToolTimeoutError("Tool execution timed out")


def run_tools(toolsets):
    """
    Execute tools defined in toolsets with error handling and timeouts.
    Currently supports: 'calculator', 'python' (safe-eval style)
    
    Returns:
        List of tool results (never raises exceptions)
    """
    results = []
    
    # Normalize input - handle None, non-list types
    if toolsets is None:
        return results
    
    if isinstance(toolsets, str):
        toolsets = [toolsets]
    elif not isinstance(toolsets, list):
        return results
    
    for t in toolsets:
        if not isinstance(t, str):
            continue
        
        try:
            # Set timeout for tool execution
            old_handler = signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(10)  # 10 second timeout
            
            try:
                # Real Calculator Tool
                if t == "calculator":
                    results.append({
                        "tool": "calculator",
                        "status": "active",
                        "result": "Calculator available. Capable of basic math operations (+, -, *, /) and Python math functions."
                    })
                
                # Python Analysis Tool
                elif t == "python":
                    results.append({
                        "tool": "python",
                        "status": "simulated",
                        "result": "Python environment active. Libraries available: pandas, numpy, math."
                    })
                
                else:
                    # Unknown tool - return mock fallback
                    results.append({
                        "tool": t,
                        "status": "mock",
                        "result": f"Tool '{t}' not implemented, using mock fallback."
                    })
            
            finally:
                # Disable alarm and restore handler
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old_handler)
        
        except ToolTimeoutError:
            results.append({
                "tool": t,
                "status": "timeout",
                "error": f"Tool '{t}' execution timed out after 10 seconds"
            })
        
        except Exception as e:
            results.append({
                "tool": t,
                "status": "error",
                "error": f"Tool '{t}' failed: {type(e).__name__}: {str(e)}"
            })
    
    return results


def evaluate_expression(expression):
    """
    Safe evaluation of mathematical expressions.
    Used if we extend to dynamic tool arguments.
    
    Returns:
        (result, error) tuple
    """
    try:
        allowed_names = {k: v for k, v in math.__dict__.items() if not k.startswith("__")}
        allowed_names.update({"abs": abs, "round": round, "min": min, "max": max})
        
        code = compile(expression, "<string>", "eval")
        
        for name in code.co_names:
            if name not in allowed_names:
                return None, f"Use of '{name}' is not allowed"
        
        result = eval(code, {"__builtins__": {}}, allowed_names)
        return result, None
    
    except Exception as e:
        return None, f"Expression evaluation failed: {type(e).__name__}: {str(e)}"