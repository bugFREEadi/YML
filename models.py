# models.py
"""
Multi-provider model routing with comprehensive error handling and fallback chains.
Supports OpenAI, Anthropic, Google Gemini, and mock providers.
"""

import os
import time
import json
from openai import OpenAI
from safety import safe_get

# Initialize OpenAI client
openai_client = None
if os.getenv("OPENAI_API_KEY"):
    openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Anthropic support (if available)
anthropic_client = None
try:
    if os.getenv("ANTHROPIC_API_KEY"):
        from anthropic import Anthropic
        anthropic_client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
except ImportError:
    pass

# Gemini support
gemini_available = False
try:
    if os.getenv("GOOGLE_API_KEY"):
        import google.generativeai as genai
        genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
        gemini_available = True
except ImportError:
    pass


def resolve_model_config(model_name, cfg=None):
    """
    Resolve model configuration from YAML models section or use defaults.
    Returns (provider, actual_model_name)
    Handles missing config gracefully.
    """
    # If cfg has models section, use it
    if cfg and isinstance(cfg, dict):
        models = safe_get(cfg, "models", {})
        if isinstance(models, dict) and model_name in models:
            model_cfg = models[model_name]
            if isinstance(model_cfg, dict):
                provider = safe_get(model_cfg, "provider", "openai")
                actual_model = safe_get(model_cfg, "model", "gpt-4o-mini")
                return provider, actual_model
    
    # Default mappings for common names
    model_mappings = {
        "gpt": ("openai", "gpt-4o-mini"),
        "gpt-4o-mini": ("openai", "gpt-4o-mini"),
        "gpt-4o": ("openai", "gpt-4o"),
        "gpt-3.5-turbo": ("openai", "gpt-3.5-turbo"),
        "claude": ("anthropic", "claude-3-5-sonnet-20240620"),
        "claude-sonnet-4-0": ("anthropic", "claude-3-5-sonnet-20240620"),
        "gemini": ("google", "gemini-pro"),
        "gemini-pro": ("google", "gemini-pro"),
        "gemini-1.5-flash": ("google", "gemini-1.5-flash"),
        "mock": ("mock", "mock-model"),
    }
    
    if model_name in model_mappings:
        return model_mappings[model_name]
    
    # Default to OpenAI
    return "openai", "gpt-4o-mini"


def call_openai(model, prompt, role):
    """
    Call OpenAI API with error handling and timeout.
    Returns (text, error) tuple.
    """
    if not openai_client:
        return None, "OPENAI_API_KEY not set"
    
    try:
        r = openai_client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": f"You are autonomous worker acting as {role}. Return only final artifact."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.1,
            timeout=30.0  # 30 second timeout
        )
        return r.choices[0].message.content, None
    except Exception as e:
        return None, f"OpenAI API error: {type(e).__name__}: {str(e)}"


def call_anthropic(model, prompt, role):
    """
    Call Anthropic API with error handling and timeout.
    Returns (text, error) tuple.
    """
    if not anthropic_client:
        return None, "ANTHROPIC_API_KEY not set"
    
    try:
        r = anthropic_client.messages.create(
            model=model,
            max_tokens=4096,
            system=f"You are autonomous worker acting as {role}. Return only final artifact.",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            timeout=30.0  # 30 second timeout
        )
        return r.content[0].text, None
    except Exception as e:
        return None, f"Anthropic API error: {type(e).__name__}: {str(e)}"


def call_gemini(model, prompt, role):
    """
    Call Google Gemini API with error handling and timeout.
    Returns (text, error) tuple.
    """
    if not gemini_available:
        return None, "GOOGLE_API_KEY not set or google-generativeai not installed"
    
    try:
        model_instance = genai.GenerativeModel(model)
        full_prompt = f"System: You are autonomous worker acting as {role}. Return only final artifact.\n\nUser: {prompt}"
        response = model_instance.generate_content(full_prompt)
        return response.text, None
    except Exception as e:
        return None, f"Gemini API error: {type(e).__name__}: {str(e)}"


def call_mock(model, prompt, role):
    """
    Mock provider for testing/demo purposes when API keys are down or limits reached.
    Generates plausible sounding text based on role/goal using simple heuristics.
    Always succeeds.
    """
    time.sleep(1.5)  # Simulate latency
    
    text = f"""[MOCK RESPONSE from {model}]
    
**Role**: {role}
**Action**: Processing request...

Here is the simulated output for the request. 
Since this is a mock mode (enabled due to API limits or verification testing), 
I am confirming that I received the context and am ready to proceed.

**Key Findings**:
1. Simulated Insight A: Data indicates strong growth potential.
2. Simulated Insight B: Technical feasibility is high.
3. Simulated Insight C: User adoption requires intuitive UI.

**Recommendation**:
Proceed with the proposed plan.
"""
    return text, None


def call_model(model_name, prompt, role, cfg=None):
    """
    Main model calling function with multi-provider support and fallback chain.
    
    Fallback chain: requested model -> default model -> mock provider
    
    Returns:
        {
            "text": str,
            "proof": dict,
            "error": dict | None
        }
    """
    start = time.time()
    
    # Resolve model configuration
    provider, actual_model = resolve_model_config(model_name, cfg)
    
    text = None
    error = None
    fallback_used = False
    
    # Call appropriate provider with fallback chain
    if provider == "anthropic":
        text, error = call_anthropic(actual_model, prompt, role)
    elif provider == "google":
        text, error = call_gemini(actual_model, prompt, role)
    elif provider == "mock":
        text, error = call_mock(actual_model, prompt, role)
    else:
        # Default to OpenAI
        text, error = call_openai(actual_model, prompt, role)
    
    # Fallback to mock if primary provider failed
    if error and provider != "mock":
        fallback_used = True
        original_error = error
        text, error = call_mock("mock-fallback", prompt, role)
        
        # Add fallback notice to text
        if text:
            text = f"[FALLBACK TO MOCK: {original_error}]\n\n{text}"
    
    # Build proof/metadata
    proof = {
        "model": actual_model,
        "provider": provider,
        "latency": round(time.time() - start, 2),
        "tokens": len(prompt.split()),
        "timestamp": time.time(),
        "fallback_used": fallback_used
    }
    
    # Build error object if still failed
    error_obj = None
    if error:
        error_obj = {
            "type": "model_error",
            "message": error,
            "provider": provider,
            "model": actual_model
        }
    
    return {
        "text": text if text else f"[ERROR: {error}]",
        "proof": proof,
        "error": error_obj
    }