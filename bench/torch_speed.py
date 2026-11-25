"""不經過任何服務，直接用 PyTorch（Hugging Face transformers）載入模型量輸出速度，和 vLLM 對照。

用法（要用有 torch 和新版 transformers 的環境，例如裝 vLLM 時建的 ~/.venv-vllm-metal）：
  python bench/torch_speed.py --model Qwen/Qwen3.5-0.8B
  python bench/torch_speed.py --model Qwen/Qwen3.5-0.8B --max-tokens 200 --device mps

問題和 bench/serve_speed.py 一樣，關思考、不抽樣（greedy），第一個請求只用來暖機。
速度 = 新產生的 token ÷ generate() 的時間，包含讀輸入的時間；輸入很短，影響不大。
"""
import argparse
import importlib.util
import pathlib
import platform
import time

import torch
import transformers

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("serve_speed", HERE / "serve_speed.py")
_serve_speed = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_serve_speed)
PROMPTS = _serve_speed.PROMPTS          # 和 vLLM 那邊用同一組問題


def load(model_id, device):
    from transformers import AutoProcessor
    # Qwen3.5 的模型卡用 AutoModelForMultimodalLM；舊一點的 transformers 沒有這個類別，改用 ImageTextToText
    model_class = getattr(transformers, "AutoModelForMultimodalLM", None) or transformers.AutoModelForImageTextToText
    processor = AutoProcessor.from_pretrained(model_id)
    model = model_class.from_pretrained(model_id, dtype=torch.bfloat16).to(device).eval()
    return processor, model


def sync(device):
    if device == "mps":
        torch.mps.synchronize()
    elif device == "cuda":
        torch.cuda.synchronize()


def generate(processor, model, prompt, max_tokens, device):
    messages = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
    inputs = processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True, return_dict=True,
                                           return_tensors="pt", enable_thinking=False).to(device)
    sync(device)
    start = time.perf_counter()
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False)
    sync(device)
    seconds = time.perf_counter() - start
    new_tokens = output.shape[-1] - inputs["input_ids"].shape[-1]
    text = processor.decode(output[0][inputs["input_ids"].shape[-1]:], skip_special_tokens=True)
    return seconds, new_tokens, text


def main():
    parser = argparse.ArgumentParser(description="用 PyTorch 直接載入模型，量輸出速度")
    parser.add_argument("--model", required=True)
    parser.add_argument("--max-tokens", type=int, default=200)
    default_device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--device", default=default_device)
    args = parser.parse_args()

    print(f"torch {torch.__version__}　transformers {transformers.__version__}　"
          f"裝置 {args.device}　{platform.machine()}", flush=True)
    start = time.perf_counter()
    processor, model = load(args.model, args.device)
    print(f"載入模型花了 {time.perf_counter() - start:.1f} 秒", flush=True)

    generate(processor, model, "你好", 8, args.device)               # 暖機
    total_seconds = total_tokens = 0
    print("\n| 問題 | 耗時（秒） | 輸出 token | token/秒 |")
    print("|---|---|---|---|")
    for prompt in PROMPTS:
        seconds, tokens, _ = generate(processor, model, prompt, args.max_tokens, args.device)
        total_seconds += seconds
        total_tokens += tokens
        print(f"| {prompt[:14]}… | {seconds:.1f} | {tokens} | {tokens / seconds:.1f} |", flush=True)
    print(f"\n模型：{args.model}　PyTorch {args.device}　bf16　思考：off")
    print(f"整體：{total_tokens} token ÷ {total_seconds:.1f} 秒 = {total_tokens / total_seconds:.1f} token/秒")
    _, _, sample = generate(processor, model, PROMPTS[0], 80, args.device)
    print(f"\n輸出範例（第一題）：{sample.strip()[:120]}")


if __name__ == "__main__":
    main()
