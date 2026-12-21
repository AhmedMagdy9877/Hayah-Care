import gradio as gr
from app.main import app as fastapi_app

with gr.Blocks() as demo:
    gr.Markdown("## Aman Care API is Running...")

app = gr.mount_gradio_app(fastapi_app, demo, path="/hf")
