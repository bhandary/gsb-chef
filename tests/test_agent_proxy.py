import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_agent_proxy_session_check():
    scripts = [
        ROOT / "web/src/lib/agent-proxy-auth.test.mjs",
        ROOT / "web/src/lib/cookie-options.test.mjs",
        ROOT / "web/src/lib/google-authorize-url.test.mjs",
        ROOT / "web/src/lib/same-origin.test.mjs",
    ]
    for script in scripts:
        result = subprocess.run(
            ["node", "--test", str(script)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"{script.name}\n{result.stdout}{result.stderr}"


def test_langgraph_proxy_route_calls_the_session_check():
    route = (ROOT / "web/src/app/api/[..._path]/route.ts").read_text()
    feedback = (ROOT / "web/src/app/api/feedback/route.ts").read_text()
    guard = (ROOT / "web/src/lib/agent-proxy-auth.mjs").read_text()
    callback = (ROOT / "web/src/app/api/auth/google/callback/route.ts").read_text()
    keys = (ROOT / "web/src/app/api/auth/keys/route.ts").read_text()
    start = (ROOT / "web/src/app/api/auth/google/start/route.ts").read_text()
    stream = (ROOT / "web/src/providers/Stream.tsx").read_text()
    auth_actions = (ROOT / "web/src/app/api/auth/[action]/route.ts").read_text()
    assert "authorizeAgentProxy" in route
    assert "headersForLangGraph" in guard
    assert "x-gsb-session" in guard
    assert "authorizeAgentProxy" in feedback
    assert "/feedback" in feedback
    assert "passthrough.GET" in route
    assert "Sign in required." in guard
    assert "gsb_session" in guard
    assert "/auth/google/callback" in callback
    assert "SESSION_COOKIE" in callback
    assert "/auth/keys" in keys
    assert "isSameOrigin" in keys
    assert "googleAuthorizeUrl" in start
    assert "OAUTH_BROWSER_COOKIE" in start
    assert "OAUTH_BROWSER_COOKIE" in callback
    assert "browser" in callback
    assert "Server API key" not in stream
    assert "lg:chat:apiKey" not in stream
    assert "/auth/keys/material" not in keys
    assert "/auth/keys/material" not in auth_actions
    assert "/auth/signup" not in auth_actions
    assert "console.log" not in callback
    assert "console.log" not in route
    assert "console.log" not in keys
    assert "headersForLangGraph" in route
    assert "new Headers(request.headers)" not in route
    config = (ROOT / "langgraph.json").read_text()
    assert "x-gsb-service-token" in config
    requirements = (ROOT / "requirements.txt").read_text()
    assert "hypothesis" not in requirements
