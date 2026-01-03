import os
import requests
import time
import base64
from pathlib import Path
from typing import Dict, Any, Optional, List

# Try to load .env file if it exists
try:
    from dotenv import load_dotenv
    # Load .env from project root
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    pass  # python-dotenv not installed, skip

def encode_image_to_base64(image_path: Path) -> Optional[str]:
    """Encodes an image file to base64 data URL."""
    try:
        with open(image_path, "rb") as image_file:
            image_data = image_file.read()
            base64_image = base64.b64encode(image_data).decode('utf-8')
            # Detect image type from extension
            ext = image_path.suffix.lower()
            mime_type = {
                '.png': 'image/png',
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.gif': 'image/gif',
                '.webp': 'image/webp'
            }.get(ext, 'image/png')
            return f"data:{mime_type};base64,{base64_image}"
    except Exception as e:
        print(f"Failed to encode image {image_path}: {e}")
        return None

def call_openrouter(
    model: str, 
    prompt: str, 
    api_key: Optional[str] = None,
    image_paths: Optional[List[str]] = None,
    dataset_dir: str = "data/processed",
    max_retries: int = 3
) -> str:
    """Calls OpenRouter Chat Completions API with optional image support."""
    key = api_key or os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError(
            "OPENROUTER_API_KEY not found in environment.\n"
            "Please set it either:\n"
            "  1. In a .env file: OPENROUTER_API_KEY=your_key_here\n"
            "  2. As environment variable: export OPENROUTER_API_KEY='your_key_here'\n"
            "Get your API key from: https://openrouter.ai/keys"
        )
        
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/alessandro/ssm_benchmark",
        "X-Title": "SSM Benchmark",
    }
    
    # Build content array: text + images
    content = [{"type": "text", "text": prompt}]
    
    # Add images if provided
    if image_paths:
        dataset_path = Path(dataset_dir)
        for img_path_str in image_paths:
            # Image paths in JSON are like "images/ssm2024/ssm2023622.png"
            # They're relative to data/processed, so if dataset_dir is "data/processed",
            # the full path is dataset_dir / img_path_str
            if Path(img_path_str).is_absolute():
                full_path = Path(img_path_str)
            else:
                # Resolve relative to dataset_dir
                full_path = dataset_path / img_path_str
            
            if full_path.exists():
                base64_image = encode_image_to_base64(full_path)
                if base64_image:
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": base64_image}
                    })
            else:
                print(f"Warning: Image not found: {full_path} (resolved from {img_path_str})")
    
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": content}
        ],
        "response_format": {"type": "json_object"}
    }
    
    for attempt in range(max_retries):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=90)
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
        except requests.exceptions.HTTPError as e:
            # Handle rate limiting (429) with longer backoff
            if e.response.status_code == 429:
                # Check for Retry-After header
                retry_after = e.response.headers.get("Retry-After")
                if retry_after:
                    try:
                        wait_time = int(retry_after) + 1
                    except ValueError:
                        wait_time = (2 ** attempt) * 5  # Longer backoff for 429
                else:
                    wait_time = (2 ** attempt) * 5  # 5s, 10s, 20s for 429 errors
                
                if attempt == max_retries - 1:
                    print(f"Rate limited (429) after {max_retries} attempts. Returning abstain.")
                    return '{"answer": "F"}'
                print(f"Rate limited (429). Waiting {wait_time}s before retry {attempt+1}/{max_retries}...")
                time.sleep(wait_time)
            else:
                # Other HTTP errors
                if attempt == max_retries - 1:
                    print(f"HTTP error on attempt {attempt+1}: {e}")
                    return '{"answer": "F"}'
                wait_time = 2 ** attempt
                print(f"OpenRouter HTTP error: {e}. Retrying in {wait_time}s...")
                time.sleep(wait_time)
        except Exception as e:
            if attempt == max_retries - 1:
                print(f"Error calling OpenRouter on attempt {attempt+1}: {e}")
                return '{"answer": "F"}'
            wait_time = 2 ** attempt
            print(f"OpenRouter error: {e}. Retrying in {wait_time}s...")
            time.sleep(wait_time)
            
    return '{"answer": "F"}'

