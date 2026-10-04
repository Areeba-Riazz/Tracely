"""
Entrypoint for Hugging Face Spaces (Gradio SDK - 100% Free Tier).
Mounts the Tracely FastAPI backend and custom forensics UI directly into Gradio.
"""

from __future__ import annotations

import gradio as gr
from app.main import app as fastapi_app

# Interactive embedded view for the Gradio Space
custom_view = """
<div style="width: 100%; height: 100%; min-height: 92vh;">
  <iframe src="/static/index.html" 
          style="width: 100%; height: 92vh; border: 1px solid #212c3d; border-radius: 8px; background: #0a0d12;" 
          frameborder="0">
  </iframe>
</div>
"""

with gr.Blocks(title="Tracely · Forensics for AI Agents") as demo:
    gr.HTML(custom_view)

# Mount Gradio interface to the FastAPI application
app = gr.mount_gradio_app(fastapi_app, demo, path="/")

if __name__ == "__main__":
    demo.launch(server_port=7860)
