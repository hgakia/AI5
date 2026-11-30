"""Unit-test fixtures: make lca_lci_advisor importable offline."""

import os

os.environ.setdefault("LCA_LCI_MCP_URL", "https://mcp-youtube-lca-lci.example.run.app")
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "test-project")
os.environ.setdefault("PII_REDACTION_MODE", "regex")
os.environ.setdefault("LOG_LEVEL", "WARNING")
