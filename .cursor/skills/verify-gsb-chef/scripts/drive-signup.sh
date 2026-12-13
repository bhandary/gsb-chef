#!/usr/bin/env bash
# Email sign-up and verification links were removed. Google OAuth is the only
# way to create an account. This harness cannot complete a real Google login.
set -euo pipefail

echo "Email sign-up is retired. Use tests/test_google_oidc.py and tests/test_auth.py for Google first-login and returning-user checks." >&2
echo "A browser Google login needs GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, APP_BASE_URL, and a real Google account." >&2
exit 1
