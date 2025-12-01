# src/app.py
import os
import json
from flask import Flask, request, render_template_string, redirect, url_for, flash
from llm_client import generate_with_fallback
from prompt_templates import BASE_SYSTEM_PROMPT, make_user_prompt
from utils import parse_json_from_text

app = Flask(__name__)
# Only needed if you want to use flash messages in dev; set a random secret in prod.
app.secret_key = os.environ.get("FLASK_SECRET", "dev-secret-for-local")

INDEX_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>AI Test Case Creator — Web UI</title>
  <style>
    body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial; margin: 24px; }
    textarea { width: 100%; font-family: monospace; font-size: 13px; }
    .panel { border: 1px solid #e3e3e3; padding: 12px; border-radius: 8px; margin-bottom: 12px; }
    label { display: block; margin-top: 8px; font-weight: 600; }
    input[type=text], input[type=url], select { width: 100%; padding: 6px; }
    .row { display:flex; gap:12px; }
    .col { flex:1; }
    button { padding: 8px 14px; border-radius: 6px; background:#0366d6; color:white; border:none; }
    pre { background:#0f1724; color:#e6eef8; padding:12px; border-radius:6px; overflow:auto; }
    .small { font-size:12px; color:#666; }
  </style>
</head>
<body>
  <h2>AI Test Case Creator — Web UI</h2>

  <form method="post" class="panel">
    <label for="story">User story / Requirement</label>
    <textarea id="story" name="story" rows="8" placeholder="Paste your user story here...">{{ story }}</textarea>

    <div class="row">
      <div class="col">
        <label for="num">Number of test cases</label>
        <input id="num" name="num" type="number" value="{{ num }}" min="1" max="50"/>
      </div>
      <div class="col">
        <label for="providers">Provider order (comma-separated)</label>
        <input id="providers" name="providers" type="text" value="{{ providers }}" />
        <div class="small">Example: openai,groq,huggingface</div>
      </div>
    </div>

    <div class="row">
      <div class="col">
        <label for="openai_key">OpenAI API Key (optional)</label>
        <input id="openai_key" name="openai_key" type="text" placeholder="sk-..." value=""/>
      </div>
      <div class="col">
        <label for="groq_key">Groq API Key (optional)</label>
        <input id="groq_key" name="groq_key" type="text" placeholder="gsk_..." value=""/>
      </div>
    </div>

    <div class="row">
      <div class="col">
        <label for="hf_token">HuggingFace token (optional)</label>
        <input id="hf_token" name="hf_token" type="text" placeholder="hf_..." value=""/>
      </div>
      <div class="col">
        <label for="hf_model_url">HuggingFace model URL (optional)</label>
        <input id="hf_model_url" name="hf_model_url" type="url" placeholder="https://api-inference.huggingface.co/models/..." value="{{ hf_model_url }}"/>
      </div>
    </div>

    <div class="row">
      <div class="col">
        <label for="model">OpenAI model (optional)</label>
        <input id="model" name="model" type="text" placeholder="gpt-4o-mini or gpt-3.5-turbo" value="{{ model }}"/>
      </div>
      <div class="col">
        <label for="groq_model">Groq model (optional)</label>
        <input id="groq_model" name="groq_model" type="text" placeholder="groq/compound" value="{{ groq_model }}"/>
      </div>
    </div>

    <div style="margin-top:12px;">
      <button type="submit">Generate Test Cases</button>
      <span style="margin-left:12px;" class="small">Keys are used for this request only — nothing is stored on server.</span>
    </div>
  </form>

  {% if raw %}
  <div class="panel">
    <h3>Raw Response (snippet)</h3>
    <pre>{{ raw|e }}</pre>
  </div>
  {% endif %}

  {% if parsed %}
  <div class="panel">
    <h3>Parsed Test Cases (JSON)</h3>
    <button id="copyBtn" onclick="copyJSON()">Copy JSON</button>
    <pre>{{ parsed }}</pre>
  </div>
  {% endif %}

  {% if error %}
  <div class="panel" style="border-color:#ffb4b4;">
    <h3>Error</h3>
    <pre>{{ error }}</pre>
  </div>
  {% endif %}

  <footer class="small" style="margin-top:18px;">
    Tip: Use this for demoing the generator. Avoid pasting production secrets. Close the browser when done.
  </footer>
  <script>
function copyJSON() {
  const pre = document.querySelector('pre');
  if (!pre) return alert('Nothing to copy');
  const text = pre.innerText;
  navigator.clipboard.writeText(text).then(function() {
    alert('Copied JSON to clipboard');
  }, function(err) {
    alert('Copy failed: ' + err);
  });
}
</script>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def index():
    story = ""
    parsed_output = None
    raw_snippet = None
    error_msg = None

    # sensible defaults
    defaults = {
        "num": 6,
        "providers": "openai,groq,huggingface",
        "model": "gpt-4o-mini",
        "groq_model": "groq/compound",
        "hf_model_url": "",
    }

    if request.method == "POST":
        story = (request.form.get("story") or "").strip()
        try:
            num = int(request.form.get("num") or defaults["num"])
        except ValueError:
            num = defaults["num"]

        providers = request.form.get("providers") or defaults["providers"]
        model = request.form.get("model") or defaults["model"]
        groq_model = request.form.get("groq_model") or defaults["groq_model"]
        hf_model_url = request.form.get("hf_model_url") or defaults["hf_model_url"]

        # secure one-time keys from the form (not saved)
        openai_key = request.form.get("openai_key") or None
        groq_key = request.form.get("groq_key") or None
        hf_token = request.form.get("hf_token") or None

        keys = {"openai": openai_key, "groq": groq_key, "huggingface": hf_token}

        # build model preferences
        providers_list = [p.strip() for p in providers.split(",") if p.strip()]
        model_prefs = []
        for p in providers_list:
            if p == "openai":
                model_prefs.append(("openai", model))
            elif p == "groq":
                model_prefs.append(("groq", groq_model))
            elif p == "huggingface":
                model_prefs.append(("huggingface", hf_model_url))
            else:
                # unknown provider -> skip
                continue

        # build messages and call fallback generator
        system_msg = {"role": "system", "content": BASE_SYSTEM_PROMPT}
        user_msg = {"role": "user", "content": make_user_prompt(story, num_cases=num)}
        messages = [system_msg, user_msg]

        try:
            raw = generate_with_fallback(
                messages,
                model_preferences=model_prefs,
                keys=keys,
                hf_model_url=hf_model_url if hf_model_url else None,
                max_tokens=800,
                temperature=0.2,
            )
            raw_snippet = raw[:2000]  # keep it small for display
            try:
                parsed = parse_json_from_text(raw)
                parsed_output = json.dumps(parsed, indent=2)
            except Exception as exc:
                parsed_output = None
                error_msg = f"Failed to parse JSON: {exc}"
                # leave raw_snippet for debugging
        except Exception as exc:
            error_msg = str(exc)

    # render page with results / errors
    return render_template_string(
        INDEX_HTML,
        story=story,
        num=defaults["num"],
        providers=defaults["providers"],
        model=defaults["model"],
        groq_model=defaults["groq_model"],
        hf_model_url=defaults["hf_model_url"],
        raw=raw_snippet,
        parsed=parsed_output,
        error=error_msg,
    )

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)), help="Port to listen on")
    parser.add_argument("--debug", action="store_true", help="Enable Flask debug mode")
    args = parser.parse_args()
    app.run(host=args.host, port=args.port, debug=args.debug)
