# run.py
"""
Main entry point with global exception handling and structured error output.
Always produces output.json even on catastrophic failure.
"""

import yaml
import sys
import traceback
import json
from executor import execute
from validator import validate
from yaml_converter import convert_legacy_to_spec
from ui import PastelUI, print_header
from safety import safe_json_dump


def main():
    """
    Main execution function with comprehensive error handling.
    Never exits with sys.exit() - always produces structured output.
    """
    
    # Check if a YAML file path was provided as argument
    if len(sys.argv) > 1:
        yaml_file = sys.argv[1]
    else:
        # Default to startup.yaml if no argument provided
        yaml_file = "samples/startup.yaml"
    
    print(f"\n{PastelUI.PASTEL_PURPLE}Loading configuration from:{PastelUI.RESET} {yaml_file}")
    
    # ===== YAML LOADING =====
    cfg = None
    try:
        with open(yaml_file, 'r') as f:
            cfg = yaml.safe_load(f)
    except FileNotFoundError:
        error_output = {
            "error": {
                "type": "file_not_found",
                "message": f"File '{yaml_file}' not found",
                "file": yaml_file
            }
        }
        safe_json_dump(error_output, "output.json")
        print(PastelUI.error(f"File '{yaml_file}' not found"))
        print(f"\n{PastelUI.warning('Error details saved to output.json', '📄')}\n")
        return
    
    except yaml.YAMLError as e:
        error_output = {
            "error": {
                "type": "yaml_parse_error",
                "message": f"Error parsing YAML: {str(e)}",
                "file": yaml_file
            }
        }
        safe_json_dump(error_output, "output.json")
        print(PastelUI.error(f"Error parsing YAML: {e}"))
        print(f"\n{PastelUI.warning('Error details saved to output.json', '📄')}\n")
        return
    
    except Exception as e:
        error_output = {
            "error": {
                "type": "file_load_error",
                "message": f"Unexpected error loading file: {str(e)}",
                "file": yaml_file,
                "exception": type(e).__name__
            }
        }
        safe_json_dump(error_output, "output.json")
        print(PastelUI.error(f"Unexpected error loading file: {e}"))
        print(f"\n{PastelUI.warning('Error details saved to output.json', '📄')}\n")
        return
    
    # ===== YAML CONVERSION =====
    try:
        # Convert legacy format to spec format if needed
        cfg = convert_legacy_to_spec(cfg)
    except Exception as e:
        # Conversion failed - try to continue with original config
        print(PastelUI.warning(f"YAML conversion failed: {e}, continuing with original format", '⚠'))
    
    # ===== VALIDATION =====
    try:
        validation_result = validate(cfg)
        
        # Display validation results
        if validation_result.warnings:
            print(f"\n{PastelUI.PASTEL_YELLOW}Validation Warnings:{PastelUI.RESET}")
            for warning in validation_result.warnings:
                print(f"  ⚠ {warning}")
        
        if validation_result.fixes_applied:
            print(f"\n{PastelUI.PASTEL_CYAN}Auto-Fixes Applied:{PastelUI.RESET}")
            for fix in validation_result.fixes_applied:
                print(f"  🔧 {fix}")
        
        if validation_result.errors:
            print(f"\n{PastelUI.PASTEL_PINK}Validation Errors:{PastelUI.RESET}")
            for error in validation_result.errors:
                print(f"  ✗ {error}")
            
            # Save validation errors to output
            error_output = {
                "error": {
                    "type": "validation_error",
                    "message": "Configuration validation failed",
                    "validation_result": validation_result.to_dict()
                }
            }
            safe_json_dump(error_output, "output.json")
            print(f"\n{PastelUI.warning('Validation errors saved to output.json', '📄')}\n")
            return
        
        if validation_result.warnings or validation_result.fixes_applied:
            print(f"\n{PastelUI.success('Validation completed with warnings/fixes, continuing execution', '✓')}\n")
        else:
            print(f"\n{PastelUI.success('Validation passed', '✓')}\n")
    
    except Exception as e:
        # Validation itself crashed - log but try to continue
        print(PastelUI.warning(f"Validation crashed: {e}, attempting execution anyway", '⚠'))
        traceback.print_exc()
    
    # ===== EXECUTION =====
    try:
        execute(cfg)
    
    except KeyboardInterrupt:
        print(f"\n\n{PastelUI.warning('Execution interrupted by user', '🛑')}")
        error_output = {
            "error": {
                "type": "user_interrupt",
                "message": "Execution interrupted by user (Ctrl+C)"
            }
        }
        safe_json_dump(error_output, "output.json")
        return
    
    except Exception as e:
        # Catastrophic execution failure
        error_msg = f"{type(e).__name__}: {str(e)}"
        error_output = {
            "error": {
                "type": "execution_error",
                "message": error_msg,
                "traceback": traceback.format_exc(),
                "exception": type(e).__name__
            }
        }
        safe_json_dump(error_output, "output.json")
        
        print("\n")
        print(PastelUI.box(
            f"{error_msg}\n\nFull traceback saved to output.json",
            title="RUNTIME ERROR",
            color=PastelUI.PASTEL_PINK
        ))
        print("\n")


if __name__ == "__main__":
    main()