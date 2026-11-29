"""`av check`: verify tokens and model access without printing any secret."""
from __future__ import annotations

import os

GATED = ["pyannote/segmentation-3.0", "pyannote/speaker-diarization-3.1"]


def main(args) -> None:
    from huggingface_hub import hf_hub_download, whoami

    tok = os.environ.get("HF_TOKEN", "").strip()
    raw = os.environ.get("HF_TOKEN", "")
    if not tok:
        print("HF_TOKEN: MISSING. Add HF_TOKEN=hf_... to the stack's .env and redeploy.")
        return
    note = " (has spaces/quotes around it; remove them)" if raw != tok or tok[0] in "'\"" else ""
    print(f"HF_TOKEN: present, {len(tok)} characters, starts with '{tok[:3]}'{note}")
    try:
        me = whoami(token=tok)
        print(f"Hugging Face account: {me.get('name')}  (token type: "
              f"{me.get('auth', {}).get('accessToken', {}).get('role', '?')})")
    except Exception as e:
        print(f"Token REJECTED by Hugging Face ({type(e).__name__}). Make a new Read token "
              "and paste it again.")
        return
    for repo in GATED:
        try:
            hf_hub_download(repo, "config.yaml", token=tok)
            print(f"  {repo}: OK")
        except Exception as e:
            kind = type(e).__name__
            hint = ("terms not accepted for this account: open huggingface.co/" + repo +
                    " while logged in as the account above and click 'Agree and access repository'"
                    if "Gated" in kind or "403" in str(e) or "401" in str(e) else str(e)[:200])
            print(f"  {repo}: NO ACCESS ({kind}) -> {hint}")
