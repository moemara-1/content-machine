from __future__ import annotations

import argparse
from pathlib import Path

from app.providers.gemini_text import GEMINI_OAUTH_SCOPES


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Gemini OAuth installed-app login and save the token locally.")
    parser.add_argument("--client-secret", required=True, help="Path to the Google OAuth desktop client JSON file.")
    parser.add_argument("--token", required=True, help="Path to save the authorized user token JSON file.")
    args = parser.parse_args()

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:  # pragma: no cover - depends on local env
        raise SystemExit("google-auth-oauthlib is not installed in this environment.") from exc

    client_secret = Path(args.client_secret).expanduser()
    token_path = Path(args.token).expanduser()
    token_path.parent.mkdir(parents=True, exist_ok=True)

    flow = InstalledAppFlow.from_client_secrets_file(
        str(client_secret),
        scopes=list(GEMINI_OAUTH_SCOPES),
    )
    creds = flow.run_local_server(port=0, open_browser=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    try:
        token_path.chmod(0o600)
    except OSError:
        pass
    print(f"Gemini OAuth token saved to {token_path}")
    return 0


if __name__ == "__main__":  # pragma: no cover - launcher entrypoint
    raise SystemExit(main())
