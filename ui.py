# ui.py - Beautiful Pastel Terminal UI
"""
Provides pastel-colored terminal output with elegant formatting.
Uses ANSI color codes for beautiful, readable terminal displays.
"""

class PastelUI:
    """Pastel color scheme for terminal output"""
    
    # Pastel Colors (light, soft tones)
    PASTEL_PINK = '\033[38;5;217m'        # Light pink
    PASTEL_BLUE = '\033[38;5;153m'        # Light blue
    PASTEL_GREEN = '\033[38;5;158m'       # Light green
    PASTEL_YELLOW = '\033[38;5;229m'      # Light yellow
    PASTEL_PURPLE = '\033[38;5;183m'      # Light purple
    PASTEL_CYAN = '\033[38;5;159m'        # Light cyan
    PASTEL_ORANGE = '\033[38;5;223m'      # Light orange
    PASTEL_LAVENDER = '\033[38;5;189m'    # Lavender
    
    # Bright accent colors for important info
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_MAGENTA = '\033[95m'
    
    # Text styles
    BOLD = '\033[1m'
    DIM = '\033[2m'
    ITALIC = '\033[3m'
    RESET = '\033[0m'
    
    # Box drawing characters
    TOP_LEFT = '╭'
    TOP_RIGHT = '╮'
    BOTTOM_LEFT = '╰'
    BOTTOM_RIGHT = '╯'
    HORIZONTAL = '─'
    VERTICAL = '│'
    T_DOWN = '┬'
    T_UP = '┴'
    T_RIGHT = '├'
    T_LEFT = '┤'
    CROSS = '┼'
    
    @staticmethod
    def visible_len(text):
        """Get visible length of text (ignoring ANSI codes)"""
        import re
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return len(ansi_escape.sub('', text))

    @staticmethod
    def box(text, color='', width=70, title=''):
        """Create a beautiful box around text"""
        lines = text.split('\n')
        
        # Word wrap lines if they are too long
        import textwrap
        wrapped_lines = []
        max_content_width = width - 4
        
        for line in lines:
            # Preserve empty lines
            if not line.strip():
                wrapped_lines.append("")
                continue
                
            # Use textwrap to wrap gracefully at word boundaries
            # We handle ANSI codes by assuming the text is mostly plain text for wrapping purposes
            # (Limitation: specific ANSI codes mid-line might mess up calculation slightly, 
            # but standard coloring usually wraps whole words)
            wrapped = textwrap.wrap(line, width=max_content_width, break_long_words=True, break_on_hyphens=True)
            wrapped_lines.extend(wrapped)
        
        lines = wrapped_lines
        
        # Top border
        if title:
            title_text = f' {title} '
            text_len = len(title_text)
            padding = (width - text_len - 2) // 2
            # adjust for odd width/length
            rem = (width - text_len - 2) % 2
            top = f"{color}{PastelUI.TOP_LEFT}{PastelUI.HORIZONTAL * padding}{title_text}{PastelUI.HORIZONTAL * (padding + rem)}{PastelUI.TOP_RIGHT}{PastelUI.RESET}"
        else:
            top = f"{color}{PastelUI.TOP_LEFT}{PastelUI.HORIZONTAL * (width - 2)}{PastelUI.TOP_RIGHT}{PastelUI.RESET}"
        
        # Content
        content = []
        for line in lines:
            vis_len = PastelUI.visible_len(line)
            padding = width - vis_len - 4
            if padding < 0: padding = 0 # Safety
            content.append(f"{color}{PastelUI.VERTICAL}{PastelUI.RESET} {line}{' ' * padding} {color}{PastelUI.VERTICAL}{PastelUI.RESET}")
        
        # Bottom border
        bottom = f"{color}{PastelUI.BOTTOM_LEFT}{PastelUI.HORIZONTAL * (width - 2)}{PastelUI.BOTTOM_RIGHT}{PastelUI.RESET}"
        
        return '\n'.join([top] + content + [bottom])
    
    @staticmethod
    def header(text, color=''):
        """Create a beautiful header"""
        width = 70
        vis_len = len(text)
        padding = (width - vis_len - 2) // 2
        line = PastelUI.HORIZONTAL * width
        
        return f"\n{color}{PastelUI.BOLD}{line}\n{' ' * padding}{text}\n{line}{PastelUI.RESET}\n"
    
    @staticmethod
    def section(title, color=''):
        """Create a section divider"""
        return f"\n{color}{PastelUI.BOLD}▸ {title}{PastelUI.RESET}\n"
    
    @staticmethod
    def info(text, icon='ℹ'):
        """Info message with icon"""
        return f"{PastelUI.PASTEL_BLUE}{icon}  {text}{PastelUI.RESET}"
    
    @staticmethod
    def success(text, icon='✓'):
        """Success message with icon"""
        return f"{PastelUI.PASTEL_GREEN}{icon}  {text}{PastelUI.RESET}"
    
    @staticmethod
    def warning(text, icon='⚠'):
        """Warning message with icon"""
        return f"{PastelUI.PASTEL_YELLOW}{icon}  {text}{PastelUI.RESET}"
    
    @staticmethod
    def error(text, icon='✗'):
        """Error message with icon"""
        return f"{PastelUI.PASTEL_PINK}{icon}  {text}{PastelUI.RESET}"
    
    @staticmethod
    def workflow_arrow():
        """Pretty arrow for workflow"""
        return f"{PastelUI.PASTEL_PURPLE}→{PastelUI.RESET}"
    
    @staticmethod
    def agent_badge(name, color=''):
        """Create a badge for agent name"""
        if not color:
            color = PastelUI.PASTEL_CYAN
        return f"{color}{PastelUI.BOLD}[{name}]{PastelUI.RESET}"
    
    @staticmethod
    def divider(char='─', width=70, color=''):
        """Create a divider line"""
        if not color:
            color = PastelUI.DIM
        return f"{color}{char * width}{PastelUI.RESET}"
    
    @staticmethod
    def key_value(key, value, key_color='', value_color=''):
        """Format key-value pair"""
        if not key_color:
            key_color = PastelUI.PASTEL_LAVENDER
        if not value_color:
            value_color = PastelUI.PASTEL_CYAN
        return f"{key_color}{key}:{PastelUI.RESET} {value_color}{value}{PastelUI.RESET}"


