export CONCEPT_AGENT_PROVIDER="qwen"
export QWEN_BASE_URL="http://192.168.139.3:11435/v1"   # Or http://localhost:8000/v1 for vLLM
export QWEN_MODEL_NAME="qwen/qwen3.8-27b"
uv run python drivers/run_concept_extractor_server.py