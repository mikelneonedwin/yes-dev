# Linux Helium relay

`relay_linux.py` is a standalone Linux entry point for the same
concurrent CDP relay that `relay_windows.py` runs on Windows. It uses
`MultiplexRelay` from `cdp_multiplex.py` with a no-op focus handler,
because there is no Linux focus guard: Helium's own consent prompt
stays on screen and a human clicks Allow, once, for the relay's
upstream connection. Every MCP or CDP client that connects through
the relay afterwards shares that one approved connection, including
concurrent clients, instead of prompting per agent.

Defaults target Helium on Linux. The profile is
`~/.config/net.imput.helium`, read only for its `DevToolsActivePort`
file, the relay listens on `http://127.0.0.1:9333`, and the upstream
open timeout is 120 seconds rather than the upstream default of 20,
since a person finding and clicking the prompt needs longer than an
auto-approver does. Point `--profile` at a Chrome or Chromium User
Data directory to relay a different browser the same way. Status and
logs go to `~/.local/state/yesdev-helium/` unless overridden.

## Run it

Install the relay transport and start the relay from this folder:

```bash
python3 -m pip install "websockets>=15.0.1,<16"
python3 relay_linux.py
```

Nothing connects to Helium until a client arrives, so starting the
relay alone never prompts. The first client opens the upstream
connection and triggers the one Allow click for that Helium launch.
Browser or relay restarts can require a new approval, and a failed
client cleanup or a lost upstream connection can retire the shared
connection within the same launch, in which case the next client
prompts again.

To run it at login as a systemd user service, save a unit like this
one as `~/.config/systemd/user/yesdev-helium-relay.service`, with
the clone path replaced by wherever this folder permanently lives,
then enable it:

```ini
[Unit]
Description=Yes Dev concurrent CDP relay for Helium on Linux
After=default.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /path/to/yes-dev/relay_linux.py
WorkingDirectory=/path/to/yes-dev
Restart=on-failure
RestartSec=2

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now yesdev-helium-relay.service
```

## Route MCP clients through it

Clients must use the relay address instead of connecting to Helium
directly. For `helium-devtools-mcp` or `chrome-devtools-mcp`, replace
`--autoConnect` with `--browserUrl`. In OpenCode that is the
`helium-browser` entry in `~/.config/opencode/opencode.jsonc`:

```jsonc
"helium-browser": {
  "type": "local",
  "command": [
    "bunx",
    "-y",
    "helium-devtools-mcp@1.1.1-helium.1",
    "--browserUrl",
    "http://127.0.0.1:9333"
  ]
}
```

Restart the MCP server or start a new session after changing this.
A bridge that keeps `--autoConnect` still connects directly to the
browser and bypasses the relay, so it will prompt on its own
connection as before.

## Limits

The relay listens on loopback only and rejects requests with an
Origin header or an unexpected Host header. Browser-wide commands
that require a direct connection, including `Tracing`, `Security`,
and `SystemInfo`, are rejected through the relay, so performance
tracing tools may error when routed this way and need a direct
connection instead. Tabs and page contents are shared between
clients, so give concurrent agents separate tabs. This is
connection sharing, not a security boundary between local clients.
