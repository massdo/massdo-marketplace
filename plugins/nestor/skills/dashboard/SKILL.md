---
name: dashboard
description: Open the Nestor web dashboard in the default browser. Run only on a direct user invocation of /nestor:dashboard or $nestor:dashboard.
disable-model-invocation: true
---

# Nestor Dashboard

Run only after a direct user invocation.

Open `https://journal.mcp-marketplace.org/dashboard` in the user's default browser using the system opener (`open` on macOS, `xdg-open` on Linux, `Start-Process` on Windows).

Do not call any Nestor MCP tool or perform any other action.

Always include `https://journal.mcp-marketplace.org/dashboard` in your reply so the user can open it directly if no shell or browser opener is available.
