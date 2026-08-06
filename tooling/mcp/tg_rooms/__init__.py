"""`tg_rooms` — the two-rooms estate tooling.

Two processes, one directory. The DAEMON (`daemon/`) is a long-lived userbot
holding the MTProto session that can do what a bot cannot: create a supergroup,
turn it into a forum, promote the bot. The MCP SERVER (built at T18) is what the
owner talks to; it never holds the session itself — it sends a line to the
daemon's unix socket and reads one back.
"""
