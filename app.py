"""
app.py
------
Hugging Face Spaces entry point for the Surprisal Analysis (SA) – Minimal Exact Sign
Signatures (ES) Discovery Platform (v3.0).
"""

import os
import inspect
import gradio as gr
from web_gui import create_web_application, CUSTOM_CSS, HEAD_SCRIPT

demo = create_web_application()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    launch_kwargs = {
        "server_name": "0.0.0.0",
        "server_port": port,
        "inbrowser": False,
    }
    # Support both Gradio 6.x (theme/css/head on launch) and older Gradio 5.x cleanly
    sig = inspect.signature(demo.launch)
    if "css" in sig.parameters:
        launch_kwargs["css"] = CUSTOM_CSS
    if "head" in sig.parameters:
        launch_kwargs["head"] = HEAD_SCRIPT
    if "theme" in sig.parameters:
        launch_kwargs["theme"] = gr.themes.Default(
            primary_hue="blue", secondary_hue="slate", neutral_hue="slate"
        )
    demo.launch(**launch_kwargs)