# Convenience functions
def print_header(text):
    """Print a beautiful header"""
    print(PastelUI.header(text, PastelUI.PASTEL_PURPLE))

def print_section(title):
    """Print a section title"""
    print(PastelUI.section(title, PastelUI.PASTEL_CYAN))

def print_box(text, title='', color=''):
    """Print text in a box"""
    if not color:
        color = PastelUI.PASTEL_BLUE
    print(PastelUI.box(text, color, title=title))

def print_workflow(agents, workflow_type='sequential'):
    """Print workflow visualization"""
    arrow = f" {PastelUI.workflow_arrow()} "
    
    if workflow_type == 'parallel':
        parallel_text = f"{PastelUI.PASTEL_ORANGE}{PastelUI.BOLD}[PARALLEL]{PastelUI.RESET}"
        agents_text = arrow.join([PastelUI.agent_badge(a, PastelUI.PASTEL_GREEN) for a in agents])
        print(f"{parallel_text} {agents_text}")
    else:
        agents_text = arrow.join([PastelUI.agent_badge(a, PastelUI.PASTEL_BLUE) for a in agents])
        print(agents_text)

def print_agent_output(agent_name, artifact, model_info=None):
    """Print agent output beautifully in a box"""
    # Create title
    title = f"[{agent_name}]"
    
    # Create content with model footer if available
    content = artifact.strip()
    
    if model_info:
        # Add a subtle separator and metadata
        content += f"\n{PastelUI.divider('─', 66, PastelUI.DIM)}\n" 
        content += f"{PastelUI.DIM}Model: {model_info['model']} | Provider: {model_info['provider']} | Latency: {model_info['latency']}s{PastelUI.RESET}"
    
    print("\n")
    print_box(content, title=title, color=PastelUI.PASTEL_CYAN)
    print("\n")
