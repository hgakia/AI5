"""Unit tests for the weekly automated LCA & LCI digest runner."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


async def test_weekly_digest_generates_markdown_and_json(tmp_path):
    from scripts.run_weekly_digest import generate_weekly_digest

    summary = await generate_weekly_digest(
        janela_dias=7,
        tipo_ativo="TODOS",
        indexador="TODOS",
        perfil_risco="TODOS",
        output_dir=tmp_path,
        mode="mcp-only",
    )
    assert summary["execution_mode"] == "mcp-only"
    assert summary["total_offers"] >= 8
    assert summary["total_videos"] >= 6

    latest_md = Path(summary["latest_md"]).read_text(encoding="utf-8")
    assert "Boletim Semanal LCA & LCI" in latest_md
    assert "Aviso Educacional (Compliance CVM)" in latest_md
    assert "FGC" in latest_md

    payload = json.loads(Path(summary["latest_json"]).read_text(encoding="utf-8"))
    assert payload["filters"]["janela_dias"] == 7
    assert len(payload["ranking"]["registros"]) == summary["total_offers"]
